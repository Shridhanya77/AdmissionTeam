import logging
import uuid
from rest_framework import viewsets, filters
from rest_framework.decorators import action
from rest_framework.permissions import AllowAny, IsAuthenticated, SAFE_METHODS
from rest_framework.response import Response
from django.http import Http404
from django.shortcuts import get_object_or_404
from django.db.models import (
    Avg, Case, Count, F, FloatField, IntegerField, OuterRef, Prefetch,
    Q, Subquery, Sum, Value,
    When,
)
from django.db.models.functions import Coalesce
from django_filters.rest_framework import DjangoFilterBackend
from django_filters import rest_framework as django_filters
from apps.geography.models import City, Country, Location, State
from apps.reviews.models import Review
from apps.fees.models import AcademicYear
from config.pagination import SchoolDirectoryPagination
from apps.users.permissions import IsPlatformAdmin, IsStaffAdmin, IsVerifiedSchoolAdmin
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
    SchoolPopularity,
)
from .slug_utils import seo_slug
from .services import SchoolVerificationError, set_school_verification_status
from .profile_changes import submit_school_profile_changes
from .querysets import (
    annual_fee_subquery as _shared_annual_fee_subquery,
    public_school_queryset,
    school_verification_review_queryset,
    school_type_ids_for_home_category,
)
from .serializers import (
    BoardDetailSerializer, BoardListSerializer,
    SchoolTypeDetailSerializer, SchoolTypeListSerializer,
    GradeDetailSerializer, GradeListSerializer,
    FacilityDetailSerializer, FacilityListSerializer,
    SchoolDetailSerializer, SchoolListSerializer,
    SchoolFacilityDetailSerializer, SchoolFacilityListSerializer,
    SchoolGradeDetailSerializer, SchoolGradeListSerializer,
    SchoolFAQSerializer,
    SchoolRegistrationSerializer,
    SchoolPortalSerializer,
)

logger = logging.getLogger(__name__)


class SchoolFAQViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = SchoolFAQSerializer
    pagination_class = None

    def get_queryset(self):
        queryset = SchoolFAQ.objects.filter(status=True)
        category = self.request.query_params.get("category")
        if category:
            queryset = queryset.filter(category=category.upper())
        page_scope = self.request.query_params.get("page_scope")
        if page_scope:
            page_scope = page_scope.upper()
            queryset = queryset.filter(Q(page_scope=page_scope) | Q(page_scope="ALL"))
        institution_type = self.request.query_params.get("institution_type")
        if institution_type:
            institution_type = institution_type.upper()
            queryset = queryset.filter(
                Q(institution_type=institution_type) | Q(institution_type="ALL")
            )
        college_category = self.request.query_params.get("college_category")
        if college_category:
            queryset = queryset.filter(
                Q(college_category="") | Q(college_category=college_category.upper())
            )
        for field in ("country", "state", "city", "location", "board", "school_type"):
            value = self.request.query_params.get(field)
            if value:
                queryset = queryset.filter(Q(**{f"{field}__isnull": True}) | Q(**{field: value}))
            else:
                queryset = queryset.filter(**{f"{field}__isnull": True})
        return queryset


class ReadWriteModelViewSet(viewsets.ModelViewSet):
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]

    def get_permissions(self):
        if self.request.method in SAFE_METHODS:
            return [AllowAny()]
        return [IsPlatformAdmin()]

    def get_serializer_class(self):
        if self.action in ('list',) and hasattr(self, 'list_serializer_class'):
            return self.list_serializer_class
        return self.serializer_class


