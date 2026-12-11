import hashlib
import json
import re
from collections import defaultdict
from pathlib import Path
from urllib.parse import urlparse

import boto3
import psycopg2
from botocore.exceptions import BotoCoreError, ClientError
from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.db import DatabaseError, IntegrityError, transaction
from django.utils.timezone import localdate, now
from django.utils.text import slugify

from apps.fees.models import AcademicYear, FeeItem, FeeStructure, FeeTerm
from apps.geography.models import City, Country, State
from apps.schools.models import (
    Board,
    BoardingSchoolProfile,
    Facility,
    Grade,
    InstitutionFactSource,
    School,
    SchoolAdmissionResource,
    SchoolFacility,
    SchoolGrade,
    SchoolType,
    SchoolVideo,
    normalized_institution_name,
)
from apps.schools.management.commands.utils.image_transfer import process_image_and_upload
from apps.search.signals import defer_school_search_indexing

SOURCE_NAME = "BoardingEdu"
SOURCE_URL = "https://boardingedu.com/"


def _records(cursor):
    columns = [column[0] for column in cursor.description]
    return [dict(zip(columns, row)) for row in cursor.fetchall()]


def _normalized(value):
    return re.sub(r"[^a-z0-9]+", " ", (value or "").lower()).strip()


def _source_env(path):
    values = {}
    if not path.is_file():
        return values
    for line in path.read_text(errors="ignore").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            continue
        key, value = stripped.split("=", 1)
        values[key.strip()] = value.strip().strip("\"'")
    return values


