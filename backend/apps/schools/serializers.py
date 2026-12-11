import uuid

from django.contrib.auth import get_user_model
from django.db import transaction
from django.utils.text import slugify
from rest_framework import serializers

from apps.colleges.models import College, CollegeCategory, CollegeCategoryAssignment
from apps.contact_validation import normalize_phone_number
from apps.turnstile import verify_turnstile
from apps.geography.models import City
from apps.geography.serializers import (
    CountryListSerializer,
    StateListSerializer,
    CityListSerializer,
    LocationListSerializer,
)

from config.school_media import SchoolMediaUrlMixin, cover_image_url_for_school, rewrite_school_media_url

from .models import (
    Board,
    SchoolType,
    Grade,
    Facility,
    School,
    SchoolPhoto,
    SchoolVideo,
    SchoolFacility,
    SchoolGrade,
    SchoolFAQ,
    FeaturedPromotion,
)


def captured_source_fee_text(note):
    """Return the amount quoted by an import note, or the note itself."""
    prefix = "CollegeDekho lists "
    text = note or ""
    if text.startswith(prefix) and text[len(prefix):].startswith("'"):
        quoted = text[len(prefix) + 1:]
        end = quoted.find("';")
        if end > 0:
            return quoted[:end]
    return text


def featured_promotion_payload(school, request):
    """Public banner fields for an active promotion, or None."""
    try:
        promotion = school.featured_promotion
    except FeaturedPromotion.DoesNotExist:
        return None
    if promotion is None or not promotion.is_publicly_active():
        return None

    highlights = [
        line.strip()
        for line in (promotion.highlights or "").splitlines()
        if line.strip()
    ][:4]
    if not highlights:
        facilities = getattr(school, "_prefetched_school_facilities", None)
        if facilities is None:
            facilities = getattr(school, "_prefetched_objects_cache", {}).get("school_facilities")
        if facilities is None:
            facilities = school.school_facilities.filter(available=True).select_related("facility")
        highlights = [
            row.facility.facility_name
            for row in facilities
            if getattr(row, "available", True) and getattr(row, "facility_id", None)
        ][:4]

    return {
        "label": promotion.label,
        "label_display": promotion.get_label_display(),
        "heading": promotion.heading,
        "description": promotion.description,
        "highlights": highlights,
        "banner_url": rewrite_school_media_url(promotion.banner_url, request) if promotion.banner_url else "",
        "priority": promotion.priority,
    }
from .seo import school_seo_keywords


# ======================================================================
# BOARD
# ======================================================================

class BoardListSerializer(serializers.ModelSerializer):
    class Meta:
        model = Board
        fields = [
            'board_id',
            'board_code',
            'board_name',
            'slug',
            'status',
            'updated_at',
        ]


class BoardDetailSerializer(serializers.ModelSerializer):
    class Meta:
        model = Board
        fields = [
            'board_id',
            'board_code',
            'board_name',
            'slug',
            'status',
            'created_at',
            'updated_at',
        ]
        read_only_fields = [
            'board_id',
            'slug',
            'created_at',
            'updated_at',
        ]


# ======================================================================
# SCHOOL TYPE
# ======================================================================

class SchoolTypeListSerializer(serializers.ModelSerializer):
    type_name = serializers.SerializerMethodField()

    class Meta:
        model = SchoolType
        fields = [
            'school_type_id',
            'type_code',
            'type_name',
            'slug',
            'status',
        ]

    def get_type_name(self, obj):
        name = obj.type_name or ""
        compact = name.lower().replace("-", " ")
        if "day cum" in compact or "daycum" in compact.replace(" ", ""):
            return "Day Boarding School"
        return name


class SchoolFAQSerializer(serializers.ModelSerializer):
    class Meta:
        model = SchoolFAQ
        fields = [
            "faq_id",
            "question",
            "answer",
            "category",
            "page_scope",
            "institution_type",
            "college_category",
        ]
        read_only_fields = fields


class SchoolTypeDetailSerializer(serializers.ModelSerializer):
    class Meta:
        model = SchoolType
        fields = [
            'school_type_id',
            'type_code',
            'type_name',
            'slug',
            'status',
            'created_at',
            'updated_at',
        ]
        read_only_fields = [
            'school_type_id',
            'slug',
            'created_at',
            'updated_at',
        ]


# ======================================================================
# GRADE
# ======================================================================

class GradeListSerializer(serializers.ModelSerializer):
    class Meta:
        model = Grade
        fields = [
            'grade_id',
            'grade_code',
            'grade_name',
            'sort_order',
            'status',
        ]