class NullsLastOrderingFilter(filters.OrderingFilter):
    """Keeps schools with missing values at the bottom of the list.

    PostgreSQL sorts NULLs first on a descending order, which would put
    unrated or fee-less schools above the ones the parent is looking for.
    """

    NULLABLE_FIELDS = {'average_rating', 'review_count', 'annual_fee', 'established_year'}

    def get_ordering(self, request, queryset, view):
        ordering = list(super().get_ordering(request, queryset, view) or [])
        if not ordering:
            return ordering
        resolved = []
        for field in ordering:
            bare = field.lstrip('-')
            if bare in self.NULLABLE_FIELDS:
                expression = F(bare)
                resolved.append(
                    expression.desc(nulls_last=True)
                    if field.startswith('-')
                    else expression.asc(nulls_last=True)
                )
            else:
                resolved.append(field)
        # Offset pagination needs a deterministic, unique ordering, otherwise
        # rows can repeat or disappear between pages when the sort key ties.
        requested = {str(item).lstrip('-') for item in ordering}
        if 'school_name' not in requested:
            resolved.append('school_name')
        if 'school_id' not in requested:
            resolved.append('school_id')
        return resolved


class SchoolFilter(django_filters.FilterSet):
    institution_category = django_filters.CharFilter(method='filter_institution_category')
    location_group = django_filters.CharFilter(method='filter_location_group')
    home_category = django_filters.CharFilter(method='filter_home_category')
    country = django_filters.ModelChoiceFilter(queryset=Country.objects.all(), method='filter_country')
    state = django_filters.ModelChoiceFilter(queryset=State.objects.all(), method='filter_state')
    city = django_filters.ModelChoiceFilter(queryset=City.objects.all(), method='filter_city')
    location = django_filters.ModelChoiceFilter(queryset=Location.objects.all(), method='filter_location')
    board = django_filters.ModelMultipleChoiceFilter(
        field_name='boards',
        queryset=Board.objects.all(),
    )
    grade = django_filters.ModelMultipleChoiceFilter(
        method='filter_grades',
        queryset=Grade.objects.filter(status=True),
    )
    school_type = django_filters.ModelMultipleChoiceFilter(
        field_name='school_types',
        queryset=SchoolType.objects.all(),
    )
    is_featured = django_filters.BooleanFilter(method='filter_is_featured')
    min_fee = django_filters.NumberFilter(method='filter_min_fee')
    max_fee = django_filters.NumberFilter(method='filter_max_fee')
    academic_year = django_filters.CharFilter(method='filter_academic_year')

    class Meta:
        model = School
        fields = [
            'institution_category', 'country', 'state', 'city', 'location',
            'gender', 'status', 'verification_status', 'boarding_required', 'is_featured',
        ]

    def filter_institution_category(self, queryset, name, value):
        if not value:
            return queryset
        return queryset.filter(
            Q(institution_category=value) | Q(category_links__category=value)
        ).distinct()

    def filter_home_category(self, queryset, name, value):
        matching_type_ids = school_type_ids_for_home_category(value)
        if not matching_type_ids:
            return queryset.none()
        return queryset.filter(school_types__in=matching_type_ids).distinct()

    def filter_is_featured(self, queryset, name, value):
        from .querysets import featured_visibility_q

        featured = featured_visibility_q()
        queryset = queryset.filter(featured) if value else queryset.exclude(featured)
        if value:
            queryset = queryset.annotate(
                featured_priority=Coalesce(
                    "featured_promotion__priority",
                    Value(0),
                    output_field=IntegerField(),
                )
            ).order_by("-featured_priority", "school_name", "school_id")
        return queryset

    def filter_country(self, queryset, name, country):
        # Keep the denormalized school geography FKs consistent with the hierarchy.
        return queryset.filter(
            country=country,
            state__country=country,
            city__state__country=country,
        ).filter(state_id=F('city__state_id'))

    def filter_state(self, queryset, name, state):
        country = self.form.cleaned_data.get('country')
        if country and state.country_id != country.pk:
            return queryset.none()
        return queryset.filter(
            state=state,
            country=state.country,
            city__state=state,
        )

    def filter_city(self, queryset, name, city):
        state = self.form.cleaned_data.get('state')
        country = self.form.cleaned_data.get('country')
        if (state and city.state_id != state.pk) or (country and city.state.country_id != country.pk):
            return queryset.none()
        return queryset.filter(
            city=city,
            state=city.state,
            country=city.state.country,
        )

    def filter_location(self, queryset, name, location):
        city = self.form.cleaned_data.get('city')
        state = self.form.cleaned_data.get('state')
        country = self.form.cleaned_data.get('country')
        if (city and location.city_id != city.pk) or (state and location.city.state_id != state.pk) or (country and location.city.state.country_id != country.pk):
            return queryset.none()
        return queryset.filter(
            location=location,
            city=location.city,
            state=location.city.state,
            country=location.city.state.country,
        )

    def filter_location_group(self, queryset, name, value):
        raw_groups = self.data.getlist(name) if hasattr(self.data, 'getlist') else [value]
        location_query = Q(pk__in=[])
        for raw_group in raw_groups:
            country_value, separator, raw_states = raw_group.partition('|')
            try:
                country_id = uuid.UUID(country_value)
            except (ValueError, AttributeError):
                return queryset.none()

            if not separator:
                location_query |= Q(country_id=country_id)
                continue

            try:
                state_ids = [uuid.UUID(state_id) for state_id in raw_states.split(',')]
            except (ValueError, AttributeError):
                return queryset.none()
            if not state_ids or State.objects.filter(
                state_id__in=state_ids,
                country_id=country_id,
            ).count() != len(set(state_ids)):
                return queryset.none()
            location_query |= Q(country_id=country_id, state_id__in=state_ids)

        return queryset.filter(location_query)

    def filter_grades(self, queryset, name, grades):
        if not grades:
            return queryset
        return queryset.filter(
            school_grades__grade__in=grades,
            school_grades__is_active=True,
        ).distinct()

    def filter_academic_year(self, queryset, name, value):
        if not AcademicYear.objects.filter(year_code=value, status=True).exists():
            return queryset.none()
        return queryset.filter(
            fee_structures__academic_year__year_code=value,
            fee_structures__academic_year__status=True,
            fee_structures__status=True,
            fee_structures__published=True,
        ).distinct()

    @staticmethod
    def annual_fee_subquery(academic_year_code=None):
        """Starting yearly tuition. Delegates to the shared queryset helper so
        the directory filters and saved-search matching agree on fees."""
        return _shared_annual_fee_subquery(academic_year_code)

    def _filter_fee(self, queryset, lookup, value):
        if value is None:
            return queryset
        if 'annual_fee' not in queryset.query.annotations:
            academic_year_code = self.data.get('academic_year')
            queryset = queryset.annotate(
                annual_fee=self.annual_fee_subquery(academic_year_code),
            )
        return queryset.filter(**{f'annual_fee__{lookup}': value})

    def filter_min_fee(self, queryset, name, value):
        return self._filter_fee(queryset, 'gte', value)

    def filter_max_fee(self, queryset, name, value):
        return self._filter_fee(queryset, 'lte', value)


