from rest_framework import generics, status, viewsets
from rest_framework.permissions import (
    IsAuthenticated,
    AllowAny,
)
from rest_framework.response import Response
from rest_framework.serializers import ValidationError
from rest_framework.throttling import ScopedRateThrottle

from django_filters.rest_framework import DjangoFilterBackend
from rest_framework.filters import SearchFilter, OrderingFilter
from django.db.models import Q

from apps.users.permissions import (
    IsStaffAdmin,
    IsParent,
    IsOwnChildOrHigher,
    IsOwnEnquiryOrHigher,
)
from apps.colleges.engagement import attach_visitor_cookie as attach_college_visitor_cookie
from apps.colleges.engagement import record_college_engagement
from apps.colleges.models import CollegeEngagement
from apps.users.models import User
from apps.schools.engagement import attach_visitor_cookie, record_school_engagement
from apps.schools.models import SchoolEngagement

from .models import Child, AdmissionEnquiry
from .serializers import ChildSerializer, AdmissionEnquirySerializer, CounsellingRequestSerializer


# ============================================================
# CHILD VIEWSET
# ============================================================

class ChildViewSet(viewsets.ModelViewSet):
    base_queryset = Child.objects.select_related(
        "parent_profile",
        "current_grade",
        "parent_profile__user",
    )

    queryset = base_queryset.all()
    serializer_class = ChildSerializer

    filter_backends = [
        DjangoFilterBackend,
        SearchFilter,
        OrderingFilter,
    ]

    search_fields = ["name"]

    filterset_fields = [
        "parent_profile",
        "gender",
        "current_grade",
    ]

    ordering_fields = [
        "name",
        "date_of_birth",
        "created_at",
    ]

    def get_queryset(self):
        """
        DRF does NOT run object-level permissions on the `list` action.
        We MUST scope the base queryset here or a Parent user will see
        every child in the database.
        """
        user = getattr(self.request, 'user', None)
        qs = self.base_queryset

        if user is None or not user.is_authenticated:
            return qs.none()

        role = getattr(user, 'role', None)

        # Super/Staff admins see every child in the system
        if role in (User.ROLE_SUPER_ADMIN, User.ROLE_STAFF_ADMIN):
            return qs.all()

        # School admins see children who have enquiries at their school
        if role == User.ROLE_SCHOOL_ADMIN:
            school_id = getattr(
                getattr(user, 'school_admin_profile', None),
                'school_id',
                None,
            )
            if school_id is None:
                return qs.none()
            return qs.filter(
                enquiries__school_id=school_id,
            ).distinct()

        # Parents see ONLY their own children
        if role == User.ROLE_PARENT:
            profile_id = getattr(
                getattr(user, 'parent_profile', None),
                'pk',
                None,
            )
            if profile_id is None:
                return qs.none()
            return qs.filter(parent_profile_id=profile_id)

        # Unknown role: nothing
        return qs.none()

    def get_permissions(self):
        """
        Create:
            Authenticated parents only.

        List/Retrieve:
            Authenticated users with appropriate permissions.

        Update/Delete:
            The child's parent or an authorized higher-level role.
        """
        if self.action == "create":
            return [IsAuthenticated(), IsParent()]

        if self.action in ("update", "partial_update", "destroy"):
            return [IsAuthenticated(), IsOwnChildOrHigher()]

        # list/retrieve: get_queryset scopes the rows; allow any authenticated viewer
        # (object-level still guards retrieve for extra safety on detail URLs)
        return [IsAuthenticated(), IsOwnChildOrHigher()]

    def perform_create(self, serializer):
        parent_profile = getattr(self.request.user, "parent_profile", None)
        if parent_profile is None:
            raise ValidationError({"detail": "A parent profile is required to add a child."})
        serializer.save(parent_profile=parent_profile)


# ============================================================
# ADMISSION ENQUIRY VIEWSET
# ============================================================

