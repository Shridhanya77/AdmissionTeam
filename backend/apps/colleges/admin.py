from django.contrib import admin, messages
from django.contrib.admin.models import LogEntry, CHANGE
from django import forms
from django.core.paginator import Paginator
from django.db import transaction
from django.http import HttpResponseForbidden, HttpResponse
from django.shortcuts import redirect, render
from django.urls import path, reverse
from django.utils.html import format_html
from django.utils import timezone
from unfold.admin import ModelAdmin, TabularInline

from apps.users.models import User
from apps.schools.models import InstitutionDisplayCountAudit
from .models import (
    College,
    CollegeCategory,
    CollegeCategoryAssignment,
    CollegeSourceRecord,
    CollegePhoto,
    CollegeDetail,
    CollegeProgram,
    CollegePlacement,
    CollegeCutoff,
    CollegeProgramSpecialization,
    CollegeProgramExam,
    InstitutionAccreditation,
)


def is_college_bulk_reviewer(user):
    return bool(
        getattr(user, "is_authenticated", False)
        and (
            getattr(user, "is_superuser", False)
            or getattr(user, "role", None) == User.ROLE_SUPER_ADMIN
        )
    )


def is_college_verifier(user):
    return bool(
        getattr(user, "is_authenticated", False)
        and (
            getattr(user, "is_superuser", False)
            or getattr(user, "role", None) in {
                User.ROLE_SUPER_ADMIN,
                User.ROLE_STAFF_ADMIN,
            }
        )
    )


class CollegeVerificationAdminForm(forms.Form):
    college_id = forms.UUIDField(widget=forms.HiddenInput)
    status = forms.ChoiceField(
        choices=[choice for choice in College.VERIFICATION_CHOICES]
    )
    note = forms.CharField(
        max_length=1000,
        min_length=1,
        widget=forms.Textarea(attrs={"rows": 3}),
    )


class CollegeCutoffInline(TabularInline):
    model = CollegeCutoff
    extra = 1
    fields = ("exam_name", "academic_year", "quota", "category", "round_number", "opening_rank", "closing_rank", "percentile_score")


class CollegeProgramSpecializationInline(TabularInline):
    model = CollegeProgramSpecialization
    extra = 0
    fields = ("name", "sort_order", "fact_source")


class CollegeProgramExamInline(TabularInline):
    model = CollegeProgramExam
    extra = 0
    fields = ("exam_name", "exam_code", "sort_order", "fact_source")


class CollegeDetailInline(admin.StackedInline):
    model = CollegeDetail
    extra = 0
    can_delete = False
    fields = (
        "approval_bodies",
        "university_affiliation",
        "naac_grade",
        "nba_accredited",
        "nirf_ranking",
        "ownership_type",
        "campus_size_acres",
        "hostel_available",
    )


class CollegeCategoryAssignmentInline(TabularInline):
    model = CollegeCategoryAssignment
    extra = 0


@admin.register(CollegeDetail)
class CollegeDetailAdmin(ModelAdmin):
    list_display = ("college", "ownership_type", "naac_grade", "nba_accredited", "nirf_ranking", "campus_size_acres")
    list_filter = ("ownership_type", "naac_grade", "nba_accredited")
    search_fields = ("college__college_name", "college__college_code", "university_affiliation", "approval_bodies")
    autocomplete_fields = ["college"]


