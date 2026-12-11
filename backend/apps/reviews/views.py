from django.db.models import Avg, Count, Q
from django.shortcuts import get_object_or_404

from django.utils import timezone

from rest_framework import filters, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import (
    AllowAny,
    BasePermission,
    IsAuthenticated,
)
from rest_framework.response import Response

from django_filters.rest_framework import DjangoFilterBackend

import django_filters

from apps.colleges.models import College
from apps.colleges.querysets import public_college_queryset
from apps.geography.models import City, Country, Location, State
from apps.schools.models import Board, School, SchoolType
from apps.users.models import User

from .models import Review
from .serializers import (
    ReviewCreateSerializer,
    ReviewDetailSerializer,
    ReviewListSerializer,
    PublicRatingSummarySerializer,
    SchoolRatingSummarySerializer,
)


class ReviewFilter(django_filters.FilterSet):
    college = django_filters.ModelChoiceFilter(
        queryset=College.objects.all(),
    )
    school_type = django_filters.ModelMultipleChoiceFilter(
        field_name="school__school_types",
        queryset=SchoolType.objects.all(),
    )
    country = django_filters.ModelChoiceFilter(
        field_name="school__country",
        queryset=Country.objects.all(),
    )
    state = django_filters.ModelChoiceFilter(
        field_name="school__state",
        queryset=State.objects.all(),
    )
    city = django_filters.ModelChoiceFilter(
        field_name="school__city",
        queryset=City.objects.all(),
    )
    location = django_filters.ModelChoiceFilter(
        field_name="school__location",
        queryset=Location.objects.all(),
    )
    board = django_filters.ModelMultipleChoiceFilter(
        field_name="school__boards",
        queryset=Board.objects.all(),
    )

    class Meta:
        model = Review
        fields = [
            "school",
            "college",
            "rating",
            "status",
            "is_verified",
            "country",
            "state",
            "city",
            "location",
        ]


class IsParentReviewer(BasePermission):
    message = "Sign in with a student / parent account to submit a review."

    def has_permission(self, request, view):
        return bool(
            request.user
            and request.user.is_authenticated
            and request.user.role == User.ROLE_PARENT
        )


class IsSuperAdminReviewer(BasePermission):
    message = "Only a Super Admin can moderate school reviews."

    def has_permission(self, request, view):
        return bool(
            request.user
            and request.user.is_authenticated
            and request.user.role == User.ROLE_SUPER_ADMIN
        )