# ---------- Board ----------
class BoardViewSet(ReadWriteModelViewSet):
    queryset = Board.objects.all()
    serializer_class = BoardDetailSerializer
    list_serializer_class = BoardListSerializer
    search_fields = ['board_code', 'board_name', 'slug']
    filterset_fields = ['status']
    ordering_fields = ['board_name', 'board_code', 'created_at']
    ordering = ['board_name']


# ---------- SchoolType ----------
class SchoolTypeViewSet(ReadWriteModelViewSet):
    http_method_names = ['get', 'head', 'options']
    queryset = SchoolType.objects.all()
    serializer_class = SchoolTypeDetailSerializer
    list_serializer_class = SchoolTypeListSerializer
    search_fields = ['type_code', 'type_name', 'slug']
    filterset_fields = ['status']
    ordering_fields = ['type_name', 'type_code', 'created_at']
    ordering = ['type_name']


# ---------- Grade ----------
class GradeViewSet(ReadWriteModelViewSet):
    queryset = Grade.objects.all()
    serializer_class = GradeDetailSerializer
    list_serializer_class = GradeListSerializer
    search_fields = ['grade_code', 'grade_name']
    filterset_fields = ['status']
    ordering_fields = ['sort_order', 'grade_name', 'grade_code', 'created_at']
    ordering = ['sort_order']