@admin.register(College)
class CollegeAdmin(ModelAdmin):
    list_display = (
        "logo_preview",
        "college_name",
        "category_names",
        "college_code",
        "state",
        "city",
        "verification_status",
        "is_featured",
        "created_at",
        "updated_at",
        "status",
    )
    list_filter = (
        "verification_status",
        "is_featured",
        "categories",
        "status",
        "state",
        "city",
        "created_at",
    )
    search_fields = (
        "college_name",
        "college_code",
        "slug",
        "website",
        "detail__university_affiliation",
        "detail__approval_bodies",
        "accreditations__body",
        "accreditations__grade_or_status",
    )
    exclude = ("source_name", "source_url")
    autocomplete_fields = ["country", "state", "city"]
    change_list_template = "admin/colleges/college/change_list.html"
    inlines = [CollegeCategoryAssignmentInline, CollegeDetailInline]
    list_select_related = ("state", "city")
    date_hierarchy = "created_at"
    fieldsets = (
        (
            None,
            {
                "fields": (
                    "college_code",
                    "college_name",
                    "slug",
                    "country",
                    "state",
                    "city",
                    "address",
                    "locality",
                    "gender",
                    "pincode",
                )
            },
        ),
        (
            "Profile",
            {
                "fields": (
                    "phone",
                    "email",
                    "website",
                    "about",
                    "established_year",
                    "ownership",
                    "institution_type",
                    "logo_url",
                    "cover_image_url",
                )
            },
        ),
        (
            "Publishing",
            {
                "fields": (
                    "status",
                    "verification_status",
                    "is_featured",
                )
            },
        ),
        (
            "Popularity display counts",
            {
                "fields": (
                    "use_manual_review_count",
                    "managed_review_count",
                    "review_count_updated_by",
                    "review_count_updated_at",
                    "use_manual_view_count",
                    "managed_view_count",
                    "view_count_updated_by",
                    "view_count_updated_at",
                ),
                "description": (
                    "Super Admin only. Managed values are promotional display figures "
                    "and never overwrite genuine reviews or visitor analytics."
                ),
            },
        ),
    )

    def get_readonly_fields(self, request, obj=None):
        fields = list(super().get_readonly_fields(request, obj))
        is_super_admin = (
            getattr(request.user, "is_superuser", False)
            or getattr(request.user, "role", None) == User.ROLE_SUPER_ADMIN
        )
        if not is_super_admin:
            fields.extend([
                "use_manual_review_count",
                "managed_review_count",
                "use_manual_view_count",
                "managed_view_count",
                "review_count_updated_by",
                "review_count_updated_at",
                "view_count_updated_by",
                "view_count_updated_at",
            ])
        return list(dict.fromkeys(fields))

    def save_model(self, request, obj, form, change):
        previous_review = None
        previous_view = None
        if change:
            previous_review = (
                obj.__class__.objects.filter(pk=obj.pk)
                .values("use_manual_review_count", "managed_review_count")
                .first()
            )
            previous_view = (
                obj.__class__.objects.filter(pk=obj.pk)
                .values("use_manual_view_count", "managed_view_count")
                .first()
            )
        super().save_model(request, obj, form, change)
        now = timezone.now()
        is_super_admin = (
            getattr(request.user, "is_superuser", False)
            or getattr(request.user, "role", None) == User.ROLE_SUPER_ADMIN
        )
        if not is_super_admin:
            return
        if change and previous_review and (
            previous_review["use_manual_review_count"] != obj.use_manual_review_count
            or previous_review["managed_review_count"] != obj.managed_review_count
        ):
            obj.review_count_updated_by = request.user
            obj.review_count_updated_at = now
            obj.save(update_fields=["review_count_updated_by", "review_count_updated_at"])
            InstitutionDisplayCountAudit.objects.create(
                college=obj,
                count_type=InstitutionDisplayCountAudit.COUNT_REVIEW,
                previous_value=previous_review["managed_review_count"],
                new_value=obj.managed_review_count,
                previous_manual_enabled=previous_review["use_manual_review_count"],
                new_manual_enabled=obj.use_manual_review_count,
                updated_by=request.user,
            )
        if change and previous_view and (
            previous_view["use_manual_view_count"] != obj.use_manual_view_count
            or previous_view["managed_view_count"] != obj.managed_view_count
        ):
            obj.view_count_updated_by = request.user
            obj.view_count_updated_at = now
            obj.save(update_fields=["view_count_updated_by", "view_count_updated_at"])
            InstitutionDisplayCountAudit.objects.create(
                college=obj,
                count_type=InstitutionDisplayCountAudit.COUNT_VIEW,
                previous_value=previous_view["managed_view_count"],
                new_value=obj.managed_view_count,
                previous_manual_enabled=previous_view["use_manual_view_count"],
                new_manual_enabled=obj.use_manual_view_count,
                updated_by=request.user,
            )

    def get_queryset(self, request):
        return super().get_queryset(request).prefetch_related(
            "category_assignments__category"
        )

    @admin.display(description="Category")
    def category_names(self, obj):
        names = [
            assignment.category.category
            for assignment in obj.category_assignments.all()
            if assignment.category_id
        ][:3]
        return ", ".join(dict(College.CATEGORY_CHOICES).get(name, name) for name in names) or "Unclassified"

    @admin.display(description="Logo")
    def logo_preview(self, obj):
        if not obj.logo_url:
            return "—"
        return format_html(
            '<img src="{}" alt="" style="width:42px;height:42px;object-fit:contain;border-radius:8px;border:1px solid #ddd;background:#fff">',
            obj.logo_url,
        )

    @admin.action(description="Export selected institutions as CSV")
    def export_institutions(self, request, queryset):
        import csv

        response = HttpResponse(content_type="text/csv")
        response["Content-Disposition"] = 'attachment; filename="institutions.csv"'
        writer = csv.writer(response)
        writer.writerow([
            "college_code",
            "college_name",
            "category",
            "state",
            "city",
            "verification_status",
            "source_name",
            "source_url",
            "logo_url",
        ])
        for college in queryset.select_related("state", "city").prefetch_related("categories").iterator():
            categories = ", ".join(
                college.categories.values_list("category", flat=True)
            )
            writer.writerow([
                college.college_code,
                college.college_name,
                categories,
                college.state.state_name,
                college.city.city_name,
                college.verification_status,
                college.source_name,
                college.source_url,
                college.logo_url,
            ])
        return response

    actions = ("export_institutions",)

    def has_module_permission(self, request):
        return (
            is_college_bulk_reviewer(request.user)
            or super().has_module_permission(request)
        )

    def has_view_permission(self, request, obj=None):
        return (
            is_college_bulk_reviewer(request.user)
            or super().has_view_permission(request, obj)
        )

    def get_urls(self):
        custom_urls = [
            path(
                "bulk-publish-unverified/",
                self.admin_site.admin_view(self.bulk_publish_unverified_view),
                name="colleges_college_bulk_publish_unverified",
            ),
            path(
                "verification-queue/",
                self.admin_site.admin_view(self.verification_queue_view),
                name="colleges_college_verification_queue",
            ),
        ]
        return custom_urls + super().get_urls()

    def verification_queue_view(self, request):
        if not is_college_verifier(request.user):
            return HttpResponseForbidden(
                "College verification requires Staff Admin or Super Admin."
            )

        error_form = None
        if request.method == "POST":
            form = CollegeVerificationAdminForm(request.POST)
            if form.is_valid():
                college_id = form.cleaned_data["college_id"]
                new_status = form.cleaned_data["status"]
                note = form.cleaned_data["note"].strip()
                allowed_statuses = {choice[0] for choice in College.VERIFICATION_CHOICES}
                if new_status not in allowed_statuses:
                    form.add_error("status", "Choose a valid verification status.")
                else:
                    try:
                        with transaction.atomic():
                            college = College.objects.select_for_update().select_related(
                                "state", "city"
                            ).get(pk=college_id)
                            previous_status = college.verification_status
                            if previous_status == new_status:
                                form.add_error(
                                    "status",
                                    "The college already has this verification status.",
                                )
                            else:
                                college.verification_status = new_status
                                update_fields = ["verification_status", "updated_at"]
                                if new_status == "VERIFIED":
                                    college.status = True
                                    update_fields.append("status")
                                elif previous_status == "VERIFIED":
                                    college.status = False
                                    update_fields.append("status")
                                college.save(update_fields=update_fields)
                                self.log_change(
                                    request,
                                    college,
                                    f"Verification changed from {previous_status} to "
                                    f"{new_status}. Review note: {note}",
                                )
                    except College.DoesNotExist:
                        form.add_error("college_id", "The selected college no longer exists.")
                    else:
                        if not form.errors:
                            messages.success(
                                request,
                                f"{college.college_name} verification status was updated.",
                            )
                            return redirect(
                                "admin:colleges_college_verification_queue"
                            )
            error_form = form

        pending_colleges = (
            College.objects.filter(
                verification_status__in=("UNVERIFIED", "PENDING")
            )
            .select_related("state", "city")
            .prefetch_related(
                "categories",
                "detail",
                "college_programs",
                "photos",
                "accreditations",
            )
            .order_by("-created_at", "college_name")
        )
        paginator = Paginator(pending_colleges, 50)
        page_obj = paginator.get_page(request.GET.get("p"))
        context = {
            **self.admin_site.each_context(request),
            "opts": self.model._meta,
            "title": "Colleges awaiting verification",
            "colleges": page_obj.object_list,
            "page_obj": page_obj,
            "verification_statuses": College.VERIFICATION_CHOICES,
            "error_form": error_form,
        }
        return render(
            request,
            "admin/colleges/college/verification_queue.html",
            context,
        )

    def changelist_view(self, request, extra_context=None):
        extra_context = extra_context or {}
        extra_context.update({
            "can_bulk_publish_unverified_colleges": is_college_bulk_reviewer(
                request.user
            ),
            "can_review_colleges": is_college_verifier(request.user),
            "college_verification_queue_url": reverse(
                "admin:colleges_college_verification_queue"
            ),
            "unverified_college_count": College.objects.filter(
                verification_status="UNVERIFIED"
            ).count(),
        })
        return super().changelist_view(request, extra_context=extra_context)

    def bulk_publish_unverified_view(self, request):
        if not is_college_bulk_reviewer(request.user):
            return HttpResponseForbidden(
                "Bulk College verification requires Super Admin."
            )

        unverified_colleges = College.objects.filter(
            verification_status="UNVERIFIED"
        )
        pending_count = unverified_colleges.count()
        if request.method == "POST":
            if request.POST.get("confirm_independent_review") != "yes":
                messages.error(
                    request,
                    "Confirm that you independently reviewed all selected Colleges.",
                )
                return redirect("admin:colleges_college_bulk_publish_unverified")

            updated_count = 0
            with transaction.atomic():
                colleges = list(
                    unverified_colleges.select_for_update().order_by(
                        "college_name",
                        "college_id",
                    )
                )
                for college in colleges:
                    college.status = True
                    college.verification_status = "VERIFIED"
                    college.save(
                        update_fields=[
                            "status",
                            "verification_status",
                            "updated_at",
                        ]
                    )
                    self.log_change(
                        request,
                        college,
                        "Bulk verified and published after explicit confirmation "
                        "of independent review.",
                    )
                    updated_count += 1

            if not updated_count:
                messages.info(request, "No unverified Colleges were found.")
                return redirect("admin:colleges_college_changelist")

            messages.success(
                request,
                f"Verified and published {updated_count} Colleges.",
            )
            return redirect("admin:colleges_college_changelist")

        return render(
            request,
            "admin/colleges/college/bulk_publish_unverified.html",
            {
                **self.admin_site.each_context(request),
                "opts": self.model._meta,
                "pending_count": pending_count,
                "changelist_url": reverse("admin:colleges_college_changelist"),
            },
        )


