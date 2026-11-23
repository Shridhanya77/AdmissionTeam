from rest_framework import viewsets, permissions, filters
from django_filters.rest_framework import DjangoFilterBackend
from .models import CollegeProgram, CollegePlacement, CollegeCutoff
from .serializers import (
    CollegeProgramSerializer,
    CollegePlacementSerializer,
    CollegeCutoffSerializer,
)


class CollegeProgramViewSet(viewsets.ReadOnlyModelViewSet):
    """
    Public catalogue of college programs & degrees with filters by institution, degree, and level.
    """
    queryset = CollegeProgram.objects.filter(is_active=True).select_related("institution")
    serializer_class = CollegeProgramSerializer
    permission_classes = [permissions.AllowAny]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ["institution", "degree_type", "degree_level", "institution__institution_category"]
    search_fields = ["program_name", "specialization", "accepted_exams", "institution__school_name"]
    ordering_fields = ["sort_order", "annual_tuition_fee", "duration_years"]
    ordering = ["sort_order", "program_name"]


class CollegePlacementViewSet(viewsets.ReadOnlyModelViewSet):
    """
    Public placement records by institution and year.
    """
    queryset = CollegePlacement.objects.select_related("institution", "academic_year")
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
    queryset = CollegeCutoff.objects.select_related("program", "program__institution", "academic_year")
    serializer_class = CollegeCutoffSerializer
    permission_classes = [permissions.AllowAny]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter]
    filterset_fields = ["program", "exam_name", "quota", "category", "round_number"]
    search_fields = ["exam_name", "program__program_name"]