class AdmissionEnquiryViewSet(viewsets.ModelViewSet):
    base_queryset = AdmissionEnquiry.objects.select_related(
        "parent_profile",
        "parent_profile__user",
        "child",
        "child__current_grade",
        "school",
        "college",
        "college_program",
        "academic_year",
        "applying_for_grade",
        "assigned_to",
    )

    queryset = base_queryset.all()
    serializer_class = AdmissionEnquirySerializer

    filter_backends = [
        DjangoFilterBackend,
        SearchFilter,
        OrderingFilter,
    ]

    search_fields = [
        "enquiry_code",
        "message",
        "parent_profile__user__username",
        "child__name",
    ]

    def get_search_fields(self, request):
        from apps.subscriptions.access import current_subscription

        if getattr(request.user, "role", None) == User.ROLE_SCHOOL_ADMIN:
            school = getattr(getattr(request.user, "school_admin_profile", None), "school", None)
            if current_subscription(school) is None:
                return ["enquiry_code", "source", "status", "applying_for_grade__grade_name"]
        return self.search_fields

    filterset_fields = [
        "school",
        "college",
        "status",
        "priority",
        "source",
        "academic_year",
        "assigned_to",
        "parent_profile",
        "child",
        "applying_for_grade",
    ]

    ordering = ["-created_at"]

    ordering_fields = [
        "created_at",
        "updated_at",
        "next_followup_at",
        "closed_at",
        "priority",
    ]

    def get_queryset(self):
        """
        SCOPE rows by the calling user's role.
        Object-level permissions do NOT run on `list` — this is the
        single source of truth for "which enquiries can this user see".
        """
        user = getattr(self.request, 'user', None)
        qs = self.base_queryset

        # Unauthenticated: can CREATE enquiries but cannot READ any list
        if user is None or not user.is_authenticated:
            return qs.none()

        role = getattr(user, 'role', None)

        # Super admins & CRM staff see the whole enquiry pipeline
        if role in (User.ROLE_SUPER_ADMIN, User.ROLE_STAFF_ADMIN):
            return qs.all()

        # School admins see ONLY enquiries routed to their own school
        if role == User.ROLE_SCHOOL_ADMIN:
            school_id = getattr(
                getattr(user, 'school_admin_profile', None),
                'school_id',
                None,
            )
            return qs.filter(school_id=school_id) if school_id else qs.none()

        # Parents see ONLY their own enquiries
        if role == User.ROLE_PARENT:
            profile_id = getattr(
                getattr(user, 'parent_profile', None),
                'pk',
                None,
            )
            return qs.filter(parent_profile_id=profile_id) if profile_id else qs.none()

        return qs.none()

    def get_permissions(self):
        """
        Create:
            Public enquiries are allowed, including guest enquiries.

        Destroy:
            Authenticated staff admins only.

        Other actions:
            Authenticated users must pass the enquiry permission check.
        """
        if self.action == "create":
            return [AllowAny()]

        if self.action == "destroy":
            return [IsAuthenticated(), IsStaffAdmin()]

        return [IsAuthenticated(), IsOwnEnquiryOrHigher()]

    def perform_create(self, serializer):
        user = self.request.user
        if (
            user
            and user.is_authenticated
            and getattr(user, "role", None) == User.ROLE_PARENT
        ):
            parent_profile = getattr(user, "parent_profile", None)
            if parent_profile is not None:
                serializer.save(parent_profile=parent_profile)
                return
        serializer.save()

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        self.perform_create(serializer)
        headers = self.get_success_headers(serializer.data)
        reused = getattr(serializer.instance, "_duplicate_of_existing", False)
        response = Response(
            serializer.data,
            status=status.HTTP_200_OK if reused else status.HTTP_201_CREATED,
            headers=headers,
        )
        if not reused and serializer.instance.school_id:
            result = record_school_engagement(
                serializer.instance.school,
                SchoolEngagement.EVENT_ENQUIRY_SUBMIT,
                request,
            )
            attach_visitor_cookie(response, result.visitor_cookie)
        elif not reused and serializer.instance.college_id:
            result = record_college_engagement(
                serializer.instance.college,
                CollegeEngagement.EVENT_ENQUIRY_SUBMIT,
                request,
            )
            attach_college_visitor_cookie(response, result.visitor_cookie)
        return response


class CounsellingRequestCreateView(generics.CreateAPIView):
    serializer_class = CounsellingRequestSerializer
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "counselling"