class GradeDetailSerializer(serializers.ModelSerializer):
    class Meta:
        model = Grade
        fields = [
            'grade_id',
            'grade_code',
            'grade_name',
            'sort_order',
            'status',
            'created_at',
            'updated_at',
        ]
        read_only_fields = [
            'grade_id',
            'created_at',
            'updated_at',
        ]


# ======================================================================
# FACILITY
# ======================================================================

class FacilityListSerializer(serializers.ModelSerializer):
    class Meta:
        model = Facility
        fields = [
            'facility_id',
            'facility_code',
            'category',
            'facility_name',
            'slug',
            'icon_url',
            'status',
        ]


class FacilityDetailSerializer(serializers.ModelSerializer):
    class Meta:
        model = Facility
        fields = [
            'facility_id',
            'facility_code',
            'category',
            'facility_name',
            'slug',
            'icon_url',
            'description',
            'status',
            'created_at',
            'updated_at',
        ]
        read_only_fields = [
            'facility_id',
            'slug',
            'created_at',
            'updated_at',
        ]


# ======================================================================
# SCHOOL — LIST
# ======================================================================

class SchoolInstitutionCategoryFieldsMixin:
    def get_institution_categories(self, obj):
        categories = {link.category for link in obj.category_links.all()}
        if obj.institution_category:
            categories.add(obj.institution_category)
        return [
            category
            for category, _label in School.INSTITUTION_CATEGORY_CHOICES
            if category in categories
        ]

    def get_institution_category_display(self, obj):
        labels = dict(School.INSTITUTION_CATEGORY_CHOICES)
        categories = self.get_institution_categories(obj)
        return ", ".join(labels[category] for category in categories) or ""


