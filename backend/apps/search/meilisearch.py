import logging
from uuid import UUID

import meilisearch
from django.conf import settings
from meilisearch.errors import MeilisearchError

from apps.schools.models import School
from apps.schools.querysets import public_school_queryset

logger = logging.getLogger(__name__)

SEARCHABLE_ATTRIBUTES = [
    "school_name",
    "short_name",
    "slug",
    "school_code",
    "address",
    "city_name",
    "state_name",
    "country_name",
    "boards",
    "school_types",
    "institution_category",
    "programs",
    "accepted_exams",
]


def get_meilisearch_client():
    if not settings.MEILI_URL:
        return None
    return meilisearch.Client(
        settings.MEILI_URL,
        settings.MEILI_MASTER_KEY or None,
        timeout=settings.MEILI_TIMEOUT,
    )


def school_search_document(school):
    programs = []
    accepted_exams = []
    if hasattr(school, "college_programs"):
        for prog in school.college_programs.filter(is_active=True):
            programs.append(prog.program_name)
            if prog.specialization:
                programs.append(prog.specialization)
            if prog.accepted_exams:
                accepted_exams.extend([e.strip() for e in prog.accepted_exams.split(",") if e.strip()])

    return {
        "school_id": str(school.school_id),
        "school_code": school.school_code,
        "institution_category": school.institution_category or "",
        "institution_category_name": school.get_institution_category_display() if school.institution_category else "",
        "school_name": school.school_name,
        "short_name": school.short_name,
        "slug": school.slug,
        "address": school.address,
        "city_name": school.city.city_name,
        "city_slug": school.city.slug,
        "state_name": school.state.state_name,
        "state_slug": school.state.slug,
        "country_name": school.country.country_name,
        "country_slug": school.country.slug,
        "location_name": school.location.location_name if school.location_id else "",
        "location_slug": school.location.slug if school.location_id else "",
        "boards": [board.board_name for board in school.boards.all()],
        "school_types": [school_type.type_name for school_type in school.school_types.all()],
        "programs": list(set(programs)),
        "accepted_exams": list(set(accepted_exams)),
        "status": school.status,
    }


def _school_queryset(using="default"):
    return (
        public_school_queryset(School.objects.using(using))
        .select_related("country", "state", "city", "location")
        .prefetch_related("boards", "school_types", "college_programs")
    )


def update_school_document(school_id, using="default"):
    client = get_meilisearch_client()
    if client is None:
        return
    school = _school_queryset(using).filter(pk=school_id).first()
    if school is None:
        delete_school_document(school_id)
        return
    client.index(settings.MEILI_INDEX_UID).add_documents(
        [school_search_document(school)],
        primary_key="school_id",
    )


def delete_school_document(school_id):
    client = get_meilisearch_client()
    if client is None:
        return
    client.index(settings.MEILI_INDEX_UID).delete_document(str(school_id))


def update_school_document_safely(school_id, using="default"):
    try:
        update_school_document(school_id, using=using)
    except MeilisearchError:
        logger.exception(
            "Could not update school in Meilisearch",
            extra={"school_id": str(school_id), "index": settings.MEILI_INDEX_UID},
        )


def update_school_documents_safely(school_ids, using="default"):
    client = get_meilisearch_client()
    if client is None:
        logger.error(
            "Could not update schools in Meilisearch because MEILI_URL is not configured",
            extra={"school_count": len(school_ids), "index": settings.MEILI_INDEX_UID},
        )
        return False

    queryset = (
        _school_queryset(using)
        .filter(pk__in=school_ids)
        .order_by("school_id")
    )
    try:
        index = client.index(settings.MEILI_INDEX_UID)
        batch = []
        for school in queryset.iterator(chunk_size=500):
            batch.append(school_search_document(school))
            if len(batch) == 500:
                index.add_documents(batch, primary_key="school_id")
                batch = []
        if batch:
            index.add_documents(batch, primary_key="school_id")
    except MeilisearchError:
        logger.exception(
            "Could not update schools in Meilisearch",
            extra={"school_count": len(school_ids), "index": settings.MEILI_INDEX_UID},
        )
        return False
    return True


def delete_school_document_safely(school_id):
    try:
        delete_school_document(school_id)
    except MeilisearchError:
        logger.exception(
            "Could not delete school from Meilisearch",
            extra={"school_id": str(school_id), "index": settings.MEILI_INDEX_UID},
        )


def search_school_ids(query, limit):
    client = get_meilisearch_client()
    if client is None:
        return None
    try:
        result = client.index(settings.MEILI_INDEX_UID).search(
            query,
            {"limit": limit, "filter": "status = true"},
        )
    except MeilisearchError:
        logger.exception(
            "Meilisearch school search failed; database search will be used",
            extra={"index": settings.MEILI_INDEX_UID},
        )
        return None

    school_ids = []
    for hit in result.get("hits", []):
        raw_id = hit.get("school_id")
        if not isinstance(raw_id, str):
            continue
        try:
            school_ids.append(str(UUID(raw_id)))
        except ValueError:
            logger.warning(
                "Ignoring a Meilisearch school document with an invalid ID",
                extra={"index": settings.MEILI_INDEX_UID},
            )
    return school_ids