# ---------- Facility ----------
class FacilityViewSet(ReadWriteModelViewSet):
    queryset = Facility.objects.all()
    serializer_class = FacilityDetailSerializer
    list_serializer_class = FacilityListSerializer
    search_fields = ['facility_code', 'facility_name', 'category', 'slug']
    filterset_fields = ['status', 'category']
    ordering_fields = ['category', 'facility_name', 'facility_code', 'created_at']
    ordering = ['category', 'facility_name']


# ---------- School ----------
class SchoolViewSet(ReadWriteModelViewSet):
    queryset = (
        School.objects.select_related(
            'country', 'state', 'city', 'location', 'featured_promotion'
        )
        .prefetch_related(
            'boards',
            'school_types',
            'school_grades__grade',
            'school_facilities__facility',
            Prefetch(
                'photos',
                queryset=SchoolPhoto.objects.filter(status=True).order_by(
                    'sort_order',
                    'created_at',
                ),
                to_attr='active_photos',
            ),
            Prefetch(
                'videos',
                queryset=SchoolVideo.objects.filter(status=True).order_by(
                    'sort_order',
                    'created_at',
                ),
                to_attr='active_videos',
            ),
        )
        .annotate(
            annual_fee=SchoolFilter.annual_fee_subquery(),
            average_rating=Subquery(
                Review.objects.filter(
                    school=OuterRef('pk'),
                    status=Review.STATUS_PUBLISHED,
                )
                .order_by()
                .values('school')
                .annotate(rating_avg=Avg('rating'))
                .values('rating_avg')[:1],
                output_field=FloatField(),
            ),
            academics_rating=Subquery(
                Review.objects.filter(
                    school=OuterRef("pk"),
                    status=Review.STATUS_PUBLISHED,
                    academics_rating__isnull=False,
                )
                .order_by()
                .values("school")
                .annotate(rating_avg=Avg("academics_rating"))
                .values("rating_avg")[:1],
                output_field=FloatField(),
            ),
            facilities_rating=Subquery(
                Review.objects.filter(
                    school=OuterRef("pk"),
                    status=Review.STATUS_PUBLISHED,
                    facilities_rating__isnull=False,
                )
                .order_by()
                .values("school")
                .annotate(rating_avg=Avg("facilities_rating"))
                .values("rating_avg")[:1],
                output_field=FloatField(),
            ),
            safety_rating=Subquery(
                Review.objects.filter(
                    school=OuterRef("pk"),
                    status=Review.STATUS_PUBLISHED,
                    safety_rating__isnull=False,
                )
                .order_by()
                .values("school")
                .annotate(rating_avg=Avg("safety_rating"))
                .values("rating_avg")[:1],
                output_field=FloatField(),
            ),
            communication_rating=Subquery(
                Review.objects.filter(
                    school=OuterRef("pk"),
                    status=Review.STATUS_PUBLISHED,
                    communication_rating__isnull=False,
                )
                .order_by()
                .values("school")
                .annotate(rating_avg=Avg("communication_rating"))
                .values("rating_avg")[:1],
                output_field=FloatField(),
            ),
            review_count=Coalesce(
                Subquery(
                    Review.objects.filter(
                        school=OuterRef('pk'),
                        status=Review.STATUS_PUBLISHED,
                    )
                    .order_by()
                    .values('school')
                    .annotate(total=Count('review_id'))
                    .values('total')[:1],
                    output_field=IntegerField(),
                ),
                0,
            ),
        )
        .all()
    )
    serializer_class = SchoolDetailSerializer
    list_serializer_class = SchoolListSerializer
    pagination_class = SchoolDirectoryPagination
    filter_backends = [
        DjangoFilterBackend,
        filters.SearchFilter,
        NullsLastOrderingFilter,
    ]
    filterset_class = SchoolFilter
    filterset_fields = [
        'country', 'state', 'city', 'location',
        'gender', 'status', 'verification_status', 'boarding_required', 'is_featured',
    ]
    search_fields = [
        'school_code', 'school_name', 'short_name', 'slug',
        'address', 'pincode', 'phone', 'email',
        'city__city_name', 'boards__board_name',
    ]
    ordering_fields = [
        'school_name', 'school_code', 'established_year',
        'created_at', 'published_at', 'annual_fee',
        'average_rating', 'review_count', 'shortlist_count', 'is_featured',
    ]
    ordering = ['school_name']

    def get_queryset(self):
        queryset = super().get_queryset()
        academic_year_code = getattr(
            getattr(self, "request", None),
            "query_params",
            {},
        ).get("academic_year")
        if academic_year_code:
            queryset = queryset.annotate(
                annual_fee=SchoolFilter.annual_fee_subquery(academic_year_code),
            )
        user = getattr(getattr(self, "request", None), "user", None)
        is_platform_admin = bool(
            user is not None
            and user.is_authenticated
            and (
                user.is_superuser
                or getattr(user, "role", None) in {"STAFF_ADMIN", "SUPER_ADMIN"}
            )
        )
        action = getattr(self, "action", None)
        if action in {"list", "retrieve", "by_slug", "popular"} and not is_platform_admin:
            queryset = public_school_queryset(queryset)
        if action not in {"list", "popular"}:
            return queryset

        return (
            queryset.prefetch_related(None)
            .prefetch_related(
                'boards',
                'school_types',
                'category_links',
                Prefetch(
                    'school_facilities',
                    queryset=SchoolFacility.objects.filter(available=True)
                    .select_related('facility')
                    .order_by('facility__category', 'facility__facility_name'),
                    to_attr='_prefetched_school_facilities',
                ),
                Prefetch(
                    'school_grades',
                    queryset=SchoolGrade.objects.filter(is_active=True).select_related('grade'),
                ),
                Prefetch(
                    'photos',
                    queryset=SchoolPhoto.objects.filter(status=True)
                    .order_by('sort_order', 'created_at')[:3],
                    to_attr='active_photos',
                ),
            )
            .annotate(
                shortlist_count=Count('parent_shortlists', distinct=True),
                videos_count=Coalesce(
                    Subquery(
                        SchoolVideo.objects.filter(
                            school=OuterRef('pk'),
                            status=True,
                        )
                        .order_by()
                        .values('school')
                        .annotate(total=Count('video_id'))
                        .values('total')[:1],
                        output_field=IntegerField(),
                    ),
                    Value(0, output_field=IntegerField()),
                    output_field=IntegerField(),
                )
            )
        )

    def filter_queryset(self, queryset):
        queryset = super().filter_queryset(queryset)
        if self.request.query_params.get('is_featured', '').lower() == 'true':
            ordering = queryset.query.order_by or ('school_name', 'school_id')
            queryset = queryset.order_by('-featured_priority', *ordering)
        return queryset

    def get_permissions(self):
        if self.action == 'register':
            return [AllowAny()]
        if self.action == 'mine':
            return [IsAuthenticated()]
        if self.action in {
            'verification_queue',
            'verification_history',
            'set_verification_status',
        }:
            return [IsStaffAdmin()]
        return super().get_permissions()

    def get_throttles(self):
        if self.action == "register":
            from apps.notifications.throttles import RegistrationEmailThrottle

            return [RegistrationEmailThrottle()]
        return super().get_throttles()

    @action(detail=False, methods=['get', 'patch'], url_path='mine')
    def mine(self, request):
        """School admins read and update only the school assigned to them."""
        from django.core.exceptions import ObjectDoesNotExist

        if getattr(request.user, "role", None) != "SCHOOL_ADMIN":
            return Response(
                {"detail": "This action is for school administrators."},
                status=403,
            )
        try:
            school = request.user.school_admin_profile.school
        except ObjectDoesNotExist:
            return Response(
                {"detail": "This account is not assigned to a school."},
                status=403,
            )
        if request.method.lower() == 'patch':
            serializer = SchoolPortalSerializer(
                school,
                data=request.data,
                partial=True,
            )
            serializer.is_valid(raise_exception=True)
            pending = submit_school_profile_changes(
                school,
                request.user,
                serializer.validated_data,
            )
            response_status = 202 if pending else 200
            return Response(SchoolPortalSerializer(school).data, status=response_status)
        return Response(SchoolPortalSerializer(school).data)

    @action(detail=False, methods=['post'], url_path='register')
    def register(self, request):
        """
        Public school self-registration.
        Creates a PENDING school plus its SCHOOL_ADMIN login; an admin must
        verify the school before that login can obtain a token.
        """
        serializer = SchoolRegistrationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        from django.db import transaction

        from apps.notifications.otp import OtpError, issue_otp
        from apps.users.models import User

        try:
            with transaction.atomic():
                serializer.save()
                user = User.objects.filter(email__iexact=serializer.validated_data["email"]).first()
                if user is None:
                    raise OtpError("email_missing")
                issue_otp(user, "register", client_ip=request.META.get("REMOTE_ADDR", ""))
        except OtpError:
            return Response(
                {"detail": "The verification email could not be sent, so the school was not registered. Try again in a moment."},
                status=503,
            )
        return Response(
            {"detail": "Check your email for a verification code.", "otp_required": True, "purpose": "register"},
            status=201,
        )

    @action(detail=False, methods=['get'], url_path='verification-queue')
    def verification_queue(self, request):
        schools = school_verification_review_queryset().select_related(
            'city', 'state'
        ).order_by('-updated_at', 'school_name')
        page = self.paginate_queryset(schools)
        if page is not None:
            return self.get_paginated_response(
                SchoolListSerializer(page, many=True).data
            )
        serializer = SchoolListSerializer(schools, many=True)
        return Response(serializer.data)

    @action(detail=True, methods=['get'], url_path='verification-history')
    def verification_history(self, request, pk=None):
        school = self.get_object()
        events = school.verification_events.select_related('actor')
        return Response([
            {
                'event_id': str(event.event_id),
                'previous_status': event.previous_status,
                'new_status': event.new_status,
                'note': event.note,
                'actor': event.actor.get_username(),
                'created_at': event.created_at,
            }
            for event in events
        ])

    @action(detail=True, methods=['post'], url_path='verification')
    def set_verification_status(self, request, pk=None):
        try:
            school, event = set_school_verification_status(
                school_id=pk,
                actor=request.user,
                new_status=request.data.get('status'),
                note=request.data.get('note'),
            )
        except School.DoesNotExist:
            return Response({'detail': 'Not found.'}, status=404)
        except SchoolVerificationError as error:
            return Response({error.field: str(error)}, status=400)

        if event.previous_status != event.new_status:
            from apps.notifications.services import send_school_admin_notification

            subject = (
                "Your school profile is approved"
                if event.new_status == School.VERIFICATION_CHOICES[2][0]
                else "Your school profile status was updated"
            )
            body = (
                f"The verification status for {school.school_name} is now "
                f"{event.new_status.lower()}."
            )
            for profile in school.school_admin_profiles.select_related("user").all():
                if profile.user.email:
                    send_school_admin_notification(profile.user.email, subject, body)

        return Response(
            {
                'school_id': str(school.school_id),
                'verification_status': school.verification_status,
                'event_id': str(event.event_id),
            },
            status=200,
        )

    @action(
        detail=False,
        methods=['get'],
        url_path=r'by-slug/(?P<slug>[^/.]+)',
        name='School by slug',
    )
    def by_slug(self, request, slug=None):
        """
        Direct slug lookup — exactly one DB hit.
        Frontend previously called list({search: slug}) -> loop -> retrieve(uuid).
        Usage: GET /api/schools/schools/by-slug/doon-public-school/
        """
        queryset = self.filter_queryset(self.get_queryset()).filter(status=True)
        school = queryset.filter(slug=slug).first()
        if school is None and slug:
            school = queryset.filter(slug__iexact=slug).first()
        if school is None:
            raise Http404
        serializer = self.get_serializer(school)
        return Response(serializer.data)

    @action(
        detail=False,
        methods=["get"],
        url_path="popular",
        permission_classes=[AllowAny],
    )
    def popular(self, request):
        try:
            limit = int(request.query_params.get("page_size", 20))
        except (TypeError, ValueError):
            return Response({"detail": "page_size must be an integer."}, status=400)
        if not 1 <= limit <= 50:
            return Response({"detail": "page_size must be between 1 and 50."}, status=400)

        queryset = self.filter_queryset(self.get_queryset()).filter(status=True)
        eligible_school_ids = queryset.values("school_id")
        popularity = SchoolPopularity.objects.filter(
            school_id__in=eligible_school_ids,
        )
        has_engagement = popularity.filter(engagement_score__gt=0).exists()

        if not has_engagement:
            verified_average = Subquery(
                Review.objects.filter(
                    school=OuterRef("pk"),
                    status=Review.STATUS_PUBLISHED,
                    is_verified=True,
                )
                .order_by()
                .values("school")
                .annotate(rating_avg=Avg("rating"))
                .values("rating_avg")[:1],
                output_field=FloatField(),
            )
            schools = queryset.annotate(
                verified_average_rating=verified_average,
            ).order_by(
                F("verified_average_rating").desc(nulls_last=True),
                "school_name",
                "school_id",
            )[:limit]
            return Response(self.get_serializer(schools, many=True).data)

        school_ids = list(
            popularity.order_by(
                "-popularity_score",
                "school__school_name",
                "school_id",
            ).values_list("school_id", flat=True)[:limit]
        )
        ordering = Case(
            *[
                When(school_id=school_id, then=Value(position))
                for position, school_id in enumerate(school_ids)
            ],
            output_field=IntegerField(),
        )
        schools = queryset.filter(school_id__in=school_ids).order_by(ordering)
        return Response(self.get_serializer(schools, many=True).data)

    def get_serializer_class(self):
        # Use detail serializer for by-slug action (returns full nested profile)
        if self.action == 'by_slug':
            return self.serializer_class
        if self.action == "popular":
            return self.list_serializer_class
        return super().get_serializer_class()




