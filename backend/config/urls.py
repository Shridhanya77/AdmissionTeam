"""
URL configuration for BoardingEdu backend project.

Root routes:
  /                                -> Redirects to /api/ (API root)
  /api/                            -> Aggregated DRF browsable API root (all endpoints)
  /admin/                          -> Django Admin
  /api-auth/                       -> DRF Browsable API login/logout
  /api/auth/jwt/token/             -> JWT obtain (SimpleJWT w/ rotation)
  /api/auth/jwt/token/refresh/     -> JWT refresh
  /api/auth/jwt/token/verify/      -> JWT verify
  /api/auth/jwt/blacklist/         -> JWT refresh token blacklist
  /api/geography/                  -> Country / State / City / Location CRUD
  /api/schools/                    -> Board / SchoolType / Grade / Facility / School / SchoolFacility
  /api/fees/                       -> AcademicYear / FeeTerm / FeeStructure / FeeItem
  /api/users/                      -> User / ParentProfile / SchoolAdminProfile / StaffAdminProfile
  /api/admissions/                 -> Child / AdmissionEnquiry
"""

from django.contrib import admin
from django.urls import include, path, reverse
from django.http import HttpResponseRedirect
from drf_spectacular.views import (
    SpectacularAPIView,
    SpectacularRedocView,
    SpectacularSwaggerView,
)
from rest_framework.response import Response
from rest_framework.reverse import reverse as drf_reverse
from rest_framework.views import APIView
from rest_framework.permissions import AllowAny
from rest_framework_simplejwt.views import (
    TokenObtainPairView,
    TokenRefreshView,
    TokenVerifyView,
    TokenBlacklistView,
)
from apps.notifications.otp_views import (
    EmailChangeOtpView,
    EmailChangeVerifyView,
    OtpResendView,
    OtpVerifyView,
)
from apps.users.serializers import (
    ApprovedSchoolAdminTokenRefreshSerializer,
    EmailOrUsernameTokenObtainPairSerializer,
)
from apps.dashboards.views import PublicPlatformSummaryView
from .health import healthz, readyz
from .admin_dashboard import install_admin_dashboard
from .school_media import serve_college_media, serve_day_school_media, serve_school_media


install_admin_dashboard()


class EmailOrUsernameTokenObtainPairView(TokenObtainPairView):
    serializer_class = EmailOrUsernameTokenObtainPairSerializer


class ApprovedSchoolAdminTokenRefreshView(TokenRefreshView):
    serializer_class = ApprovedSchoolAdminTokenRefreshSerializer


def root_redirect_view(request):
    return HttpResponseRedirect(drf_reverse("api-root", request=request))


class BoardingEduApiRoot(APIView):
    """
    Aggregated browsable API root listing every mounted endpoint group.
    Returns a JSON object mapping group labels to their list URLs.
    Works both for DRF browsable API (HTML) and raw Accept: application/json.
    """

    permission_classes = [AllowAny]
    throttle_scope = None

    def get(self, request, format=None):
        return Response(
            {
                "_meta": {
                    "project": "AdmissionTeam Education Discovery Platform",
                    "version": "v1",
                    "authentication": "JWT via SimpleJWT (token rotation + blacklist)",
                    "pagination": "CursorPagination (default); school and program directories use page-number pagination",
                },
                "auth": {
                    "token_obtain_pair": drf_reverse("token_obtain_pair", request=request, format=format),
                    "token_refresh": drf_reverse("token_refresh", request=request, format=format),
                    "token_verify": drf_reverse("token_verify", request=request, format=format),
                    "token_blacklist": drf_reverse("token_blacklist", request=request, format=format),
                    "browsable_api_login": drf_reverse("rest_framework:login", request=request, format=format),
                },
                "apps": {
                    "geography": drf_reverse("geography:country-list", request=request, format=format).rsplit("/countries/", 1)[0] + "/",
                    "schools":   drf_reverse("schools:board-list",   request=request, format=format).rsplit("/boards/",   1)[0] + "/",
                    "fees":      drf_reverse("fees:academicyear-list", request=request, format=format).rsplit("/academic-years/", 1)[0] + "/",
                    "users":     drf_reverse("users:user-list",      request=request, format=format).rsplit("/users/",      1)[0] + "/",
                    "notifications": "/api/notifications/",
                    "admissions": drf_reverse("admissions:child-list", request=request, format=format).rsplit("/children/", 1)[0] + "/",
                    "reviews":   "/api/reviews/",
                    "search":    "/api/search/",
                    "guides":    "/api/guides/articles/",
                    "blogs":     "/api/blogs/",
                    "blog_categories": "/api/blog-categories/",
                },
                "docs": {
                    "schema": drf_reverse("schema", request=request, format=format),
                    "swagger_ui": drf_reverse("swagger-ui", request=request, format=format),
                    "redoc": drf_reverse("redoc", request=request, format=format),
                },
                "health": {
                    "liveness": drf_reverse("healthz", request=request, format=format),
                    "readiness": drf_reverse("readyz", request=request, format=format),
                },
                "admin": drf_reverse("admin:index", request=request, format=format),
            }
        )