class ReviewViewSet(viewsets.ModelViewSet):
    """
    School and college reviews & ratings.

    - Public read access to approved reviews.
    - Parents can submit one pending review per school.
    - Super Admins can only change moderation state, never submitted content.
    """

    serializer_class = ReviewDetailSerializer
    list_serializer_class = ReviewListSerializer
    lookup_field = "review_id"
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_class = ReviewFilter
    search_fields = ["title", "body", "author_name", "school__school_name"]
    ordering_fields = ["created_at", "rating"]
    ordering = ["-created_at"]

    def get_queryset(self):
        qs = Review.objects.select_related(
            "school",
            "college",
            "school__country",
            "school__city",
            "school__state",
            "school__location",
            "college__country",
            "college__city",
            "college__state",
            "user",
        ).prefetch_related(
            "school__school_types",
            "college__category_assignments__category",
        )
        user = getattr(self.request, "user", None)

        if user is None or not user.is_authenticated:
            from apps.schools.querysets import public_school_queryset

            return qs.published().filter(
                Q(school__in=public_school_queryset())
                | Q(college__in=public_college_queryset())
            )

        role = getattr(user, "role", None)
        if role in (User.ROLE_SUPER_ADMIN, User.ROLE_STAFF_ADMIN):
            return qs

        if role == User.ROLE_SCHOOL_ADMIN:
            school_id = getattr(
                getattr(user, "school_admin_profile", None),
                "school_id",
                None,
            )
            if school_id is None:
                return qs.none()
            return qs.filter(school_id=school_id)

        if role == User.ROLE_PARENT:
            from apps.schools.querysets import public_school_queryset

            return qs.filter(
                Q(
                    status=Review.STATUS_APPROVED,
                    school__in=public_school_queryset(),
                )
                | Q(
                    status=Review.STATUS_APPROVED,
                    college__in=public_college_queryset(),
                )
                | Q(user_id=user.pk)
            )
        from apps.schools.querysets import public_school_queryset

        return qs.published().filter(
            Q(school__in=public_school_queryset())
            | Q(college__in=public_college_queryset())
        )

    def get_serializer_class(self):
        if self.action == "list":
            return self.list_serializer_class
        if self.action == "create":
            return ReviewCreateSerializer
        return self.serializer_class

    def get_permissions(self):
        if self.action in ("list", "retrieve", "summary", "public_summary"):
            return [AllowAny()]
        if self.action == "create":
            return [IsAuthenticated(), IsParentReviewer()]
        if self.action in ("approve", "reject"):
            return [IsAuthenticated(), IsSuperAdminReviewer()]
        return [IsAuthenticated()]

    def get_throttles(self):
        # ScopedRateThrottle only applies a limit when a scope is set.
        self.throttle_scope = "review" if self.action == "create" else ""
        return super().get_throttles()

    def perform_create(self, serializer):
        user = self.request.user
        author_name = serializer.validated_data.get("author_name") or ""
        if not author_name:
            author_name = user.get_full_name() or user.username
        serializer.save(user=user, author_name=author_name)

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        self.perform_create(serializer)
        output = ReviewDetailSerializer(
            serializer.instance,
            context=self.get_serializer_context(),
        )
        return Response(
            output.data,
            status=status.HTTP_201_CREATED,
            headers=self.get_success_headers(output.data),
        )

    def update(self, request, *args, **kwargs):
        raise PermissionDenied("Submitted review content cannot be edited.")

    def destroy(self, request, *args, **kwargs):
        raise PermissionDenied("Submitted reviews cannot be deleted.")

    def _moderate(self, request, approved):
        review = self.get_object()
        decided_at = timezone.now()
        updated = Review.objects.filter(
            pk=review.pk,
            status=Review.STATUS_PENDING,
        ).update(
            status=(
                Review.STATUS_APPROVED if approved else Review.STATUS_REJECTED
            ),
            moderated_by=request.user,
            moderated_at=decided_at,
            updated_at=decided_at,
        )
        if not updated:
            return Response(
                {"detail": "Only pending reviews can be moderated."},
                status=status.HTTP_409_CONFLICT,
            )
        review.refresh_from_db()
        return Response(self.get_serializer(review).data)

    @action(detail=True, methods=["post"], url_path="approve")
    def approve(self, request, review_id=None):
        return self._moderate(request, approved=True)

    @action(detail=True, methods=["post"], url_path="reject")
    def reject(self, request, review_id=None):
        return self._moderate(request, approved=False)

    @action(
        detail=False,
        methods=["get"],
        url_path="summary",
        name="School rating summary",
    )
    def summary(self, request):
        """
        Aggregate rating for a school.

        GET /api/reviews/summary/?school=<school_id>
        """
        school_id = request.query_params.get("school")
        college_id = request.query_params.get("college")
        if bool(school_id) == bool(college_id):
            return Response(
                {"detail": "Provide exactly one 'school' or 'college' query parameter."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        school = get_object_or_404(School, pk=school_id) if school_id else None
        college = (
            get_object_or_404(public_college_queryset(), pk=college_id)
            if college_id
            else None
        )
        user = request.user
        if (
            school
            and
            user.is_authenticated
            and getattr(user, "role", None) == User.ROLE_SCHOOL_ADMIN
        ):
            assigned_school_id = getattr(
                getattr(user, "school_admin_profile", None),
                "school_id",
                None,
            )
            if assigned_school_id != school.pk:
                return Response(
                    {"detail": "You can only view reviews for your assigned school."},
                    status=status.HTTP_403_FORBIDDEN,
                )
        published = Review.objects.filter(
            school=school,
            status=Review.STATUS_APPROVED,
        ) if school else Review.objects.filter(
            college=college,
            status=Review.STATUS_APPROVED,
        )
        aggregate = published.aggregate(review_count=Count("review_id"))
        # average is computed in Python to avoid None handling differences
        ratings = list(published.values_list("rating", flat=True))
        average = round(sum(ratings) / len(ratings), 2) if ratings else None

        distribution = {str(star): 0 for star in range(1, 6)}
        for star in ratings:
            distribution[str(star)] += 1

        category_fields = (
            "academics_rating",
            "facilities_rating",
            "safety_rating",
            "communication_rating",
        )
        category_aggregate = published.aggregate(
            **{
                key: expression
                for field in category_fields
                for key, expression in (
                    (f"{field}_average", Avg(field)),
                    (f"{field}_count", Count(field)),
                )
            }
        )
        payload = {
            "average_rating": average,
            "review_count": (
                school.display_review_count
                if school
                else college.display_review_count
            ),
            "distribution": distribution,
            "category_ratings": {
                field: {
                    "average": (
                        round(category_aggregate[f"{field}_average"], 2)
                        if category_aggregate[f"{field}_average"] is not None
                        else None
                    ),
                    "count": category_aggregate[f"{field}_count"],
                }
                for field in category_fields
            },
        }
        if school:
            payload.update(
                school_id=school.school_id,
                school_name=school.school_name,
            )
        else:
            payload.update(
                college_id=college.college_id,
                college_name=college.college_name,
            )
        return Response(SchoolRatingSummarySerializer(payload).data)

    @action(
        detail=False,
        methods=["get"],
        url_path="public-summary",
        name="Public school review summary",
    )
    def public_summary(self, request):
        """Aggregate rating across all published reviews."""
        from apps.schools.querysets import public_school_queryset

        published = self.filter_queryset(
            Review.objects.published().filter(
                Q(school__in=public_school_queryset())
                | Q(college__in=public_college_queryset())
            )
        ).distinct()
        aggregate = published.aggregate(
            average_rating=Avg("rating"),
            review_count=Count("review_id"),
        )
        distribution = {str(star): 0 for star in range(1, 6)}
        for row in published.values("rating").annotate(count=Count("review_id")):
            distribution[str(row["rating"])] = row["count"]
        payload = {
            "average_rating": (
                round(aggregate["average_rating"], 2)
                if aggregate["average_rating"] is not None
                else None
            ),
            "review_count": aggregate["review_count"],
            "distribution": distribution,
        }
        return Response(PublicRatingSummarySerializer(payload).data)