class SchoolListSerializer(
    SchoolInstitutionCategoryFieldsMixin,
    SchoolMediaUrlMixin,
    serializers.ModelSerializer,
):
    country_id = serializers.UUIDField(
        source='country.country_id',
        read_only=True,
    )
    country_name = serializers.CharField(
        source='country.country_name',
        read_only=True,
    )
    country_slug = serializers.SlugField(
        source='country.slug',
        read_only=True,
    )

    state_id = serializers.UUIDField(
        source='state.state_id',
        read_only=True,
    )
    state_name = serializers.CharField(
        source='state.state_name',
        read_only=True,
    )
    state_slug = serializers.SlugField(
        source='state.slug',
        read_only=True,
    )

    city_id = serializers.UUIDField(
        source='city.city_id',
        read_only=True,
    )
    city_name = serializers.CharField(
        source='city.city_name',
        read_only=True,
    )
    city_slug = serializers.SlugField(
        source='city.slug',
        read_only=True,
    )

    location_id = serializers.UUIDField(
        source='location.location_id',
        read_only=True,
        allow_null=True,
    )
    location_name = serializers.CharField(
        source='location.location_name',
        read_only=True,
        allow_null=True,
    )
    location_slug = serializers.SlugField(
        source='location.slug',
        read_only=True,
        allow_null=True,
    )

    boards_detail = BoardListSerializer(source='boards', many=True, read_only=True)
    school_types_detail = SchoolTypeListSerializer(
        source='school_types',
        many=True,
        read_only=True,
    )
    board_id = serializers.SerializerMethodField()
    board_name = serializers.SerializerMethodField()
    school_type_id = serializers.SerializerMethodField()
    school_type_name = serializers.SerializerMethodField()

    gender = serializers.CharField(
        source='get_gender_display',
        read_only=True,
    )
    ownership_type = serializers.CharField(read_only=True, allow_blank=True)
    ownership_type_display = serializers.CharField(
        source='get_ownership_type_display',
        read_only=True,
        allow_blank=True,
    )
    verification_status = serializers.CharField(
        source='get_verification_status_display',
        read_only=True,
    )
    annual_fee = serializers.SerializerMethodField()
    school_image_url = serializers.SerializerMethodField()
    school_photos = serializers.SerializerMethodField()
    videos_count = serializers.SerializerMethodField()
    average_rating = serializers.SerializerMethodField()
    review_count = serializers.SerializerMethodField()
    actual_review_count = serializers.SerializerMethodField()
    actual_view_count = serializers.SerializerMethodField()
    display_review_count = serializers.SerializerMethodField()
    display_view_count = serializers.SerializerMethodField()
    actual_review_count = serializers.SerializerMethodField()
    actual_view_count = serializers.SerializerMethodField()
    display_review_count = serializers.SerializerMethodField()
    display_view_count = serializers.SerializerMethodField()
    shortlist_count = serializers.IntegerField(read_only=True)
    academics_rating = serializers.FloatField(read_only=True, allow_null=True)
    facilities_rating = serializers.FloatField(read_only=True, allow_null=True)
    safety_rating = serializers.FloatField(read_only=True, allow_null=True)
    communication_rating = serializers.FloatField(read_only=True, allow_null=True)
    grades_range = serializers.SerializerMethodField()
    promotion = serializers.SerializerMethodField()
    institution_categories = serializers.SerializerMethodField()
    institution_category_display = serializers.SerializerMethodField()

    class Meta:
        model = School
        fields = [
            'school_id',
            'institution_category',
            'institution_categories',
            'institution_category_display',
            'school_code',
            'school_name',
            'short_name',
            'school_logo_url',
            'school_image_url',
            'school_photos',
            'videos_count',
            'slug',
            'average_rating',
            'review_count',
            'actual_review_count',
            'display_review_count',
            'actual_view_count',
            'display_view_count',
            'actual_review_count',
            'display_review_count',
            'actual_view_count',
            'display_view_count',
            'shortlist_count',
            'academics_rating',
            'facilities_rating',
            'safety_rating',
            'communication_rating',
            'grades_range',

            'country_id',
            'country_name',
            'country_slug',

            'state_id',
            'state_name',
            'state_slug',

            'city_id',
            'city_name',
            'city_slug',

            'location_id',
            'location_name',
            'location_slug',

            'boards_detail',
            'school_types_detail',
            'board_id',
            'board_name',

            'school_type_id',
            'school_type_name',
            'annual_fee',

            'gender',
            'ownership_type',
            'ownership_type_display',
            'verification_status',

            'pincode',
            'address',
            'lat',
            'lng',
            'phone',
            'email',
            'website',
            'principal_name',
            'tagline',
            'admission_open',
            'established_year',
            'student_teacher_ratio',
            'boarding_required',
            'is_featured',
            'promotion',
            'status',
            'published_at',
            'updated_at',
        ]

        read_only_fields = [
            'school_id',
            'slug',
            'published_at',
        ]

    def _first_classifications(self, obj):
        boards = list(obj.boards.all())
        school_types = list(obj.school_types.all())
        return (boards[0] if boards else None, school_types[0] if school_types else None)

    def get_board_id(self, obj):
        board, _ = self._first_classifications(obj)
        return str(board.board_id) if board else None

    def get_board_name(self, obj):
        from .display import board_label
        board, _ = self._first_classifications(obj)
        return board_label(board) if board else None

    def get_school_type_id(self, obj):
        _, school_type = self._first_classifications(obj)
        return str(school_type.school_type_id) if school_type else None

    def get_school_type_name(self, obj):
        _, school_type = self._first_classifications(obj)
        return school_type.type_name if school_type else None

    def get_annual_fee(self, obj):
        return getattr(obj, 'annual_fee', None)

    def get_school_image_url(self, obj):
        return rewrite_school_media_url(
            cover_image_url_for_school(obj),
            self.context.get("request"),
        )

    def get_school_photos(self, obj):
        photos = getattr(obj, 'active_photos', None)
        if photos is None:
            photos = obj.photos.filter(status=True).order_by(
                'sort_order',
                'created_at',
            )
        return SchoolPhotoListSerializer(
            photos[:3],
            many=True,
            context=self.context,
        ).data

    def get_videos_count(self, obj):
        if hasattr(obj, 'videos_count'):
            return obj.videos_count
        videos = getattr(obj, 'active_videos', None)
        if videos is not None:
            return len(videos)
        return obj.videos.filter(status=True).count()

    def get_average_rating(self, obj):
        value = getattr(obj, 'average_rating', None)
        return round(float(value), 1) if value is not None else None

    def get_review_count(self, obj):
        return int(obj.display_review_count)

    def get_actual_review_count(self, obj):
        return int(obj.actual_review_count)

    def get_actual_view_count(self, obj):
        return int(obj.actual_view_count)

    def get_display_review_count(self, obj):
        return int(obj.display_review_count)

    def get_display_view_count(self, obj):
        return int(obj.display_view_count)

    def get_actual_review_count(self, obj):
        return int(obj.actual_review_count)

    def get_actual_view_count(self, obj):
        return int(obj.actual_view_count)

    def get_display_review_count(self, obj):
        return int(obj.display_review_count)

    def get_display_view_count(self, obj):
        return int(obj.display_view_count)

    def get_grades_range(self, obj):
        """Human readable class range, e.g. "Nursery - Class 12"."""
        from .display import format_grade_label, grade_sort_value

        school_grades = getattr(obj, 'school_grades', None)
        if school_grades is None:
            return None
        grades = [
            item.grade
            for item in school_grades.all()
            if getattr(item, 'is_active', True) and item.grade is not None
        ]
        if not grades:
            return None
        first = min(grades, key=grade_sort_value)
        last = max(grades, key=grade_sort_value)
        start = format_grade_label(first.grade_name, first.grade_code)
        end = format_grade_label(last.grade_name, last.grade_code)
        if start == end:
            return start
        return f"{start} - {end}"

    def get_promotion(self, obj):
        return featured_promotion_payload(obj, self.context.get("request"))