urlpatterns = [
    # Root -> redirect to browsable API root
    path("", root_redirect_view, name="root-redirect"),
    # Aggregated API root
    path("api/", BoardingEduApiRoot.as_view(), name="api-root"),
    path("api/public/statistics/", PublicPlatformSummaryView.as_view(), name="public-statistics"),
    # Django Admin
    path("admin/", admin.site.urls),
    # DRF Browsable API auth (login/logout buttons in web UI)
    path("api-auth/", include("rest_framework.urls", namespace="rest_framework")),
    # ===== JWT AUTH (SimpleJWT with token rotation + blacklist enabled) =====
    path(
        "api/auth/jwt/token/",
        EmailOrUsernameTokenObtainPairView.as_view(),
        name="token_obtain_pair",
    ),
    path("api/auth/otp/verify/", OtpVerifyView.as_view(), name="otp-verify"),
    path("api/auth/otp/resend/", OtpResendView.as_view(), name="otp-resend"),
    path("api/auth/otp/email/", EmailChangeOtpView.as_view(), name="otp-email-change"),
    path("api/auth/otp/email/verify/", EmailChangeVerifyView.as_view(), name="otp-email-verify"),
    path(
        "api/auth/jwt/token/refresh/",
        ApprovedSchoolAdminTokenRefreshView.as_view(),
        name="token_refresh",
    ),
    path(
        "api/auth/jwt/token/verify/",
        TokenVerifyView.as_view(),
        name="token_verify",
    ),
    path(
        "api/auth/jwt/blacklist/",
        TokenBlacklistView.as_view(),
        name="token_blacklist",
    ),
    # ===== Geography App =====
    path("api/geography/", include("apps.geography.urls", namespace="geography")),
    # ===== Schools App =====
    path("api/schools/", include("apps.schools.urls", namespace="schools")),
    # ===== Colleges App =====
    path("api/colleges/", include("apps.colleges.urls", namespace="colleges")),
    # ===== Fees App =====
    path("api/fees/", include("apps.fees.urls", namespace="fees")),
    # ===== Users App =====
    path("api/users/", include("apps.users.urls", namespace="users")),
    path("api/notifications/", include("apps.notifications.urls", namespace="notifications")),
    # ===== Admissions App =====
    path("api/admissions/", include("apps.admissions.urls", namespace="admissions")),
    path("api/subscriptions/", include("apps.subscriptions.urls", namespace="subscriptions")),
    # ===== Reviews App =====
    path("api/reviews/", include("apps.reviews.urls", namespace="reviews")),
    # ===== Search App (public autocomplete) =====
    path("api/search/", include("apps.search.urls", namespace="search")),
    path("api/guides/", include("apps.guides.urls", namespace="guides")),
    path("api/", include("apps.blogs.urls", namespace="blogs")),
    # ===== Role dashboards (school / parent / admin / staff-admin) =====
    path("api/dashboards/", include("apps.dashboards.urls", namespace="dashboards")),
    # ===== Website Control Center =====
    path("api/cms/", include("apps.cms.urls", namespace="cms")),
    # ===== Health probes (liveness / readiness) =====
    path("healthz", healthz, name="healthz"),
    path("readyz", readyz, name="readyz"),
    path("media/schools/<path:filename>", serve_school_media, name="school-media"),
    path("media/schools/<path:filename>/", serve_school_media, name="school-media-slash"),
    path("media/colleges/<path:filename>", serve_college_media, name="college-media"),
    path("media/colleges/<path:filename>/", serve_college_media, name="college-media-slash"),
    path("media/day-schools/<path:filename>", serve_day_school_media, name="day-school-media"),
    path("media/day-schools/<path:filename>/", serve_day_school_media, name="day-school-media-slash"),
    # ===== API schema & docs =====
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path(
        "api/schema/swagger-ui/",
        SpectacularSwaggerView.as_view(url_name="schema"),
        name="swagger-ui",
    ),
    path(
        "api/schema/redoc/",
        SpectacularRedocView.as_view(url_name="schema"),
        name="redoc",
    ),
]