from django.db.models import F, Prefetch
from rest_framework import serializers
from apps.subscriptions.access import viewer_can_see_institution_contacts
from .models import (
    College,
    CollegeDetail,
    CollegeFacility,
    CollegeProgram,
    CollegePlacement,
    CollegeCutoff,
    CollegePhoto,
    CollegeSourceRecord,
    InstitutionAccreditation,
)


class CollegeListSerializer(serializers.ModelSerializer):
    categories = serializers.SerializerMethodField()
    country_name = serializers.CharField(source="country.country_name", read_only=True)
    country_slug = serializers.CharField(source="country.slug", read_only=True)
    state_name = serializers.CharField(source="state.state_name", read_only=True)
    state_slug = serializers.CharField(source="state.slug", read_only=True)
    city_name = serializers.CharField(source="city.city_name", read_only=True)
    city_slug = serializers.CharField(source="city.slug", read_only=True)
    is_featured = serializers.BooleanField(read_only=True)
    ownership_display = serializers.SerializerMethodField()
    average_rating = serializers.FloatField(read_only=True, allow_null=True)
    review_count = serializers.SerializerMethodField()
    profile_view_count = serializers.SerializerMethodField()
    actual_review_count = serializers.IntegerField(read_only=True)
    actual_view_count = serializers.IntegerField(read_only=True)
    display_review_count = serializers.IntegerField(read_only=True)
    display_view_count = serializers.IntegerField(read_only=True)
    listing_click_count = serializers.IntegerField(read_only=True)
    search_result_click_count = serializers.IntegerField(read_only=True)
    shortlist_count = serializers.IntegerField(read_only=True)
    shortlist_add_count = serializers.IntegerField(read_only=True)
    enquiry_count = serializers.IntegerField(read_only=True)
    popular_score = serializers.FloatField(read_only=True)

    class Meta:
        model = College
        fields = [
            "college_id",
            "college_code",
            "college_name",
            "slug",
            "categories",
            "country_id",
            "country_name",
            "country_slug",
            "state_id",
            "state_name",
            "state_slug",
            "city_id",
            "city_name",
            "city_slug",
            "is_featured",
            "address",
            "gender",
            "website",
            "ownership_display",
            "logo_url",
            "cover_image_url",
            "established_year",
            "verification_status",
            "average_rating",
            "review_count",
            "actual_review_count",
            "display_review_count",
            "profile_view_count",
            "actual_view_count",
            "display_view_count",
            "listing_click_count",
            "search_result_click_count",
            "shortlist_count",
            "shortlist_add_count",
            "enquiry_count",
            "popular_score",
        ]

    def get_categories(self, obj):
        return sorted(
            assignment.category.category
            for assignment in obj.category_assignments.all()
        )

    def get_ownership_display(self, obj):
        detail = getattr(obj, "detail", None)
        if detail and detail.ownership_type:
            return detail.get_ownership_type_display()
        return obj.ownership or obj.institution_type or ""

    def get_review_count(self, obj):
        return int(obj.display_review_count)

    def get_profile_view_count(self, obj):
        return int(obj.display_view_count)


class CollegeFacilitySerializer(serializers.ModelSerializer):
    facility_name = serializers.CharField(source="facility.facility_name", read_only=True)
    category = serializers.CharField(source="facility.category", read_only=True)

    class Meta:
        model = CollegeFacility
        fields = ["facility_name", "category", "available", "quantity_or_capacity", "description"]


class CollegeAccreditationSerializer(serializers.ModelSerializer):
    body_display = serializers.CharField(source="get_body_display", read_only=True)
    kind_display = serializers.CharField(source="get_kind_display", read_only=True)
    source_url = serializers.CharField(source="fact_source.source_url", read_only=True, allow_null=True)

    class Meta:
        model = InstitutionAccreditation
        fields = [
            "body",
            "body_display",
            "kind",
            "kind_display",
            "grade_or_status",
            "scope_label",
            "rank_year",
            "rank_category",
            "rank_value",
            "rank_band",
            "source_url",
        ]


