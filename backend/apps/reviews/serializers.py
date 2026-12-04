from rest_framework import serializers

from config.school_media import SchoolMediaUrlMixin
from apps.colleges.models import College
from apps.turnstile import verify_turnstile

from .models import Review


class ReviewListSerializer(SchoolMediaUrlMixin, serializers.ModelSerializer):
    """Lean payload for listing reviews."""

    school_id = serializers.SerializerMethodField()
    school_name = serializers.SerializerMethodField()
    school_slug = serializers.SerializerMethodField()
    school_image_url = serializers.SerializerMethodField()
    school_logo_url = serializers.SerializerMethodField()
    school_country_slug = serializers.SerializerMethodField()
    school_state_slug = serializers.SerializerMethodField()
    school_city_slug = serializers.SerializerMethodField()
    school_location_slug = serializers.SerializerMethodField()
    school_city_name = serializers.SerializerMethodField()
    school_state_name = serializers.SerializerMethodField()
    college_id = serializers.UUIDField(source="college.college_id", read_only=True, allow_null=True)
    college_name = serializers.CharField(source="college.college_name", read_only=True, allow_null=True)
    college_slug = serializers.SlugField(source="college.slug", read_only=True, allow_null=True)
    institution_type = serializers.SerializerMethodField()
    school_type_name = serializers.SerializerMethodField()
    school_type_names = serializers.SerializerMethodField()
    author_name = serializers.CharField(source="display_name", read_only=True)

    def get_school_id(self, obj):
        return obj.school_id or obj.college_id

    def get_school_name(self, obj):
        return obj.school.school_name if obj.school_id else obj.college.college_name

    def get_school_slug(self, obj):
        return obj.school.slug if obj.school_id else obj.college.slug

    def get_school_image_url(self, obj):
        return obj.school.school_image_url if obj.school_id else obj.college.cover_image_url

    def get_school_logo_url(self, obj):
        return obj.school.school_logo_url if obj.school_id else obj.college.logo_url

    def get_school_country_slug(self, obj):
        return obj.school.country.slug if obj.school_id else obj.college.country.slug

    def get_school_state_slug(self, obj):
        return obj.school.state.slug if obj.school_id else obj.college.state.slug

    def get_school_city_slug(self, obj):
        return obj.school.city.slug if obj.school_id else obj.college.city.slug

    def get_school_location_slug(self, obj):
        return obj.school.location.slug if obj.school_id and obj.school.location_id else None

    def get_school_city_name(self, obj):
        return obj.school.city.city_name if obj.school_id else obj.college.city.city_name

    def get_school_state_name(self, obj):
        return obj.school.state.state_name if obj.school_id else obj.college.state.state_name

    college_categories = serializers.SerializerMethodField()

    def get_college_categories(self, obj):
        if not obj.college_id:
            return []
        return [
            assignment.category.category
            for assignment in obj.college.category_assignments.all()
            if assignment.category_id
        ]

    def get_institution_type(self, obj):
        return "SCHOOL" if obj.school_id else "COLLEGE"

    def get_school_type_names(self, obj):
        if not obj.school_id:
            return []
        return [school_type.type_name for school_type in obj.school.school_types.all()]

    def get_school_type_name(self, obj):
        names = self.get_school_type_names(obj)
        return names[0] if names else None

    class Meta:
        model = Review
        fields = [
            "review_id",
            "school_id",
            "school_name",
            "school_slug",
            "college_id",
            "college_name",
            "college_slug",
            "college_categories",
            "institution_type",
            "school_image_url",
            "school_logo_url",
            "school_country_slug",
            "school_state_slug",
            "school_city_slug",
            "school_location_slug",
            "school_city_name",
            "school_state_name",
            "school_type_name",
            "school_type_names",
            "user",
            "author_name",
            "reviewer_role",
            "rating",
            "academics_rating",
            "facilities_rating",
            "safety_rating",
            "communication_rating",
            "title",
            "body",
            "status",
            "is_verified",
            "moderated_by",
            "moderated_at",
            "school_response",
            "school_response_at",
            "created_at",
        ]
        read_only_fields = [
            "review_id",
            "user",
            "status",
            "is_verified",
            "moderated_by",
            "moderated_at",
            "school_response",
            "school_response_at",
            "created_at",
        ]


class ReviewDetailSerializer(ReviewListSerializer):
    class Meta(ReviewListSerializer.Meta):
        fields = ReviewListSerializer.Meta.fields + ["updated_at"]
        read_only_fields = ReviewListSerializer.Meta.read_only_fields + ["updated_at"]


class ReviewCreateSerializer(serializers.ModelSerializer):
    """Write serializer — the reviewer identity is injected from the request."""

    class Meta:
        model = Review
        fields = [
            "review_id",
            "school",
            "college",
            "author_name",
            "reviewer_role",
            "rating",
            "academics_rating",
            "facilities_rating",
            "safety_rating",
            "communication_rating",
            "title",
            "body",
        ]
        read_only_fields = ["review_id"]

    def create(self, validated_data):
        validated_data["status"] = Review.STATUS_PENDING
        validated_data["is_verified"] = False
        validated_data["moderated_by"] = None
        validated_data["moderated_at"] = None
        return super().create(validated_data)

    def validate(self, attrs):
        request = self.context.get("request")
        if request is not None:
            verify_turnstile(request)
        user = getattr(request, "user", None)
        school = attrs.get("school")
        college = attrs.get("college")
        if bool(school) == bool(college):
            raise serializers.ValidationError(
                {"non_field_errors": ["Choose exactly one school or college to review."]}
            )
        if user and user.is_authenticated and school:
            if Review.objects.filter(school=school, user=user).exists():
                raise serializers.ValidationError(
                    {"school": "You have already reviewed this school."}
                )
        if user and user.is_authenticated and college:
            if Review.objects.filter(college=college, user=user).exists():
                raise serializers.ValidationError(
                    {"college": "You have already reviewed this college."}
                )
        return attrs


class SchoolRatingSummarySerializer(serializers.Serializer):
    """Read-only aggregate rating for a school or college."""

    school_id = serializers.UUIDField(required=False)
    school_name = serializers.CharField(required=False)
    college_id = serializers.UUIDField(required=False)
    college_name = serializers.CharField(required=False)
    average_rating = serializers.FloatField(allow_null=True)
    review_count = serializers.IntegerField()
    distribution = serializers.DictField(
        child=serializers.IntegerField(),
        help_text="Mapping of star value (1-5) to review count.",
    )
    category_ratings = serializers.DictField(
        child=serializers.DictField(),
        help_text="Average and response count for each parent rating category.",
    )


class PublicRatingSummarySerializer(serializers.Serializer):
    """Read-only aggregate rating across all approved school reviews."""

    average_rating = serializers.FloatField(allow_null=True)
    review_count = serializers.IntegerField()
    distribution = serializers.DictField(
        child=serializers.IntegerField(),
        help_text="Mapping of star value (1-5) to review count.",
    )