class SchoolPhotoListSerializer(SchoolMediaUrlMixin, serializers.ModelSerializer):
    class Meta:
        model = SchoolPhoto
        fields = [
            'photo_id',
            'photo_url',
            'caption',
            'alt_text',
            'category',
            'sort_order',
        ]


class SchoolVideoListSerializer(SchoolMediaUrlMixin, serializers.ModelSerializer):
    class Meta:
        model = SchoolVideo
        fields = [
            'video_id',
            'video_url',
            'thumbnail_url',
            'caption',
            'category',
            'sort_order',
        ]


# ======================================================================
# SCHOOL — DETAIL
# ======================================================================

class SchoolDetailSerializer(
    SchoolInstitutionCategoryFieldsMixin,
    SchoolMediaUrlMixin,
    serializers.ModelSerializer,
):
    is_featured = serializers.BooleanField(read_only=True)

    country_detail = CountryListSerializer(
        source='country',
        read_only=True,
    )
    state_detail = StateListSerializer(
        source='state',
        read_only=True,
    )
    city_detail = CityListSerializer(
        source='city',
        read_only=True,
    )
    location_detail = LocationListSerializer(
        source='location',
        read_only=True,
        allow_null=True,
    )
    boards = serializers.PrimaryKeyRelatedField(
        many=True,
        queryset=Board.objects.all(),
        allow_empty=False,
        required=False,
    )
    school_types = serializers.PrimaryKeyRelatedField(
        many=True,
        queryset=SchoolType.objects.all(),
        allow_empty=False,
        required=False,
    )
    boards_detail = BoardListSerializer(source='boards', many=True, read_only=True)
    school_types_detail = SchoolTypeListSerializer(
        source='school_types',
        many=True,
        read_only=True,
    )
    board = serializers.SerializerMethodField()
    board_detail = serializers.SerializerMethodField()
    school_type = serializers.SerializerMethodField()
    school_type_detail = serializers.SerializerMethodField()
    ownership_type = serializers.CharField(read_only=True, allow_blank=True)
    ownership_type_display = serializers.CharField(
        source='get_ownership_type_display',
        read_only=True,
        allow_blank=True,
    )

    grades_offered_detail = serializers.SerializerMethodField()
    school_image_url = serializers.SerializerMethodField()
    facilities_detail = serializers.SerializerMethodField()
    admission_resources_detail = serializers.SerializerMethodField()
    photos_detail = serializers.SerializerMethodField()
    videos_detail = serializers.SerializerMethodField()
    average_rating = serializers.SerializerMethodField()
    review_count = serializers.SerializerMethodField()
    seo_keywords = serializers.SerializerMethodField()
    promotion = serializers.SerializerMethodField()
    institution_categories = serializers.SerializerMethodField()
    institution_category_display = serializers.SerializerMethodField()
    boarding_profile = serializers.SerializerMethodField()

    class Meta:
        model = School
        fields = [
            'school_id',
            'institution_category',
            'institution_categories',
            'institution_category_display',
            'school_code',
            'school_name',
            'short_name',
            'school_logo_url',
            'school_image_url',
            'slug',
            'average_rating',
            'review_count',

            'country',
            'country_detail',
            'state',
            'state_detail',
            'city',
            'city_detail',
            'location',
            'location_detail',

            'boards',
            'boards_detail',
            'school_types',
            'school_types_detail',
            'board',
            'board_detail',
            'school_type',
            'school_type_detail',

            'gender',
            'ownership_type',
            'ownership_type_display',
            'established_year',
            'student_teacher_ratio',
            'pincode',
            'address',
            'lat',
            'lng',
            'phone',
            'email',
            'website',
            'principal_name',
            'tagline',
            'about',
            'seo_title',
            'seo_description',
            'admission_open',
            'boarding_required',
            'is_featured',
            'promotion',
            'status',
            'verification_status',
            'published_at',
            'created_at',
            'updated_at',
            'seo_keywords',

            'grades_offered_detail',
            'facilities_detail',
            'admission_resources_detail',
            'photos_detail',
            'videos_detail',
            'boarding_profile',
        ]

        read_only_fields = [
            'school_id',
            'slug',
            'verification_status',
            'published_at',
            'created_at',
            'updated_at',
        ]

    def to_internal_value(self, data):
        data = data.copy()
        if 'boards' not in data and 'board' in data:
            data['boards'] = [data['board']]
        if 'school_types' not in data and 'school_type' in data:
            data['school_types'] = [data['school_type']]
        return super().to_internal_value(data)

    def validate(self, attrs):
        attrs = super().validate(attrs)
        if not getattr(self, 'partial', False):
            for field in ('boards', 'school_types'):
                if field not in attrs:
                    raise serializers.ValidationError({
                        field: 'At least one value is required.'
                    })
        return attrs

    def _first_classifications(self, obj):
        boards = list(obj.boards.all())
        school_types = list(obj.school_types.all())
        return (boards[0] if boards else None, school_types[0] if school_types else None)

    def get_seo_keywords(self, obj):
        return school_seo_keywords(obj)

    def get_promotion(self, obj):
        return featured_promotion_payload(obj, self.context.get("request"))

    def get_school_image_url(self, obj):
        return rewrite_school_media_url(
            cover_image_url_for_school(obj),
            self.context.get("request"),
        )

    def get_board(self, obj):
        board, _ = self._first_classifications(obj)
        return str(board.board_id) if board else None

    def get_board_detail(self, obj):
        board, _ = self._first_classifications(obj)
        return BoardListSerializer(board).data if board else None

    def get_school_type(self, obj):
        _, school_type = self._first_classifications(obj)
        return str(school_type.school_type_id) if school_type else None

    def get_school_type_detail(self, obj):
        _, school_type = self._first_classifications(obj)
        return SchoolTypeListSerializer(school_type).data if school_type else None

    def get_grades_offered_detail(self, obj):
        """Return active grades offered by the school."""

        grades = getattr(
            obj,
            '_prefetched_school_grades',
            None,
        )

        if grades is None:
            grades = (
                obj.school_grades
                .filter(is_active=True)
                .select_related('grade')
                .order_by('grade__sort_order')
            )

        result = []

        from .display import format_grade_label, grade_sort_value

        ordered = []
        for school_grade in grades:
            if not school_grade.is_active:
                continue
            grade = school_grade.grade
            ordered.append((grade_sort_value(grade), school_grade, grade))
        ordered.sort(key=lambda row: row[0])

        for _, school_grade, grade in ordered:
            result.append({
                'school_grade_id': str(
                    school_grade.school_grade_id
                ),
                'grade_id': str(grade.grade_id),
                'grade_code': grade.grade_code,
                'grade_name': format_grade_label(grade.grade_name, grade.grade_code),
                'sort_order': grade_sort_value(grade)[0],
                'seats_available': school_grade.seats_available,
                'entry_age_min': school_grade.entry_age_min,
                'entry_age_max': school_grade.entry_age_max,
            })

        return result

    def get_facilities_detail(self, obj):
        """Return facilities currently available at the school."""

        facilities = getattr(
            obj,
            '_prefetched_school_facilities',
            None,
        )

        if facilities is None:
            facilities = (
                obj.school_facilities
                .filter(available=True)
                .select_related('facility')
                .order_by(
                    'facility__category',
                    'facility__facility_name',
                )
            )

        result = []

        for school_facility in facilities:
            if not school_facility.available:
                continue

            facility = school_facility.facility

            result.append({
                'school_facility_id': str(
                    school_facility.school_facility_id
                ),
                'facility_id': str(facility.facility_id),
                'facility_code': facility.facility_code,
                'facility_name': facility.facility_name,
                'category': facility.category,
                'icon_url': facility.icon_url or None,
                'quantity_or_capacity': (
                    school_facility.quantity_or_capacity
                ),
                'description': school_facility.description or None,
            })

        return result

    def get_admission_resources_detail(self, obj):
        resources = obj.admission_resources.filter(status=True)
        return [
            {
                "resource_id": str(resource.resource_id),
                "resource_type": resource.resource_type,
                "title": resource.title,
                "description": resource.description,
                "document_url": resource.document_url,
            }
            for resource in resources
        ]

    def get_photos_detail(self, obj):
        photos = getattr(obj, 'active_photos', None)
        if photos is None:
            photos = obj.photos.filter(status=True).order_by(
                'sort_order',
                'created_at',
            )
        return SchoolPhotoListSerializer(photos, many=True, context=self.context).data

    def get_videos_detail(self, obj):
        videos = getattr(obj, 'active_videos', None)
        if videos is None:
            videos = obj.videos.filter(status=True).order_by(
                'sort_order',
                'created_at',
            )
        return SchoolVideoListSerializer(videos, many=True, context=self.context).data

    def get_boarding_profile(self, obj):
        if obj.institution_category != School.CATEGORY_BOARDING_SCHOOL:
            return None
        try:
            profile = obj.boarding_profile
        except Exception:
            return None
        source = getattr(profile, "fact_source", None)
        if source is None or source.verification_status != "VERIFIED":
            return None
        payload = {
            "boarding_pattern": profile.get_boarding_pattern_display() if profile.boarding_pattern else "",
            "hostel_available": profile.hostel_available,
            "hostel_capacity": profile.hostel_capacity,
            "accommodation_notes": profile.accommodation_notes,
            "meals_provided": profile.meals_provided,
            "meals_notes": profile.meals_notes,
            "medical_support_available": profile.medical_support_available,
            "safety_notes": profile.safety_notes,
        }
        has_fact = any([
            payload["boarding_pattern"],
            payload["hostel_capacity"],
            payload["accommodation_notes"],
            payload["meals_notes"],
            payload["safety_notes"],
            payload["hostel_available"] is not None,
            payload["meals_provided"] is not None,
            payload["medical_support_available"] is not None,
        ])
        return payload if has_fact else None

    def get_average_rating(self, obj):
        value = getattr(obj, 'average_rating', None)
        return round(float(value), 1) if value is not None else None

    def get_review_count(self, obj):
        return int(obj.display_review_count)