class CollegeSourceDetailSerializer(serializers.ModelSerializer):
    class Meta:
        model = CollegeSourceRecord
        fields = [
            "dataset",
            "source_name",
            "source_url",
            "collected_on",
            "section_name",
            "section_type",
            "record_type",
            "heading",
            "page_title",
            "field",
            "value",
        ]


class CollegeDetailViewSerializer(CollegeListSerializer):
    phone = serializers.CharField(read_only=True)
    email = serializers.EmailField(read_only=True)
    contact_details_visible = serializers.SerializerMethodField()
    detail = serializers.SerializerMethodField()
    programs = serializers.SerializerMethodField()
    photos = serializers.SerializerMethodField()
    facilities = serializers.SerializerMethodField()
    source_facilities = serializers.SerializerMethodField()
    placements = serializers.SerializerMethodField()
    accreditations = serializers.SerializerMethodField()
    source_details = serializers.SerializerMethodField()
    profile_details = serializers.SerializerMethodField()

    class Meta(CollegeListSerializer.Meta):
        fields = CollegeListSerializer.Meta.fields + [
            "locality",
            "pincode",
            "phone",
            "email",
            "contact_details_visible",
            "about",
            "ownership",
            "institution_type",
            "source_name",
            "source_url",
            "detail",
            "programs",
            "photos",
            "facilities",
            "source_facilities",
            "placements",
            "accreditations",
            "source_details",
            "profile_details",
        ]

    def get_contact_details_visible(self, obj):
        request = self.context.get("request")
        return viewer_can_see_institution_contacts(
            getattr(request, "user", None),
            obj,
        )

    def to_representation(self, instance):
        data = super().to_representation(instance)
        if not data["contact_details_visible"]:
            data["phone"] = ""
            data["email"] = ""
        return data

    def get_detail(self, obj):
        try:
            detail = obj.detail
        except CollegeDetail.DoesNotExist:
            return None
        return CollegeDetailSerializer(detail).data

    def get_programs(self, obj):
        verified_cutoffs = CollegeCutoff.objects.filter(
            program__institution__source_records__fact_scope="CUTOFF",
            program__institution__source_records__verification_status="VERIFIED",
            program__institution__source_records__related_id=F("cutoff_id"),
        ).select_related("academic_year").distinct()
        programs = obj.college_programs.filter(is_active=True).prefetch_related(
            "specializations",
            "entrance_exams",
            Prefetch("cutoffs", queryset=verified_cutoffs),
        )
        return CollegeProgramSerializer(programs, many=True).data

    def get_photos(self, obj):
        photos = obj.photos.filter(status=True)
        return CollegePhotoSerializer(photos, many=True).data

    def get_facilities(self, obj):
        facilities = obj.college_facilities.select_related("facility")
        return CollegeFacilitySerializer(facilities, many=True).data

    def get_source_facilities(self, obj):
        names = []
        for record in self._source_records(obj):
            if record.dataset == "facilities" and record.value:
                names.extend(
                    part.strip() for part in record.value.split(";") if part.strip()
                )
        return list(dict.fromkeys(names))

    def get_placements(self, obj):
        placements = obj.college_placements.select_related("academic_year")
        return CollegePlacementSerializer(placements, many=True).data

    def get_accreditations(self, obj):
        accreditations = obj.accreditations.select_related("fact_source")
        return CollegeAccreditationSerializer(accreditations, many=True).data

    def get_source_details(self, obj):
        records = [
            record
            for record in self._source_records(obj)
            if record.dataset in {
                "affiliations",
                "placements",
                "cutoffs",
                "scholarships",
                "faculty",
            }
            and not (
                record.dataset == "placements"
                and record.record_type == "text"
                and record.heading
                and record.heading.lower().startswith(
                    "promising placement opportunities"
                )
                and record.value
                and not record.value.startswith("Enrollment :")
            )
        ]
        return CollegeSourceDetailSerializer(records, many=True).data

    def get_profile_details(self, obj):
        detail = getattr(obj, "detail", None)
        pages = getattr(detail, "profile_detail_pages", None) if detail else None
        if not pages:
            return None
        return {
            "source_name": "CollegeDekho",
            "source_url": obj.source_url,
            "collected_at": "",
            "details": {"detail_pages": pages},
        }

    @staticmethod
    def _source_records(obj):
        records = getattr(obj, "public_detail_sources", None)
        if records is not None:
            return records
        return obj.source_records.filter(
            dataset__in=(
                "facilities",
                "affiliations",
                "placements",
                "cutoffs",
                "scholarships",
                "faculty",
            )
        )


