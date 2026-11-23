from django.contrib import admin
from .models import CollegeDetail, CollegeProgram, CollegePlacement, CollegeCutoff


class CollegeCutoffInline(admin.TabularInline):
    model = CollegeCutoff
    extra = 1
    fields = ("exam_name", "academic_year", "quota", "category", "round_number", "opening_rank", "closing_rank", "percentile_score")


@admin.register(CollegeDetail)
class CollegeDetailAdmin(admin.ModelAdmin):
    list_display = ("school", "ownership_type", "naac_grade", "nba_accredited", "nirf_ranking", "campus_size_acres")
    list_filter = ("ownership_type", "naac_grade", "nba_accredited")
    search_fields = ("school__school_name", "school__school_code", "university_affiliation", "approval_bodies")
    autocomplete_fields = ["school"]


@admin.register(CollegeProgram)
class CollegeProgramAdmin(admin.ModelAdmin):
    list_display = ("program_name", "institution", "degree_type", "degree_level", "duration_years", "annual_tuition_fee", "seats_available", "is_active")
    list_filter = ("degree_type", "degree_level", "is_active")
    search_fields = ("program_name", "specialization", "institution__school_name", "accepted_exams")
    autocomplete_fields = ["institution"]
    inlines = [CollegeCutoffInline]


@admin.register(CollegePlacement)
class CollegePlacementAdmin(admin.ModelAdmin):
    list_display = ("institution", "academic_year", "highest_package_lpa", "average_package_lpa", "placement_percentage", "total_offers")
    list_filter = ("academic_year",)
    search_fields = ("institution__school_name",)
    autocomplete_fields = ["institution", "academic_year"]


@admin.register(CollegeCutoff)
class CollegeCutoffAdmin(admin.ModelAdmin):
    list_display = ("program", "exam_name", "academic_year", "quota", "category", "round_number", "opening_rank", "closing_rank", "percentile_score")
    list_filter = ("exam_name", "quota", "category", "academic_year")
    search_fields = ("program__program_name", "program__institution__school_name", "exam_name")
    autocomplete_fields = ["program", "academic_year"]