# ======================================================================
# SCHOOL FACILITY — LIST
# ======================================================================

class SchoolFacilityListSerializer(serializers.ModelSerializer):
    school_name = serializers.CharField(
        source='school.school_name',
        read_only=True,
    )
    facility_name = serializers.CharField(
        source='facility.facility_name',
        read_only=True,
    )
    category = serializers.CharField(
        source='facility.category',
        read_only=True,
    )

    class Meta:
        model = SchoolFacility
        fields = [
            'school_facility_id',
            'school',
            'school_name',
            'facility',
            'facility_name',
            'category',
            'available',
            'quantity_or_capacity',
            'description',
        ]


# ======================================================================
# SCHOOL FACILITY — DETAIL
# ======================================================================

class SchoolFacilityDetailSerializer(serializers.ModelSerializer):
    school_detail = SchoolListSerializer(
        source='school',
        read_only=True,
    )
    facility_detail = FacilityListSerializer(
        source='facility',
        read_only=True,
    )

    class Meta:
        model = SchoolFacility
        fields = [
            'school_facility_id',
            'school',
            'school_detail',
            'facility',
            'facility_detail',
            'available',
            'quantity_or_capacity',
            'description',
            'created_at',
            'updated_at',
        ]

        read_only_fields = [
            'school_facility_id',
            'created_at',
            'updated_at',
        ]


