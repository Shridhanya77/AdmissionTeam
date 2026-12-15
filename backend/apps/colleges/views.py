from datetime import timedelta
from django.db.models import Avg, Count, ExpressionWrapper, F, FloatField, Prefetch, Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
import django_filters
from rest_framework import status, viewsets, permissions, filters
from rest_framework.decorators import action
from rest_framework.response import Response
from django_filters.rest_framework import DjangoFilterBackend
from config.pagination import CollegeProgramPagination, SchoolDirectoryPagination

from .querysets import public_college_queryset
from .models import (
    College,
    CollegeProgram,
    CollegePlacement,
    CollegeCutoff,
    CollegeSourceRecord,
    CollegeEngagement,
)
from .serializers import (
    CollegeListSerializer,
    CollegeDetailViewSerializer,
    CollegeProgramSerializer,
    CollegePlacementSerializer,
    CollegeCutoffSerializer,
)


class CollegeDirectoryFilter(django_filters.FilterSet):
    location = django_filters.CharFilter(field_name="locality", lookup_expr="icontains")
    course = django_filters.CharFilter(method="filter_course")
    specialization = django_filters.CharFilter(method="filter_specialization")
    academic_year = django_filters.CharFilter(method="filter_academic_year")
    entrance_exam = django_filters.CharFilter(method="filter_entrance_exam")
    ownership = django_filters.CharFilter(method="filter_ownership")
    affiliation = django_filters.CharFilter(method="filter_affiliation")
    accreditation = django_filters.CharFilter(method="filter_accreditation")
    min_fee = django_filters.NumberFilter(method="filter_fees")
    max_fee = django_filters.NumberFilter(method="filter_fees")

    class Meta:
        model = College
        fields = [
            "category_assignments__category__category",
            "country",
            "state",
            "city",
            "gender",
            "is_featured",
        ]

    def filter_academic_year(self, queryset, name, value):
        if not value:
            return queryset
        return queryset.filter(
            college_placements__academic_year__year_code=value,
        ).distinct()

    def filter_course(self, queryset, name, value):
        if not value:
            return queryset
        return queryset.filter(
            college_programs__is_active=True,
        ).filter(
            Q(college_programs__degree_type__icontains=value)
            | Q(college_programs__program_name__icontains=value)
        ).distinct()

    def filter_specialization(self, queryset, name, value):
        if not value:
            return queryset
        return queryset.filter(
            Q(college_programs__specialization__icontains=value)
            | Q(college_programs__specializations__name__icontains=value),
            college_programs__is_active=True,
        ).distinct()

    def filter_entrance_exam(self, queryset, name, value):
        if not value:
            return queryset
        return queryset.filter(
            Q(college_programs__accepted_exams__icontains=value)
            | Q(college_programs__entrance_exams__exam_name__icontains=value),
            college_programs__is_active=True,
        ).distinct()

    def filter_ownership(self, queryset, name, value):
        if not value:
            return queryset
        return queryset.filter(
            Q(ownership__icontains=value) | Q(institution_type__icontains=value)
        ).distinct()

    def filter_affiliation(self, queryset, name, value):
        if not value:
            return queryset
        return queryset.filter(
            Q(detail__university_affiliation__icontains=value)
            | Q(accreditations__kind="AFFILIATION", accreditations__grade_or_status__icontains=value)
            | Q(accreditations__kind="AFFILIATION", accreditations__scope_label__icontains=value)
        ).distinct()

    def filter_accreditation(self, queryset, name, value):
        if not value:
            return queryset
        return queryset.filter(
            Q(accreditations__body__icontains=value)
            | Q(detail__approval_bodies__icontains=value)
            | Q(detail__naac_grade__icontains=value)
        ).distinct()

    def filter_fees(self, queryset, name, value):
        if getattr(self, "_fee_filter_applied", False):
            return queryset
        self._fee_filter_applied = True
        cleaned = self.form.cleaned_data
        minimum = cleaned.get("min_fee")
        maximum = cleaned.get("max_fee")
        fee_filter = Q(college_programs__is_active=True)
        if minimum is not None:
            fee_filter &= Q(college_programs__annual_tuition_fee__gte=minimum)
        if maximum is not None:
            fee_filter &= Q(college_programs__annual_tuition_fee__lte=maximum)
        return queryset.filter(fee_filter).distinct()


class NullsLastOrderingFilter(filters.OrderingFilter):
    def get_ordering(self, request, queryset, view):
        ordering = list(super().get_ordering(request, queryset, view) or [])
        return [
            F("average_rating").desc(nulls_last=True)
            if field == "-average_rating"
            else F("average_rating").asc(nulls_last=True)
            if field == "average_rating"
            else field
            for field in ordering
        ]


class CollegeViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = public_college_queryset().annotate(
        average_rating=Avg(
            "reviews__rating",
            filter=Q(reviews__status="APPROVED"),
        ),
        review_count=Count(
            "reviews",
            filter=Q(reviews__status="APPROVED"),
            distinct=True,
        ),
        profile_view_count=Count(
            "engagement_events",
            filter=Q(
                engagement_events__event_type=CollegeEngagement.EVENT_PROFILE_VIEW,
                engagement_events__occurred_at__gte=timezone.now() - timedelta(days=30),
            ),
            distinct=True,
        ),
        listing_click_count=Count(
            "engagement_events",
            filter=Q(
                engagement_events__event_type=CollegeEngagement.EVENT_LISTING_CLICK,
                engagement_events__occurred_at__gte=timezone.now() - timedelta(days=30),
            ),
            distinct=True,
        ),
        search_result_click_count=Count(
            "engagement_events",
            filter=Q(
                engagement_events__event_type=CollegeEngagement.EVENT_SEARCH_RESULT_CLICK,
                engagement_events__occurred_at__gte=timezone.now() - timedelta(days=30),
            ),
            distinct=True,
        ),
        shortlist_add_count=Count(
            "engagement_events",
            filter=Q(
                engagement_events__event_type=CollegeEngagement.EVENT_SHORTLIST_ADD,
                engagement_events__occurred_at__gte=timezone.now() - timedelta(days=30),
            ),
            distinct=True,
        ),
        enquiry_count=Count(
            "engagement_events",
            filter=Q(
                engagement_events__event_type=CollegeEngagement.EVENT_ENQUIRY_SUBMIT,
                engagement_events__occurred_at__gte=timezone.now() - timedelta(days=30),
            ),
            distinct=True,
        ),
        shortlist_count=Count("parent_shortlists", distinct=True),
        popular_score=ExpressionWrapper(
            F("profile_view_count")
            + (2 * F("listing_click_count"))
            + (2 * F("search_result_click_count"))
            + (4 * F("shortlist_add_count"))
            + (5 * F("enquiry_count")),
            output_field=FloatField(),
        ),
    ).select_related("country", "state", "city", "detail").prefetch_related(
        "category_assignments__category",
        "college_programs",
    )
    serializer_class = CollegeListSerializer
    permission_classes = [permissions.AllowAny]
    pagination_class = SchoolDirectoryPagination
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, NullsLastOrderingFilter]
    filterset_class = CollegeDirectoryFilter
    search_fields = ["college_name", "about", "city__city_name", "state__state_name"]
    ordering_fields = [
        "college_name",
        "established_year",
        "created_at",
        "average_rating",
        "review_count",
        "shortlist_count",
        "popular_score",
        "is_featured",
    ]
    ordering = ["college_name", "college_id"]

    def get_serializer_class(self):
        if self.action == "retrieve":
            return CollegeDetailViewSerializer
        return super().get_serializer_class()

    def get_queryset(self):
        queryset = super().get_queryset()
        if self.action in {"retrieve", "by_slug"}:
            queryset = queryset.prefetch_related(
                "college_facilities__facility",
                "college_placements__academic_year",
                "accreditations__fact_source",
                Prefetch(
                    "source_records",
                    queryset=CollegeSourceRecord.objects.filter(
                        dataset__in=(
                            "facilities",
                            "affiliations",
                            "placements",
                            "cutoffs",
                            "scholarships",
                            "faculty",
                        )
                    ).order_by("dataset", "section_name", "created_at"),
                    to_attr="public_detail_sources",
                ),
            )
        return queryset

    @action(detail=False, methods=["get"], url_path="directory-facets")
    def directory_facets(self, request):
        category = request.query_params.get("category", "").upper()
        if category not in {"ENGINEERING", "MANAGEMENT"}:
            return Response(
                {"detail": "category must be ENGINEERING or MANAGEMENT."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        programs = CollegeProgram.objects.filter(
            is_active=True,
            institution__status=True,
            institution__verification_status="VERIFIED",
            institution__categories__category=category,
        ).distinct()
        specialization_rows = programs.exclude(
            specialization__isnull=True,
        ).exclude(
            specialization__exact="",
        ).values_list("specialization", "institution_id").distinct()
        related_rows = programs.filter(
            specializations__name__isnull=False,
        ).exclude(
            specializations__name__exact="",
        ).values_list("specializations__name", "institution_id").distinct()
        institutions_by_name = {}
        course_institutions = {}
        course_specializations = {}

        for degree_type, institution_id in programs.values_list(
            "degree_type", "institution_id"
        ).distinct():
            course_institutions.setdefault(degree_type, set()).add(str(institution_id))

        for rows in (specialization_rows, related_rows):
            for name, institution_id in rows:
                label = name.strip()
                if label:
                    key = label.casefold()
                    if key not in institutions_by_name:
                        institutions_by_name[key] = [label, set()]
                    institutions_by_name[key][1].add(str(institution_id))

        for rows in (
            programs.exclude(specialization__isnull=True)
            .exclude(specialization__exact="")
            .values_list("degree_type", "specialization", "institution_id")
            .distinct(),
            programs.filter(specializations__name__isnull=False)
            .exclude(specializations__name__exact="")
            .values_list("degree_type", "specializations__name", "institution_id")
            .distinct(),
        ):
            for degree_type, name, institution_id in rows:
                label = name.strip()
                if not label:
                    continue
                specialization_key = label.casefold()
                course_rows = course_specializations.setdefault(degree_type, {})
                if specialization_key not in course_rows:
                    course_rows[specialization_key] = [label, set()]
                course_rows[specialization_key][1].add(str(institution_id))

        results = [
            {"name": label, "college_count": len(institution_ids)}
            for label, institution_ids in institutions_by_name.values()
        ]
        results.sort(key=lambda item: item["name"].casefold())
        degree_labels = dict(CollegeProgram.DEGREE_CHOICES)
        courses = [
            {
                "degree_type": degree_type,
                "degree_type_display": degree_labels.get(degree_type, degree_type),
                "college_count": len(institution_ids),
                "specializations": [
                    {"name": label, "college_count": len(specialization_institutions)}
                    for label, specialization_institutions in sorted(
                        course_specializations.get(degree_type, {}).values(),
                        key=lambda item: item[0].casefold(),
                    )
                ],
            }
            for degree_type, institution_ids in course_institutions.items()
        ]
        courses.sort(key=lambda course: course["degree_type_display"].casefold())
        return Response({"results": results, "courses": courses})

    def filter_queryset(self, queryset):
        queryset = super().filter_queryset(queryset)
        ordering = tuple(queryset.query.order_by)
        if ordering and not any(str(field).lstrip("-") == "college_id" for field in ordering):
            queryset = queryset.order_by(*ordering, "college_id")
        return queryset

    @action(detail=False, methods=["get"], url_path=r"by-slug/(?P<slug>[-a-zA-Z0-9_]+)")
    def by_slug(self, request, slug=None):
        college = get_object_or_404(self.get_queryset(), slug=slug)
        serializer = CollegeDetailViewSerializer(
            college,
            context=self.get_serializer_context(),
        )
        return Response(serializer.data)


class CollegeProgramOrderingFilter(filters.OrderingFilter):
    def get_ordering(self, request, queryset, view):
        ordering = super().get_ordering(request, queryset, view)
        if not ordering or any(field.lstrip("-") == "program_id" for field in ordering):
            return ordering
        return (*ordering, "program_id")


class CollegeProgramViewSet(viewsets.ReadOnlyModelViewSet):
    """
    Public catalogue of college programs & degrees with filters by institution, degree, and level.
    """
    queryset = CollegeProgram.objects.filter(
        is_active=True,
        institution__in=public_college_queryset(),
    ).select_related("institution")
    serializer_class = CollegeProgramSerializer
    pagination_class = CollegeProgramPagination
    permission_classes = [permissions.AllowAny]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, CollegeProgramOrderingFilter]
    filterset_fields = ["institution", "degree_type", "degree_level", "institution__categories__category"]
    search_fields = ["program_name", "specialization", "accepted_exams", "institution__college_name"]
    ordering_fields = ["sort_order", "annual_tuition_fee", "duration_years"]
    ordering = ["sort_order", "program_name", "program_id"]


class CollegePlacementViewSet(viewsets.ReadOnlyModelViewSet):
    """
    Public placement records by institution and year.
    """
    queryset = CollegePlacement.objects.filter(
        institution__in=public_college_queryset(),
    ).select_related("institution", "academic_year").distinct()
    serializer_class = CollegePlacementSerializer
    permission_classes = [permissions.AllowAny]
    filter_backends = [DjangoFilterBackend, filters.OrderingFilter]
    filterset_fields = ["institution", "academic_year"]
    ordering_fields = ["highest_package_lpa", "average_package_lpa", "placement_percentage"]
    ordering = ["-highest_package_lpa"]


class CollegeCutoffViewSet(viewsets.ReadOnlyModelViewSet):
    """
    Admission cutoff scores and ranks for college programs.
    """
    queryset = CollegeCutoff.objects.filter(
        program__institution__in=public_college_queryset(),
    ).select_related("program", "program__institution", "academic_year").distinct()
    serializer_class = CollegeCutoffSerializer
    permission_classes = [permissions.AllowAny]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter]
    filterset_fields = ["program", "exam_name", "quota", "category", "round_number"]
    search_fields = ["exam_name", "program__program_name"]