class CollegePhotoSerializer(serializers.ModelSerializer):
    class Meta:
        model = CollegePhoto
        fields = [
            "image_url",
            "source_url",
            "category",
            "caption",
            "alt_text",
            "sort_order",
        ]


class CollegeCutoffSerializer(serializers.ModelSerializer):
    academic_year_code = serializers.CharField(source="academic_year.year_code", read_only=True)

    class Meta:
        model = CollegeCutoff
        fields = [
            "cutoff_id",
            "program",
            "academic_year",
            "academic_year_code",
            "exam_name",
            "quota",
            "category",
            "round_number",
            "opening_rank",
            "closing_rank",
            "percentile_score",
        ]


class CollegeProgramSerializer(serializers.ModelSerializer):
    degree_type_display = serializers.CharField(source="get_degree_type_display", read_only=True)
    degree_level_display = serializers.CharField(
        source="get_degree_level_display",
        read_only=True,
        allow_null=True,
    )
    specializations = serializers.SerializerMethodField()
    entrance_exams = serializers.SerializerMethodField()
    cutoffs = serializers.SerializerMethodField()

    class Meta:
        model = CollegeProgram
        fields = [
            "program_id",
            "institution",
            "degree_type",
            "degree_type_display",
            "program_name",
            "specialization",
            "specializations",
            "degree_level",
            "degree_level_display",
            "duration_years",
            "seats_available",
            "annual_tuition_fee",
            "total_course_fee",
            "fee_source_text",
            "fee_source_url",
            "source_url",
            "eligibility_source_url",
            "entrance_exams_source_url",
            "eligibility_criteria",
            "accepted_exams",
            "entrance_exams",
            "is_active",
            "sort_order",
            "cutoffs",
        ]

    def get_specializations(self, obj):
        names = [row.name for row in obj.specializations.all() if row.name]
        if obj.specialization and obj.specialization not in names:
            names.insert(0, obj.specialization)
        return names

    def get_entrance_exams(self, obj):
        names = [row.exam_name for row in obj.entrance_exams.all() if row.exam_name]
        if obj.accepted_exams and obj.accepted_exams not in names:
            names.append(obj.accepted_exams)
        return names

    def get_cutoffs(self, obj):
        rows = getattr(obj, "_prefetched_objects_cache", {}).get("cutoffs")
        if rows is None:
            rows = obj.cutoffs.filter(
                program__institution__source_records__fact_scope="CUTOFF",
                program__institution__source_records__verification_status="VERIFIED",
                program__institution__source_records__related_id=F("cutoff_id"),
            ).distinct()
        return CollegeCutoffSerializer(rows, many=True).data


class CollegePlacementSerializer(serializers.ModelSerializer):
    academic_year_code = serializers.CharField(source="academic_year.year_code", read_only=True)

    class Meta:
        model = CollegePlacement
        fields = [
            "placement_id",
            "institution",
            "academic_year",
            "academic_year_code",
            "highest_package_lpa",
            "average_package_lpa",
            "median_package_lpa",
            "placement_percentage",
            "total_offers",
            "total_recruiters",
            "top_recruiters",
        ]


class CollegeDetailSerializer(serializers.ModelSerializer):
    ownership_type_display = serializers.CharField(
        source="get_ownership_type_display",
        read_only=True,
        allow_blank=True,
    )
    naac_grade_display = serializers.CharField(
        source="get_naac_grade_display",
        read_only=True,
        allow_blank=True,
    )

    class Meta:
        model = CollegeDetail
        fields = [
            "approval_bodies",
            "naac_grade",
            "naac_grade_display",
            "nba_accredited",
            "nirf_ranking",
            "university_affiliation",
            "ownership_type",
            "ownership_type_display",
            "campus_size_acres",
            "hostel_available",
        ]