# ======================================================================
# SCHOOL GRADE — LIST
# ======================================================================

class SchoolGradeListSerializer(serializers.ModelSerializer):
    school_id = serializers.UUIDField(
        source='school.school_id',
        read_only=True,
    )
    school_code = serializers.CharField(
        source='school.school_code',
        read_only=True,
    )
    school_name = serializers.CharField(
        source='school.school_name',
        read_only=True,
    )

    grade_id = serializers.UUIDField(
        source='grade.grade_id',
        read_only=True,
    )
    grade_code = serializers.CharField(
        source='grade.grade_code',
        read_only=True,
    )
    grade_name = serializers.CharField(
        source='grade.grade_name',
        read_only=True,
    )
    sort_order = serializers.IntegerField(
        source='grade.sort_order',
        read_only=True,
    )

    class Meta:
        model = SchoolGrade
        fields = [
            'school_grade_id',
            'school_id',
            'school_code',
            'school_name',
            'grade_id',
            'grade_code',
            'grade_name',
            'sort_order',
            'seats_available',
            'entry_age_min',
            'entry_age_max',
            'is_active',
        ]


# ======================================================================
# SCHOOL GRADE — DETAIL
# ======================================================================

class SchoolGradeDetailSerializer(serializers.ModelSerializer):
    school_detail = SchoolListSerializer(
        source='school',
        read_only=True,
    )
    grade_detail = GradeListSerializer(
        source='grade',
        read_only=True,
    )

    class Meta:
        model = SchoolGrade
        fields = [
            'school_grade_id',
            'school',
            'school_detail',
            'grade',
            'grade_detail',
            'seats_available',
            'entry_age_min',
            'entry_age_max',
            'is_active',
            'created_at',
            'updated_at',
        ]

        read_only_fields = [
            'school_grade_id',
            'created_at',
            'updated_at',
        ]