# ---------- SchoolFacility ----------
class SchoolFacilityViewSet(ReadWriteModelViewSet):
    queryset = SchoolFacility.objects.select_related(
        'school', 'facility'
    ).all()
    serializer_class = SchoolFacilityDetailSerializer
    list_serializer_class = SchoolFacilityListSerializer
    search_fields = [
        'school__school_code', 'school__school_name',
        'facility__facility_name', 'facility__category',
    ]
    filterset_fields = ['school', 'facility', 'available', 'facility__category']
    ordering_fields = ['school__school_name', 'facility__category', 'facility__facility_name', 'created_at']
    ordering = ['school__school_name', 'facility__category', 'facility__facility_name']



# ---------- SchoolGrade (Grades Offered) ----------
class SchoolGradeViewSet(ReadWriteModelViewSet):
    queryset = SchoolGrade.objects.select_related(
        'school', 'grade'
    ).all()
    serializer_class = SchoolGradeDetailSerializer
    list_serializer_class = SchoolGradeListSerializer
    search_fields = [
        'school__school_code', 'school__school_name',
        'grade__grade_code', 'grade__grade_name',
    ]
    filterset_fields = ['school', 'grade', 'is_active']
    ordering_fields = [
        'school__school_name', 'grade__sort_order', 'created_at',
    ]
    ordering = ['school__school_name', 'grade__sort_order']