@admin.register(CollegeCategory)
class CollegeCategoryAdmin(ModelAdmin):
    list_display = ("category",)
    search_fields = ("category",)


@admin.register(CollegeCategoryAssignment)
class CollegeCategoryAssignmentAdmin(ModelAdmin):
    list_display = ("college", "category")
    search_fields = ("college__college_name",)
    autocomplete_fields = ["college", "category"]


@admin.register(CollegeSourceRecord)
class CollegeSourceRecordAdmin(ModelAdmin):
    list_display = ("college", "dataset", "fact_scope", "source_name", "collected_on", "verification_status", "import_key")
    list_filter = ("dataset", "fact_scope", "verification_status", "source_name")
    search_fields = ("college__college_name", "source_url", "payload_hash")
    autocomplete_fields = ["college"]
    date_hierarchy = "collected_on"

    @admin.action(description="Export selected source records as CSV")
    def export_source_records(self, request, queryset):
        import csv

        response = HttpResponse(content_type="text/csv")
        response["Content-Disposition"] = 'attachment; filename="college-source-records.csv"'
        writer = csv.writer(response)
        writer.writerow([
            "college",
            "dataset",
            "fact_scope",
            "source_name",
            "source_url",
            "collected_on",
            "verification_status",
            "import_key",
        ])
        for record in queryset.select_related("college").iterator():
            writer.writerow([
                record.college.college_name,
                record.dataset,
                record.fact_scope,
                record.source_name,
                record.source_url,
                record.collected_on,
                record.verification_status,
                record.import_key,
            ])
        return response

    actions = ("export_source_records",)