# ======================================================================
# SCHOOL SELF-REGISTRATION (public onboarding)
# Creates a PENDING school + its SCHOOL_ADMIN login in one atomic step.
# The account stays unusable until a staff/super admin verifies the school.
# ======================================================================

def next_school_code() -> str:
    """Sequential school code, e.g. SCH0001."""
    codes = School.objects.filter(school_code__regex=r'^SCH\d+$').values_list(
        'school_code', flat=True
    )
    highest = max((int(code[3:]) for code in codes), default=0)
    return f'SCH{highest + 1:04d}'


class SchoolRegistrationSerializer(serializers.Serializer):
    """Public institution sign-up → pending institution + SCHOOL_ADMIN user."""

    # ---- Institution profile ----
    institution_category = serializers.ChoiceField(
        choices=[choice[0] for choice in School.INSTITUTION_CATEGORY_CHOICES],
        required=False,
        default=School.CATEGORY_BOARDING_SCHOOL,
    )
    school_name = serializers.CharField(max_length=255)
    city = serializers.UUIDField()
    address = serializers.CharField(max_length=500)
    pincode = serializers.CharField(max_length=20, required=False, allow_blank=True)
    school_phone = serializers.CharField(max_length=50, required=False, allow_blank=True)
    school_email = serializers.EmailField(required=False, allow_blank=True)
    website = serializers.URLField(required=False, allow_blank=True)
    established_year = serializers.IntegerField(required=False, allow_null=True)
    gender = serializers.ChoiceField(
        choices=[choice[0] for choice in School.GENDER_CHOICES],
        required=False,
        default='COED',
    )
    boards = serializers.ListField(
        child=serializers.UUIDField(), required=False, allow_empty=True
    )
    school_types = serializers.ListField(
        child=serializers.UUIDField(), required=False, allow_empty=True
    )

    # ---- Primary contact / login credentials ----
    contact_full_name = serializers.CharField(max_length=150)
    designation = serializers.CharField(max_length=100, required=False, allow_blank=True)
    username = serializers.CharField(max_length=150)
    email = serializers.EmailField()
    phone = serializers.CharField(max_length=50)
    password = serializers.CharField(min_length=8, write_only=True)
    password_confirm = serializers.CharField(min_length=8, write_only=True)

    def validate_email(self, value):
        value = value.strip().lower()
        User = get_user_model()
        if User.objects.filter(email__iexact=value).exists():
            raise serializers.ValidationError(
                'Unable to register using those details.'
            )
        return value

    def validate_school_email(self, value):
        return value.strip()

    def validate_school_phone(self, value):
        return normalize_phone_number(value) if value.strip() else value

    def validate_username(self, value):
        User = get_user_model()
        if User.objects.filter(username__iexact=value).exists():
            raise serializers.ValidationError('This username is already taken.')
        return value

    def validate_phone(self, value):
        return normalize_phone_number(value)

    def validate_city(self, value):
        try:
            return City.objects.select_related('state__country').get(
                pk=value, status=True
            )
        except City.DoesNotExist:
            raise serializers.ValidationError('Choose a valid city.')

    def validate(self, data):
        request = self.context.get("request")
        if request is not None:
            verify_turnstile(request)
        if data['password'] != data['password_confirm']:
            raise serializers.ValidationError(
                {'password_confirm': 'Passwords do not match.'}
            )
        if data.get('established_year') and not (
            1800 <= data['established_year'] <= 2100
        ):
            raise serializers.ValidationError(
                {'established_year': 'Enter a year between 1800 and 2100.'}
            )

        boards = Board.objects.filter(pk__in=data.get('boards') or [])
        school_types = SchoolType.objects.filter(
            pk__in=data.get('school_types') or []
        )
        if data.get('boards') and boards.count() != len(set(data['boards'])):
            raise serializers.ValidationError({'boards': 'Choose valid boards.'})
        if data.get('school_types') and school_types.count() != len(
            set(data['school_types'])
        ):
            raise serializers.ValidationError(
                {'school_types': 'Choose valid school types.'}
            )
        data['_boards'] = list(boards)
        data['_school_types'] = list(school_types)
        return data

    @transaction.atomic
    def create(self, validated_data):
        User = get_user_model()
        from apps.users.models import SchoolAdminProfile

        city = validated_data['city']
        contact_name = validated_data['contact_full_name'].strip()
        first_name, _, last_name = contact_name.partition(' ')
        category = validated_data.get(
            'institution_category',
            School.CATEGORY_BOARDING_SCHOOL,
        )
        school = None
        college = None

        if category == School.CATEGORY_BOARDING_SCHOOL:
            school = School.objects.create(
                school_code=next_school_code(),
                school_name=validated_data['school_name'].strip(),
                country=city.state.country,
                state=city.state,
                city=city,
                address=validated_data['address'].strip(),
                pincode=validated_data.get('pincode', ''),
                phone=validated_data.get('school_phone', ''),
                email=validated_data.get('school_email', ''),
                established_year=validated_data.get('established_year'),
                gender=validated_data.get('gender', 'COED'),
                principal_name=contact_name[:100],
                institution_category=category,
                status=False,
                verification_status='PENDING',
            )
            school.boards.set(validated_data['_boards'])
            school.school_types.set(validated_data['_school_types'])
        else:
            college_category = (
                College.CATEGORY_ENGINEERING
                if category == School.CATEGORY_ENGINEERING_COLLEGE
                else College.CATEGORY_MANAGEMENT
            )
            name = validated_data['school_name'].strip()
            base_slug = slugify(name)[:280] or "college"
            slug = base_slug
            if College.objects.filter(slug=slug).exists():
                slug = f"{base_slug}-{uuid.uuid4().hex[:12]}"
            college = College.objects.create(
                college_code=f"ADM{uuid.uuid4().hex[:16].upper()}",
                college_name=name,
                slug=slug,
                country=city.state.country,
                state=city.state,
                city=city,
                address=validated_data['address'].strip(),
                pincode=validated_data.get('pincode', ''),
                phone=validated_data.get('school_phone', ''),
                email=validated_data.get('school_email', ''),
                website=validated_data.get('website', ''),
                established_year=validated_data.get('established_year'),
                source_name="AdmissionTeam registration",
                status=False,
                verification_status='PENDING',
            )
            college_category_record, _ = CollegeCategory.objects.get_or_create(
                category=college_category,
            )
            CollegeCategoryAssignment.objects.create(
                college=college,
                category=college_category_record,
            )

        user = User.objects.create_user(
            username=validated_data['username'],
            email=validated_data['email'],
            password=validated_data['password'],
            first_name=first_name,
            last_name=last_name,
            phone=validated_data['phone'],
            role=User.ROLE_SCHOOL_ADMIN,
            is_email_verified=False,
        )
        SchoolAdminProfile.objects.create(
            user=user,
            school=school,
            college=college,
            designation=validated_data.get('designation', ''),
        )
        return school or college


