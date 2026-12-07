from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import (
    CollegeViewSet,
    CollegeProgramViewSet,
    CollegePlacementViewSet,
    CollegeCutoffViewSet,
)
from .engagement_views import CollegeEngagementView

app_name = "colleges"

router = DefaultRouter()
router.register(r"institutions", CollegeViewSet, basename="institution")
router.register(r"programs", CollegeProgramViewSet, basename="program")
router.register(r"placements", CollegePlacementViewSet, basename="placement")
router.register(r"cutoffs", CollegeCutoffViewSet, basename="cutoff")

urlpatterns = [
    path("engagement/", CollegeEngagementView.as_view(), name="engagement"),
    path("", include(router.urls)),
]