class Command(BaseCommand):
    help = "Import Boarding and Day Boarding schools from a read-only BoardingEdu PostgreSQL copy."

    def add_arguments(self, parser):
        parser.add_argument("--source-database-url")
        parser.add_argument("--source-env-file")
        parser.add_argument("--dry-run", action="store_true")
        parser.add_argument("--limit", type=int)

    def _source_env_path(self, options):
        if options.get("source_env_file"):
            return Path(options["source_env_file"])
        return Path(settings.BASE_DIR).parent.parent / "BoardingEdu" / "backend" / ".env"

    def _source_url(self, options, source_env):
        return options.get("source_database_url") or source_env.get("DATABASE_URL")

    def _read_source(self, database_url, limit):
        parsed = urlparse(database_url)
        if parsed.scheme not in {"postgres", "postgresql"} or not parsed.hostname:
            raise CommandError("The source database URL must be a PostgreSQL URL.")

        try:
            connection = psycopg2.connect(
                host=parsed.hostname,
                port=parsed.port or 5432,
                user=parsed.username,
                password=parsed.password,
                dbname=parsed.path.lstrip("/"),
                options="-c default_transaction_read_only=on",
                connect_timeout=10,
            )
        except psycopg2.Error as exc:
            raise CommandError(f"Could not connect to the source PostgreSQL database: {exc}") from exc

        data = {
            "schools": [],
            "boards": defaultdict(list),
            "facilities": defaultdict(list),
            "grades": defaultdict(list),
            "resources": defaultdict(list),
            "videos": defaultdict(list),
            "fees": defaultdict(dict),
            "photo_counts": defaultdict(int),
            "source_type_codes": {},
            "fee_grade_catalog": {},
        }
        try:
            with connection.cursor() as cursor:
                school_sql = """
                    SELECT s.school_id, s.school_code, s.school_name, s.slug, s.short_name,
                           s.address, s.phone, s.email, s.website, s.about, s.principal_name,
                           s.gender, s.established_year, s.pincode, s.lat, s.lng,
                           s.school_image_url, s.school_logo_url, s.status,
                           s.verification_status AS source_verification_status,
                           co.country_code, co.country_name,
                           st.state_code, st.state_name, ci.city_code, ci.city_name,
                           array_agg(DISTINCT ty.type_code)
                               FILTER (WHERE ty.type_code IS NOT NULL) AS type_codes
                    FROM schools s
                    LEFT JOIN countries co ON co.country_id = s.country_id
                    LEFT JOIN states st ON st.state_id = s.state_id
                    LEFT JOIN cities ci ON ci.city_id = s.city_id
                    JOIN schools_school_types ss ON ss.school_id = s.school_id
                    JOIN school_types ty ON ty.school_type_id = ss.schooltype_id
                    WHERE ty.type_code IN ('BOARDING', 'DAY-BOARDING')
                    GROUP BY s.school_id, co.country_code, co.country_name,
                             st.state_code, st.state_name, ci.city_code, ci.city_name
                    ORDER BY s.school_name, s.school_id
                """
                if limit is not None:
                    school_sql += " LIMIT %s"
                    cursor.execute(school_sql, (limit,))
                else:
                    cursor.execute(school_sql)
                data["schools"] = _records(cursor)

                school_ids = [record["school_id"] for record in data["schools"]]
                if not school_ids:
                    return data

                cursor.execute("SELECT school_type_id, type_code FROM school_types")
                data["source_type_codes"] = dict(cursor.fetchall())

                queries = {
                    "boards": """
                        SELECT sb.school_id, b.board_id, b.board_code, b.board_name, b.slug, b.status
                        FROM schools_boards sb JOIN boards b ON b.board_id = sb.board_id
                        WHERE sb.school_id = ANY(%s::uuid[])
                    """,
                    "facilities": """
                        SELECT sf.school_id, sf.available, sf.quantity_or_capacity, sf.description,
                               f.facility_id, f.facility_code, f.category, f.facility_name,
                               f.slug, f.icon_url, f.description AS facility_description, f.status
                        FROM school_facilities sf JOIN facilities f ON f.facility_id = sf.facility_id
                        WHERE sf.school_id = ANY(%s::uuid[])
                    """,
                    "grades": """
                        SELECT sg.school_id, sg.seats_available, sg.entry_age_min, sg.entry_age_max,
                               sg.is_active, g.grade_id, g.grade_code, g.grade_name,
                               g.sort_order, g.status
                        FROM school_grades sg JOIN grades g ON g.grade_id = sg.grade_id
                        WHERE sg.school_id = ANY(%s::uuid[])
                    """,
                    "resources": """
                        SELECT school_id, resource_type, title, description, document_url,
                               sort_order, status
                        FROM school_admission_resources
                        WHERE school_id = ANY(%s::uuid[]) AND status = TRUE
                    """,
                    "videos": """
                        SELECT school_id, video_url, caption, category, sort_order, status
                        FROM school_videos
                        WHERE school_id = ANY(%s::uuid[]) AND status = TRUE
                    """,
                }
                for key, sql in queries.items():
                    cursor.execute(sql, (school_ids,))
                    for row in _records(cursor):
                        data[key][row["school_id"]].append(row)

                cursor.execute(
                    """
                    SELECT school_id, count(*)
                    FROM school_photos
                    WHERE school_id = ANY(%s::uuid[]) AND status = TRUE
                    GROUP BY school_id
                    """,
                    (school_ids,),
                )
                data["photo_counts"].update(dict(cursor.fetchall()))

                cursor.execute(
                    """
                    SELECT fs.school_id, fs.fee_structure_id, fs.structure_name,
                           fs.effective_from, fs.effective_to, fs.description,
                           fs.status AS structure_status,
                           ay.academic_year_id, ay.year_code, ay.year_name,
                           ay.start_date AS year_start, ay.end_date AS year_end,
                           ay.is_current AS year_is_current, ay.status AS year_status,
                           ft.fee_term_id, ft.term_code, ft.term_name, ft.term_frequency,
                           ft.start_date AS term_start, ft.end_date AS term_end,
                           ft.due_date AS term_due, ft.status AS term_status,
                           fi.fee_item_id, fi.item_code, fi.item_name, fi.item_category,
                           fi.payment_frequency, fi.grade_id, fi.school_type_id, fi.stream,
                           fi.amount, fi.is_refundable, fi.tax_rate_pct, fi.description AS item_description,
                           fi.sort_order AS item_sort_order
                    FROM fee_structures fs
                    JOIN academic_years ay ON ay.academic_year_id = fs.academic_year_id
                    LEFT JOIN fee_terms ft ON ft.fee_term_id = fs.fee_term_id
                    LEFT JOIN fee_items fi ON fi.fee_structure_id = fs.fee_structure_id
                    WHERE fs.school_id = ANY(%s::uuid[])
                    ORDER BY fs.school_id, fs.fee_structure_id, fi.sort_order, fi.item_code
                    """,
                    (school_ids,),
                )
                for row in _records(cursor):
                    structures = data["fees"][row["school_id"]]
                    structure_id = row["fee_structure_id"]
                    structure = structures.setdefault(
                        structure_id,
                        {
                            "source_id": structure_id,
                            "structure_name": row["structure_name"],
                            "effective_from": row["effective_from"],
                            "effective_to": row["effective_to"],
                            "description": row["description"] or "",
                            "status": row["structure_status"],
                            "year": {
                                "source_id": row["academic_year_id"],
                                "year_code": row["year_code"],
                                "year_name": row["year_name"],
                                "start_date": row["year_start"],
                                "end_date": row["year_end"],
                                "is_current": row["year_is_current"],
                                "status": row["year_status"],
                            },
                            "term": None,
                            "items": [],
                        },
                    )
                    if row["fee_term_id"]:
                        structure["term"] = {
                            "source_id": row["fee_term_id"],
                            "term_code": row["term_code"],
                            "term_name": row["term_name"],
                            "term_frequency": row["term_frequency"],
                            "start_date": row["term_start"],
                            "end_date": row["term_end"],
                            "due_date": row["term_due"],
                            "status": row["term_status"],
                        }
                    if row["fee_item_id"]:
                        structure["items"].append(
                            {
                                "source_id": row["fee_item_id"],
                                "item_code": row["item_code"],
                                "item_name": row["item_name"],
                                "item_category": row["item_category"],
                                "payment_frequency": row["payment_frequency"],
                                "grade_id": row["grade_id"],
                                "school_type_id": row["school_type_id"],
                                "stream": row["stream"] or "",
                                "amount": row["amount"],
                                "is_refundable": row["is_refundable"],
                                "tax_rate_pct": row["tax_rate_pct"],
                                "description": row["item_description"] or "",
                                "sort_order": row["item_sort_order"],
                            }
                        )
                fee_grade_ids = {
                    item["grade_id"]
                    for structures in data["fees"].values()
                    for structure in structures.values()
                    for item in structure["items"]
                    if item["grade_id"]
                }
                if fee_grade_ids:
                    cursor.execute(
                        """
                        SELECT grade_id, grade_code, grade_name, sort_order, status
                        FROM grades
                        WHERE grade_id = ANY(%s::uuid[])
                        """,
                        (list(fee_grade_ids),),
                    )
                    data["fee_grade_catalog"] = {
                        row["grade_id"]: row for row in _records(cursor)
                    }
        except psycopg2.Error as exc:
            raise CommandError(f"Could not read the source school data: {exc}") from exc
        finally:
            connection.close()
        return data

    def _unique_slug(self, model, base, filters, max_length):
        root = slugify(base)[:max_length].strip("-") or "imported"
        candidate = root
        if not model.objects.filter(**filters, slug=candidate).exists():
            return candidate
        suffix = hashlib.sha1(f"{base}|{filters}".encode()).hexdigest()[:8]
        candidate = f"{root[: max_length - 9]}-{suffix}"
        if model.objects.filter(**filters, slug=candidate).exists():
            raise CommandError(f"Could not allocate a unique slug for {base!r}.")
        return candidate

    def _get_country(self, row):
        name = (row.get("country_name") or "").strip()
        if not name:
            raise CommandError("Source school is missing its country.")
        code = (row.get("country_code") or "").strip().upper()
        country = Country.objects.filter(country_code__iexact=code).first() if code else None
        if country is None:
            country = Country.objects.filter(country_name__iexact=name).first()
        if country:
            return country
        if not code:
            code = re.sub(r"[^A-Z]", "", name.upper())[:5]
        if not code:
            raise CommandError(f"Source country {name!r} has no usable code.")
        return Country.objects.create(
            country_code=code,
            country_name=name,
            slug=self._unique_slug(Country, name, {}, 100),
            source_name=SOURCE_NAME,
            source_url=SOURCE_URL,
            verification_notes="Imported from BoardingEdu; not independently verified.",
        )

    def _get_state(self, country, row):
        name = (row.get("state_name") or "").strip()
        if not name:
            raise CommandError("Source school is missing its state.")
        state = State.objects.filter(country=country, state_name__iexact=name).first()
        if state:
            return state
        source_code = (row.get("state_code") or "").strip().upper()
        slug = self._unique_slug(State, name, {"country": country}, 100)
        code = source_code[:10] or re.sub(r"[^A-Z0-9]", "", slug.upper())[:10]
        if not code:
            code = hashlib.sha1(name.encode()).hexdigest()[:10].upper()
        if State.objects.filter(country=country, state_code=code).exists():
            code = f"{code[:5]}{hashlib.sha1(name.encode()).hexdigest()[:5].upper()}"
        return State.objects.create(
            country=country,
            state_code=code,
            state_name=name,
            slug=slug,
            kind="",
            source_name=SOURCE_NAME,
            source_url=SOURCE_URL,
            verification_notes="Imported from BoardingEdu; not independently verified.",
        )

    def _get_city(self, state, row):
        name = (row.get("city_name") or "").strip()
        if not name:
            raise CommandError("Source school is missing its city.")
        city = City.objects.filter(state=state, city_name__iexact=name).first()
        if city:
            return city
        slug = self._unique_slug(City, name, {"state": state}, 160)
        source_code = (row.get("city_code") or "").strip()
        code = source_code[:32] or re.sub(r"[^A-Z0-9]", "", slug.upper())[:32]
        if not code:
            code = hashlib.sha1(name.encode()).hexdigest()[:12].upper()
        if City.objects.filter(state=state, city_code=code).exists():
            code = f"{code[:19]}-{hashlib.sha1(name.encode()).hexdigest()[:12].upper()}"
        return City.objects.create(
            state=state,
            city_code=code,
            city_name=name,
            slug=slug,
            kind="",
            source_name=SOURCE_NAME,
            source_url=SOURCE_URL,
            verification_notes="Imported from BoardingEdu; not independently verified.",
        )

    def _get_board(self, row):
        board = Board.objects.filter(board_code=row["board_code"]).first()
        if board:
            return board
        return Board.objects.create(
            board_code=row["board_code"],
            board_name=row["board_name"],
            slug=self._unique_slug(Board, row["slug"] or row["board_name"], {}, 100),
            status=row["status"],
        )

    def _get_facility(self, row):
        facility = Facility.objects.filter(facility_code=row["facility_code"]).first()
        if facility:
            return facility
        base_slug = row["slug"] or row["facility_name"]
        slug = self._unique_slug(Facility, base_slug, {}, 100)
        return Facility.objects.create(
            facility_code=row["facility_code"],
            category=row["category"],
            facility_name=row["facility_name"],
            slug=slug,
            icon_url=row["icon_url"] or "",
            description=row["facility_description"] or "",
            status=row["status"],
        )

    def _get_grade(self, row):
        grade = Grade.objects.filter(grade_code=row["grade_code"]).first()
        if grade:
            return grade
        grade = Grade.objects.filter(grade_name__iexact=row["grade_name"]).first()
        if grade:
            return grade
        sort_order = row["sort_order"]
        if Grade.objects.filter(sort_order=sort_order).exists():
            sort_order = (Grade.objects.order_by("-sort_order").values_list("sort_order", flat=True).first() or 0) + 1
        return Grade.objects.create(
            grade_code=row["grade_code"],
            grade_name=row["grade_name"],
            sort_order=sort_order,
            status=row["status"],
        )

    def _school_type_map(self):
        return {item.type_code: item for item in SchoolType.objects.filter(status=True)}

    def _source_image_bytes(self, image_url, source_env):
        parsed = urlparse(image_url)
        path = parsed.path.lstrip("/")
        if path.startswith("media/"):
            path = path[len("media/") :]
        if not path.startswith("schools/") or not parsed.hostname:
            raise CommandError("Only BoardingEdu R2 school-image URLs can be copied.")
        account_id = source_env.get("CLOUDFLARE_R2_ACCOUNT_ID")
        access_key = source_env.get("CLOUDFLARE_R2_ACCESS_KEY_ID")
        secret_key = source_env.get("CLOUDFLARE_R2_SECRET_ACCESS_KEY")
        bucket = source_env.get("CLOUDFLARE_R2_BUCKET")
        if not all((account_id, access_key, secret_key, bucket)):
            raise CommandError("Source BoardingEdu R2 credentials are incomplete.")
        from config.r2_tls import r2_ca_bundle

        client = getattr(self, "_source_r2_client", None)
        if client is None:
            client = boto3.client(
                "s3",
                endpoint_url=f"https://{account_id}.r2.cloudflarestorage.com",
                aws_access_key_id=access_key,
                aws_secret_access_key=secret_key,
                region_name="auto",
                verify=r2_ca_bundle(),
            )
            self._source_r2_client = client
        try:
            response = client.get_object(Bucket=bucket, Key=path)
            body = response["Body"].read()
        except (BotoCoreError, ClientError, ValueError) as exc:
            raise CommandError(f"Could not read source R2 image object {path!r}: {exc}") from exc
        if not body:
            raise CommandError(f"Source R2 image object {path!r} is empty.")
        return body

    def _copy_logo(self, school, record, source_env):
        image_url = record.get("school_logo_url") or ""
        if not image_url:
            return ""
        source_bytes = self._source_image_bytes(image_url, source_env)
        return process_image_and_upload(
            source_bytes, "logo", school.school_id
        )

    def _get_year(self, row):
        year, created = AcademicYear.objects.get_or_create(
            year_code=row["year_code"],
            defaults={
                "year_name": row["year_name"],
                "start_date": row["start_date"],
                "end_date": row["end_date"],
                "is_current": row["is_current"],
                "status": row["status"],
            },
        )
        if not created and (
            year.start_date != row["start_date"] or year.end_date != row["end_date"]
        ):
            raise CommandError(
                f"Academic year {row['year_code']} already exists with different dates."
            )
        return year

    def _get_term(self, row, year):
        if row is None:
            return None
        term, created = FeeTerm.objects.get_or_create(
            academic_year=year,
            term_code=row["term_code"],
            defaults={
                "term_name": row["term_name"],
                "term_frequency": row["term_frequency"],
                "start_date": row["start_date"],
                "end_date": row["end_date"],
                "due_date": row["due_date"],
                "status": row["status"],
            },
        )
        if not created and (
            term.start_date != row["start_date"] or term.end_date != row["end_date"]
        ):
            raise CommandError(
                f"Fee term {row['term_code']} for {year.year_code} already has different dates."
            )
        return term

    def _import_fees(self, school, source_structures, grade_catalog, type_map, counts):
        grade_cache = {}

        for source in source_structures.values():
            year = self._get_year(source["year"])
            term = self._get_term(source["term"], year)
            structure_code = f"BE-{str(source['source_id']).replace('-', '')}"
            structure = FeeStructure.objects.filter(structure_code=structure_code).first()
            if structure and (
                structure.school_id != school.pk or structure.academic_year_id != year.pk
            ):
                raise CommandError(f"Destination fee structure code collision: {structure_code}.")
            if structure is None:
                structure = FeeStructure.objects.filter(
                    school=school, academic_year=year
                ).first()
                if structure:
                    raise CommandError(
                        f"{school.school_name} already has a non-imported fee structure "
                        f"for {year.year_code}."
                    )
                structure = FeeStructure.objects.create(
                    structure_code=structure_code,
                    structure_name=source["structure_name"] or f"Fees {year.year_code}",
                    school=school,
                    academic_year=year,
                    effective_from=source["effective_from"],
                    effective_to=source["effective_to"],
                    payment_terms=term,
                    description=source["description"],
                    status=source["status"],
                    published=True,
                    published_at=now(),
                )
            else:
                structure.structure_name = source["structure_name"] or f"Fees {year.year_code}"
                structure.effective_from = source["effective_from"]
                structure.effective_to = source["effective_to"]
                structure.payment_terms = term
                structure.description = source["description"]
                structure.status = source["status"]
                structure.published = True
                structure.published_at = structure.published_at or now()
                structure.save()
            for item in source["items"]:
                grade = None
                if item["grade_id"]:
                    grade = grade_cache.get(item["grade_id"])
                    if grade is None:
                        grade_row = grade_catalog.get(item["grade_id"])
                        if grade_row is None:
                            raise CommandError(
                                f"Fee item {item['source_id']} references a missing source grade."
                            )
                        grade = grade_cache[item["grade_id"]] = self._get_grade(grade_row)
                school_type = None
                if item["school_type_id"]:
                    source_type = item["school_type_code"]
                    school_type = type_map.get(source_type)
                    if school_type is None:
                        raise CommandError(
                            f"Destination is missing source school type {source_type!r} used by fees."
                        )
                defaults = {
                    "item_name": item["item_name"],
                    "item_category": item["item_category"],
                    "payment_frequency": item["payment_frequency"],
                    "amount": item["amount"],
                    "is_refundable": item["is_refundable"],
                    "tax_rate_pct": item["tax_rate_pct"],
                    "description": item["description"],
                    "sort_order": item["sort_order"],
                }
                FeeItem.objects.update_or_create(
                    fee_structure=structure,
                    item_code=item["item_code"],
                    grade=grade,
                    school_type=school_type,
                    stream=item["stream"],
                    defaults=defaults,
                )
                counts["fee_items"] += 1
            counts["fee_structures"] += 1

    def _import_school(self, record, data, source_env, type_map, counts):
        source_id = str(record["school_id"])
        type_codes = set(record["type_codes"] or [])
        missing_types = type_codes - set(type_map)
        if missing_types:
            raise CommandError(
                "Destination school types are missing: " + ", ".join(sorted(missing_types))
            )
        if not (record.get("school_name") or "").strip():
            raise CommandError(f"Source school {source_id} has no name.")

        country = self._get_country(record)
        state = self._get_state(country, record)
        city = self._get_city(state, record)
        school = School.objects.filter(
            official_id_scheme="BOARDINGEDU", official_id=source_id
        ).first()
        if school is None:
            school_code = f"BE-{source_id}"
            school = School.objects.filter(school_code=school_code).first()
            if school and (
                school.official_id_scheme != "BOARDINGEDU" or school.official_id != source_id
            ):
                raise CommandError(f"Destination school code collision for {school_code}.")
        is_new = school is None
        if is_new:
            possible_duplicate = School.objects.filter(
                institution_category=School.CATEGORY_BOARDING_SCHOOL,
                normalized_name=normalized_institution_name(record["school_name"]),
                city=city,
            ).first()
            if possible_duplicate:
                raise CommandError(
                    f"Possible existing match {possible_duplicate.school_code}; needs manual review."
                )
            school = School(school_code="")
        elif school.verification_status != "UNVERIFIED":
            counts["preserved_review_status"] += 1
            return school, False

        school.school_name = record["school_name"].strip()
        school.short_name = (record.get("short_name") or "")[:50]
        school.slug = record.get("slug") or ""
        school.address = (record.get("address") or "").strip()
        school.phone = record.get("phone") or ""
        school.email = record.get("email") or ""
        website = (record.get("website") or "").strip()
        school.website = (
            website if not website or "://" in website else f"https://{website}"
        )
        school.about = record.get("about") or ""
        school.principal_name = record.get("principal_name") or ""
        gender = (record.get("gender") or "").strip().upper().replace("-", "")
        if gender not in dict(School.GENDER_CHOICES):
            raise CommandError(
                f"Source school {source_id} has unsupported gender value {record.get('gender')!r}."
            )
        school.gender = gender
        school.established_year = record.get("established_year")
        school.pincode = record.get("pincode") or ""
        school.lat = record.get("lat")
        school.lng = record.get("lng")
        school.country = country
        school.state = state
        school.city = city
        school.institution_category = School.CATEGORY_BOARDING_SCHOOL
        school.official_id_scheme = "BOARDINGEDU"
        school.official_id = source_id
        school.boarding_required = "BOARDING" in type_codes
        school.status = record["status"]
        if is_new:
            school.verification_status = "UNVERIFIED"
            school.published_at = None

        if record.get("school_logo_url"):
            if not source_env:
                raise CommandError("Source image credentials are unavailable for logo import.")
            try:
                logo_url = self._copy_logo(school, record, source_env)
                if logo_url:
                    school.school_logo_url = logo_url
                    counts["logos"] += 1
            except (CommandError, OSError, ValueError, RuntimeError) as exc:
                counts.setdefault("_errors", []).append(
                    f"{school.school_name} logo: {exc}"
                )

        school.save()
        school.school_types.set([type_map[code] for code in sorted(type_codes)])
        school.boards.set(
            [self._get_board(row) for row in data["boards"].get(record["school_id"], [])]
        )

        facilities = data["facilities"].get(record["school_id"], [])
        for row in facilities:
            facility = self._get_facility(row)
            SchoolFacility.objects.update_or_create(
                school=school,
                facility=facility,
                defaults={
                    "available": row["available"],
                    "quantity_or_capacity": row["quantity_or_capacity"],
                    "description": row["description"] or "",
                },
            )
        counts["facilities"] += len(facilities)

        school_grades = data["grades"].get(record["school_id"], [])
        for row in school_grades:
            grade = self._get_grade(row)
            SchoolGrade.objects.update_or_create(
                school=school,
                grade=grade,
                defaults={
                    "seats_available": row["seats_available"],
                    "entry_age_min": row["entry_age_min"],
                    "entry_age_max": row["entry_age_max"],
                    "is_active": row["is_active"],
                },
            )
        counts["grades"] += len(school_grades)

        import_key = f"boardingedu-school-{source_id}"
        evidence = InstitutionFactSource.objects.filter(
            school=school, import_key=import_key
        ).first()
        evidence_defaults = {
                "fact_scope": InstitutionFactSource.SCOPE_INSTITUTION,
                "fact_key": "institution_profile",
                "source_name": SOURCE_NAME,
                "source_url": SOURCE_URL,
                "collected_on": localdate(),
                "verification_notes": (
                    "Imported from a local read-only BoardingEdu copy; not independently verified. "
                    f"Source verification status: {record['source_verification_status']}."
                ),
            }
        if evidence is None:
            evidence = InstitutionFactSource.objects.create(
                school=school,
                import_key=import_key,
                verification_status=InstitutionFactSource.STATUS_SOURCE_CAPTURED,
                **evidence_defaults,
            )
        else:
            for field, value in evidence_defaults.items():
                setattr(evidence, field, value)
            evidence.save()
        facility_facts = [
            row for row in facilities
            if row["available"] is not None
        ]

        def feature_state(predicate):
            matched = [row["available"] for row in facility_facts if predicate(row)]
            if not matched:
                return None
            return any(matched)

        hostel_rows = [
            row for row in facilities
            if row["category"] == "ACCOMMODATION"
            or any(word in _normalized(row["facility_name"]) for word in ("hostel", "dormitory"))
        ]
        dining_rows = [
            row for row in facilities
            if row["category"] == "DINING"
            or any(
                word in _normalized(row["facility_name"])
                for word in ("mess", "canteen", "kitchen", "cafeteria")
            )
        ]
        safety_rows = [row for row in facilities if row["category"] == "SAFETY"]
        hostel_capacities = {
            row["quantity_or_capacity"]
            for row in hostel_rows
            if row["quantity_or_capacity"] is not None
        }
        profile_defaults = {
                "boarding_pattern": (
                    BoardingSchoolProfile.PATTERN_DAY
                    if "DAY-BOARDING" in type_codes
                    else BoardingSchoolProfile.PATTERN_FULL
                ),
                "hostel_available": feature_state(lambda row: row in hostel_rows),
                "hostel_capacity": (
                    next(iter(hostel_capacities))
                    if len(hostel_rows) == 1 and len(hostel_capacities) == 1
                    else None
                ),
                "accommodation_notes": "; ".join(
                    row["description"].strip()
                    for row in hostel_rows
                    if row["description"] and row["description"].strip()
                )[:10000],
                "meals_provided": feature_state(lambda row: row in dining_rows),
                "meals_notes": "; ".join(
                    row["description"].strip()
                    for row in dining_rows
                    if row["description"] and row["description"].strip()
                )[:10000],
                "medical_support_available": feature_state(
                    lambda row: row["category"] == "HEALTH"
                    or "medical" in _normalized(row["facility_name"])
                ),
                "safety_notes": "; ".join(
                    row["description"].strip()
                    for row in safety_rows
                    if row["description"] and row["description"].strip()
                )[:10000],
                "source_name": SOURCE_NAME,
                "source_url": SOURCE_URL,
                "verification_notes": "Only explicit source facility associations were mapped.",
                "fact_source": evidence,
            }
        profile = BoardingSchoolProfile.objects.filter(school=school).first()
        if profile and profile.source_name != SOURCE_NAME:
            raise CommandError(
                f"{school.school_name} already has a boarding profile not owned by this import."
            )
        if profile and profile.fact_source_id and profile.fact_source.verification_status == InstitutionFactSource.STATUS_VERIFIED:
            counts["preserved_verified_profiles"] += 1
        elif profile:
            for field, value in profile_defaults.items():
                setattr(profile, field, value)
            profile.save()
        else:
            BoardingSchoolProfile.objects.create(school=school, **profile_defaults)

        for row in data["resources"].get(record["school_id"], []):
            SchoolAdmissionResource.objects.update_or_create(
                school=school,
                resource_type=row["resource_type"],
                title=row["title"],
                sort_order=row["sort_order"],
                defaults={
                    "description": row["description"] or "",
                    "document_url": row["document_url"] or "",
                    "status": row["status"],
                },
            )
        counts["resources"] += len(data["resources"].get(record["school_id"], []))

        for row in data["videos"].get(record["school_id"], []):
            SchoolVideo.objects.update_or_create(
                school=school,
                video_url=row["video_url"],
                caption=row["caption"] or "",
                sort_order=row["sort_order"],
                defaults={
                    "category": row["category"],
                    "status": row["status"],
                },
            )
        counts["videos"] += len(data["videos"].get(record["school_id"], []))

        fee_data = data["fees"].get(record["school_id"], {})
        for structure in fee_data.values():
            for item in structure["items"]:
                item["school_type_code"] = data["source_type_codes"].get(
                    item["school_type_id"]
                )
        self._import_fees(
            school, fee_data, data["fee_grade_catalog"], type_map, counts
        )

        counts["created" if is_new else "updated"] += 1
        return school, is_new

    def handle(self, *args, **options):
        if options["limit"] is not None and options["limit"] <= 0:
            raise CommandError("--limit must be a positive integer.")

        source_env = _source_env(self._source_env_path(options))
        database_url = self._source_url(options, source_env)
        if not database_url:
            raise CommandError(
                "Provide --source-database-url or a source .env containing DATABASE_URL."
            )
        data = self._read_source(database_url, options["limit"])
        records = data["schools"]
        type_map = self._school_type_map()
        counts = defaultdict(int)
        errors = []

        if options["dry_run"]:
            for record in records:
                if not (record.get("school_name") or "").strip():
                    errors.append(f"{record['school_id']}: missing school name")
                missing = set(record["type_codes"] or []) - set(type_map)
                if missing:
                    errors.append(
                        f"{record['school_id']}: destination missing types {', '.join(sorted(missing))}"
                    )
            existing_ids = set(
                School.objects.filter(
                    official_id_scheme="BOARDINGEDU",
                    official_id__in=[str(record["school_id"]) for record in records],
                ).values_list("official_id", flat=True)
            )
            counts["already_imported"] = len(existing_ids)
            counts["would_create_or_update"] = len(records) - len(existing_ids)
        else:
            with defer_school_search_indexing():
                for record in records:
                    record_counts = defaultdict(int)
                    try:
                        with transaction.atomic():
                            self._import_school(
                                record, data, source_env, type_map, record_counts
                            )
                        for key, value in record_counts.items():
                            if key == "_errors":
                                errors.extend(value)
                            else:
                                counts[key] += value
                    except (
                        DatabaseError,
                        IntegrityError,
                        ValidationError,
                        ValueError,
                        KeyError,
                        RuntimeError,
                        CommandError,
                    ) as exc:
                        counts["failed"] += 1
                        errors.append(
                            f"{record.get('school_name') or record['school_id']}: {exc}"
                        )

        counts["boarding_schools"] = sum(
            "BOARDING" in (record["type_codes"] or []) for record in records
        )
        counts["day_boarding_schools"] = sum(
            "DAY-BOARDING" in (record["type_codes"] or []) for record in records
        )
        counts["source_records"] = len(records)
        counts["source_active_records"] = sum(bool(record["status"]) for record in records)
        counts["source_inactive_records"] = len(records) - counts["source_active_records"]
        counts["source_verification_statuses"] = {
            status: sum(
                record["source_verification_status"] == status for record in records
            )
            for status in sorted(
                {record["source_verification_status"] for record in records}
            )
        }
        counts["facility_associations"] = sum(len(rows) for rows in data["facilities"].values())
        counts["grade_associations"] = sum(len(rows) for rows in data["grades"].values())
        counts["board_associations"] = sum(len(rows) for rows in data["boards"].values())
        counts["fee_structures_source"] = sum(len(rows) for rows in data["fees"].values())
        counts["fee_items_source"] = sum(
            len(structure["items"])
            for structures in data["fees"].values()
            for structure in structures.values()
        )
        counts["active_gallery_photos_skipped_unverified"] = sum(data["photo_counts"].values())
        counts["cover_images_skipped_unverified"] = sum(
            bool(record.get("school_image_url")) for record in records
        )
        counts["school_logos_available"] = sum(
            bool(record.get("school_logo_url")) for record in records
        )
        counts["dry_run"] = bool(options["dry_run"])

        report = {"counts": dict(counts), "errors": errors[:200], "error_count": len(errors)}
        self.stdout.write(json.dumps(report, indent=2, default=str))
        if errors and not options["dry_run"]:
            raise CommandError(
                f"Import completed with {len(errors)} error(s); see the report above."
            )