class SchoolPortalSerializer(SchoolMediaUrlMixin, serializers.ModelSerializer):
    """Fields a school administrator can maintain on their assigned school."""

    phone = serializers.CharField(
        required=False,
        allow_blank=True,
        max_length=50,
    )
    email = serializers.EmailField(required=False, allow_blank=True)
    student_teacher_ratio = serializers.IntegerField(
        required=False,
        allow_null=True,
        min_value=1,
        max_value=32767,
    )
    pending_profile_change = serializers.SerializerMethodField()

    class Meta:
        model = School
        fields = [
            "school_id",
            "school_name",
            "school_code",
            "short_name",
            "tagline",
            "about",
            "website",
            "phone",
            "email",
            "principal_name",
            "address",
            "pincode",
            "established_year",
            "student_teacher_ratio",
            "gender",
            "school_logo_url",
            "school_image_url",
            "admission_open",
            "boards",
            "school_types",
            "verification_status",
            "pending_profile_change",
        ]
        read_only_fields = [
            "school_id",
            "school_name",
            "school_code",
            "verification_status",
            "pending_profile_change",
        ]

    def get_pending_profile_change(self, obj):
        from .models import SchoolProfileChange

        pending = obj.profile_changes.filter(
            status=SchoolProfileChange.STATUS_PENDING
        ).order_by("-submitted_at", "-pk").first()
        if pending is None:
            return None
        return {
            "submitted_at": pending.submitted_at,
            "changed_fields": list(pending.changes),
        }

    def validate_phone(self, value):
        return normalize_phone_number(value) if value.strip() else value

    def validate_boards(self, value):
        if not value:
            raise serializers.ValidationError("Choose at least one education board.")
        return value

    def validate_school_types(self, value):
        if not value:
            raise serializers.ValidationError("Choose at least one school type.")
        return value

    def validate_established_year(self, value):
        if value is None:
            return value
        if value < 1800 or value > 2100:
            raise serializers.ValidationError("Enter a year between 1800 and 2100.")
        return value
