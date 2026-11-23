from rest_framework import serializers
from .models import CollegeDetail, CollegeProgram, CollegePlacement, CollegeCutoff


class CollegeCutoffSerializer(serializers.ModelSerializer):
    academic_year_code = serializers.CharField(source="academic_year.year_code", read_only=True)

    class Meta:
        model = CollegeCutoff
        fields = [
            "cutoff_id",
            "program",
            "academic_year",
            "academic_year_code",
            "exam_name",
            "quota",
            "category",
            "round_number",
            "opening_rank",
            "closing_rank",
            "percentile_score",
        ]


class CollegeProgramSerializer(serializers.ModelSerializer):
    degree_type_display = serializers.CharField(source="get_degree_type_display", read_only=True)
    degree_level_display = serializers.CharField(source="get_degree_level_display", read_only=True)
    cutoffs = CollegeCutoffSerializer(many=True, read_only=True)

    class Meta:
        model = CollegeProgram
        fields = [
            "program_id",
            "institution",
            "degree_type",
            "degree_type_display",
            "program_name",
            "specialization",
            "degree_level",
            "degree_level_display",
            "duration_years",
            "seats_available",
            "annual_tuition_fee",
            "total_course_fee",
            "eligibility_criteria",
            "accepted_exams",
            "is_active",
            "sort_order",
            "cutoffs",
        ]


class CollegePlacementSerializer(serializers.ModelSerializer):
    academic_year_code = serializers.CharField(source="academic_year.year_code", read_only=True)

    class Meta:
        model = CollegePlacement
        fields = [
            "placement_id",
            "institution",
            "academic_year",
            "academic_year_code",
            "highest_package_lpa",
            "average_package_lpa",
            "median_package_lpa",
            "placement_percentage",
            "total_offers",
            "total_recruiters",
            "top_recruiters",
        ]


class CollegeDetailSerializer(serializers.ModelSerializer):
    ownership_type_display = serializers.CharField(source="get_ownership_type_display", read_only=True)
    naac_grade_display = serializers.CharField(source="get_naac_grade_display", read_only=True)

    class Meta:
        model = CollegeDetail
        fields = [
            "approval_bodies",
            "naac_grade",
            "naac_grade_display",
            "nba_accredited",
            "nirf_ranking",
            "university_affiliation",
            "ownership_type",
            "ownership_type_display",
            "campus_size_acres",
            "hostel_available",
        ]
