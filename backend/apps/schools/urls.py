from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import (
    BoardViewSet,
    SchoolTypeViewSet,
    GradeViewSet,
    FacilityViewSet,
    SchoolViewSet,
    SchoolFacilityViewSet,
    SchoolGradeViewSet,
    SchoolFAQViewSet,
)
from .engagement_views import SchoolEngagementView
from rest_framework.routers import DefaultRouter
from .claim_api import SchoolClaimViewSet, ClaimDocumentDownloadView

app_name = 'schools'

router = DefaultRouter()
router.register(r'boards',             BoardViewSet,          basename='board')
router.register(r'school-types',     SchoolTypeViewSet,    basename='schooltype')
router.register(r'grades',         GradeViewSet,        basename='grade')
router.register(r'facilities',       FacilityViewSet,     basename='facility')
router.register(r'schools',          SchoolViewSet,        basename='school')
router.register(r'school-facilities', SchoolFacilityViewSet, basename='schoolfacility')
router.register(r'school-grades',   SchoolGradeViewSet,   basename='schoolgrade')
router.register(r'faqs', SchoolFAQViewSet, basename='schoolfaq')
router.register(r'claims', SchoolClaimViewSet, basename='school-claim')

urlpatterns = [
    path('engagement/', SchoolEngagementView.as_view(), name='school-engagement'),
    path('claims/documents/<uuid:document_id>/', ClaimDocumentDownloadView.as_view(), name='school-claim-document'),
    path('', include(router.urls)),
]