@admin.register(CollegePhoto)
class CollegePhotoAdmin(ModelAdmin):
    list_display = ("college", "category", "sort_order")
    search_fields = ("college__college_name", "image_url")
    autocomplete_fields = ["college"]


@admin.register(CollegeProgram)
class CollegeProgramAdmin(ModelAdmin):
    list_display = ("program_name", "institution", "degree_type", "degree_level", "duration_years", "annual_tuition_fee", "seats_available", "is_active")
    list_filter = ("degree_type", "degree_level", "is_active")
    search_fields = ("program_name", "specialization", "institution__college_name", "accepted_exams")
    autocomplete_fields = ["institution"]
    inlines = [
        CollegeProgramSpecializationInline,
        CollegeProgramExamInline,
        CollegeCutoffInline,
    ]


@admin.register(CollegePlacement)
class CollegePlacementAdmin(ModelAdmin):
    list_display = ("institution", "academic_year", "highest_package_lpa", "average_package_lpa", "placement_percentage", "total_offers")
    list_filter = ("academic_year",)
    search_fields = ("institution__college_name",)
    autocomplete_fields = ["institution", "academic_year"]


@admin.register(CollegeCutoff)
class CollegeCutoffAdmin(ModelAdmin):
    list_display = ("program", "exam_name", "academic_year", "quota", "category", "round_number", "opening_rank", "closing_rank", "percentile_score")
    list_filter = ("exam_name", "quota", "category", "academic_year")
    search_fields = ("program__program_name", "program__institution__college_name", "exam_name")
    autocomplete_fields = ["program", "academic_year"]


@admin.register(CollegeProgramSpecialization)
class CollegeProgramSpecializationAdmin(ModelAdmin):
    list_display = ("name", "program", "sort_order")
    search_fields = ("name", "program__program_name", "program__institution__college_name")
    autocomplete_fields = ["program", "fact_source"]


@admin.register(CollegeProgramExam)
class CollegeProgramExamAdmin(ModelAdmin):
    list_display = ("exam_name", "exam_code", "program")
    search_fields = ("exam_name", "exam_code", "program__program_name")
    autocomplete_fields = ["program", "fact_source"]


@admin.register(InstitutionAccreditation)
class InstitutionAccreditationAdmin(ModelAdmin):
    list_display = ("college", "body", "kind", "grade_or_status", "rank_year", "rank_band")
    list_filter = ("body", "kind")
    search_fields = ("college__college_name", "grade_or_status", "scope_label", "rank_category")
    autocomplete_fields = ["college", "program", "fact_source"]
