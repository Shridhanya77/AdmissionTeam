import logging

from botocore.exceptions import BotoCoreError, ClientError
from rest_framework.exceptions import ValidationError as RestValidationError
from django import forms
from django.contrib import admin, messages
from django.contrib.admin.helpers import ActionForm
from django.core.exceptions import ObjectDoesNotExist, SuspiciousFileOperation, ValidationError
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.core.paginator import Paginator
from django.db import IntegrityError, transaction
from django.db.models import Count, Q
from django.http import HttpResponseForbidden, HttpResponse
from django.shortcuts import redirect, render
from django.urls import path, reverse
from django.utils.html import format_html, format_html_join
from django.utils import timezone
from unfold.admin import ModelAdmin, TabularInline

from apps.users.models import SchoolAdminProfile, User
from apps.notifications.change_approval import (
    request_change_approval_code,
    verify_change_approval_code,
)
from apps.notifications.email_provider import EmailDeliveryError
from apps.notifications.models import EmailDelivery
from .claim_notifications import send_claim_notification
from apps.notifications.otp import OtpError
from apps.colleges.models import College, CollegeProfileChange
from apps.colleges.profile_changes import (
    college_profile_change_rows,
    review_college_profile_change,
)
from apps.users.school_admin_scope import (
    AssignedSchoolAdminMixin,
    CatalogVisibleToSchoolAdminMixin,
    assigned_school_id,
    manages_own_school,
)
from config.school_media import rewrite_school_media_url
from apps.contact_validation import normalize_phone_number
from .services import SchoolVerificationError, set_school_verification_status
from .querysets import school_verification_review_queryset
from .models import (
    Board,
    SchoolType,
    Grade,
    Facility,
    School,
    SchoolInstitutionCategory,
    SchoolPhoto,
    SchoolVideo,
    SchoolFacility,
    SchoolGrade,
    SchoolFAQ,
    FeaturedPromotion,
    SchoolVerificationEvent,
    SchoolProfileChange,
    SchoolContentChange,
    SchoolEngagement,
    SchoolEngagementWeight,
    SchoolPopularity,
    SchoolPopularityConfig,
    InstitutionFactSource,
    BoardingSchoolProfile,
    InstitutionDisplayCountAudit,
    SchoolClaimRequest,
    SchoolClaimDocument,
    SchoolClaimVerification,
    SchoolOwnership,
    SchoolClaimAuditLog,
)

from .utils import next_school_code


BOARDINGEDU_SOURCE_NAME = "BoardingEdu"


def _notify_school_claim_applicant(claim, subject, notification_type, heading, body):
    try:
        return send_claim_notification(
            claim,
            subject=subject,
            notification_type=notification_type,
            heading=heading,
            body=body,
            note=body,
        )
    except EmailDeliveryError as exc:
        logger.warning("School claim email failed: %s", exc.error_code)
        return (
            EmailDelivery.objects.filter(delivery_id=exc.delivery_id).first()
            if exc.delivery_id
            else None
        )


def _claim_action_note(request):
    return str(
        getattr(request, "claim_action_note", "")
        or request.POST.get("reason", "")
    ).strip()


class SchoolClaimActionForm(ActionForm):
    reason = forms.CharField(
        required=False,
        max_length=1000,
        label="Action reason",
        help_text="Required for rejection and suspension; used as the notification note.",
        widget=forms.Textarea(attrs={"rows": 2}),
    )


class InstitutionCategoryFilter(admin.SimpleListFilter):
    title = "institution category"
    parameter_name = "institution_category"

    def lookups(self, request, model_admin):
        return School.INSTITUTION_CATEGORY_CHOICES

    def queryset(self, request, queryset):
        if not self.value():
            return queryset
        return queryset.filter(
            Q(institution_category=self.value())
            | Q(category_links__category=self.value())
        ).distinct()


class SchoolInstitutionCategoryInline(TabularInline):
    model = SchoolInstitutionCategory
    extra = 0

    def formfield_for_choice_field(self, db_field, request, **kwargs):
        if db_field.name == "category":
            kwargs["choices"] = [("BOARDING_SCHOOL", "Boarding School")]
        return super().formfield_for_choice_field(db_field, request, **kwargs)


class SchoolBulkPublishError(ValueError):
    pass


class SchoolAdminForm(forms.ModelForm):
    school_code = forms.CharField(
        required=False,
        label="School code",
        help_text="Generated automatically when the school is added.",
    )

    class Meta:
        model = School
        fields = "__all__"

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        category = self.fields.get("institution_category")
        if category:
            category.choices = [
                ("", "---------"),
                ("BOARDING_SCHOOL", "Boarding School"),
            ]

    def clean_school_code(self):
        return (self.cleaned_data.get("school_code") or "").strip()

    def clean_phone(self):
        value = (self.cleaned_data.get("phone") or "").strip()
        if not value:
            return ""
        try:
            normalized = normalize_phone_number(value)
        except RestValidationError as error:
            raise forms.ValidationError(error.detail)
        from apps.contact_validation import PHONE_COUNTRY_DIAL_CODES
        dial_code = next(
            (
                code
                for code in sorted(PHONE_COUNTRY_DIAL_CODES, key=len, reverse=True)
                if normalized.startswith(code)
            ),
            "",
        )
        return "+" + dial_code + " " + normalized[len(dial_code):]

    def clean_slug(self):
        value = (self.cleaned_data.get("slug") or "").strip()
        if value:
            return value
        name = (self.cleaned_data.get("school_name") or "").strip()
        if not name:
            raise forms.ValidationError("Enter a school name to generate the URL slug.")
        from .utils import unique_school_slug
        return unique_school_slug(name)

    def save(self, commit=True):
        school = super().save(commit=False)
        if not school.school_code:
            school.school_code = next_school_code()
        if commit:
            school.save()
            self.save_m2m()
        return school
from .content_changes import (
    content_change_rows,
    review_school_content_change,
    submit_school_content_change,
)
from .profile_changes import (
    PROFILE_CHANGE_FIELDS,
    profile_change_rows,
    review_school_profile_change,
    submit_school_profile_changes,
)
from .public_urls import public_school_url


logger = logging.getLogger(__name__)


def media_preview_html(url):
    """Show the R2 proxy URL Django actually serves, not www.boardingedu.com."""
    src = rewrite_school_media_url(url)
    if not src:
        return "No image URL"
    return format_html(
        '<img src="{}" alt="" style="max-width:180px;max-height:120px;object-fit:cover;'
        'border-radius:8px;display:block;margin:6px 0;" />'
        '<a href="{}" target="_blank" rel="noopener">{}</a>',
        src,
        src,
        src,
    )


def render_fee_structures_panel(obj):
    if obj is None or obj.pk is None:
        return "Save the school before adding its fee structures."

    add_url = f"{reverse('admin:fees_feestructure_add')}?school={obj.pk}"
    structures = (
        obj.fee_structures.select_related("academic_year")
        .annotate(item_count=Count("fee_items"))
        .order_by("-academic_year__start_date")
    )
    if not structures:
        return format_html(
            '<p>No fee structures yet. '
            '<a class="button" href="{}">Add fee structure</a></p>'
            '<p>Create the academic-year structure, add fee components, then publish it '
            'to display it on the school profile.</p>',
            add_url,
        )

    rows = format_html_join(
        "",
        '<li><a href="{}">{}</a> — {} · {} fee item{}</li>',
        (
            (
                reverse("admin:fees_feestructure_change", args=(structure.pk,)),
                f"{structure.academic_year.year_code}: {structure.structure_name}",
                "Published" if structure.status and structure.published else "Draft",
                structure.item_count,
                "" if structure.item_count == 1 else "s",
            )
            for structure in structures
        ),
    )
    return format_html(
        '<ul>{}</ul><p><a class="button" href="{}">Add fee structure</a></p>',
        rows,
        add_url,
    )


def is_verification_admin(user):
    """Staff admins, super admins, and Django superusers may verify schools.

    A superuser created with ``createsuperuser`` keeps the default Parent role
    until it is changed, but still owns the platform and must reach this queue.
    """
    if not getattr(user, "is_authenticated", False):
        return False
    if getattr(user, "is_superuser", False):
        return True
    return getattr(user, "role", None) in (
        User.ROLE_STAFF_ADMIN,
        User.ROLE_SUPER_ADMIN,
    )


def is_claim_reviewer(user):
    if not getattr(user, "is_authenticated", False):
        return False
    if getattr(user, "is_superuser", False) or getattr(user, "role", None) == User.ROLE_SUPER_ADMIN:
        return True
    return bool(
        getattr(user, "role", None) == User.ROLE_STAFF_ADMIN
        and user.has_perm("schools.view_schoolclaimrequest")
    )


def is_school_change_reviewer(user):
    return bool(
        getattr(user, "is_authenticated", False)
        and (
            getattr(user, "is_superuser", False)
            or getattr(user, "role", None) == User.ROLE_SUPER_ADMIN
        )
    )


class SchoolVerificationAdminForm(forms.Form):
    school_id = forms.UUIDField(widget=forms.HiddenInput)
    status = forms.ChoiceField(choices=School.VERIFICATION_CHOICES)
    note = forms.CharField(
        max_length=1000,
        widget=forms.Textarea(attrs={"rows": 2}),
    )


# ============================================================
# MASTER DATA
# ============================================================

@admin.register(Board)
class BoardAdmin(CatalogVisibleToSchoolAdminMixin, ModelAdmin):
    list_display = (
        "board_code",
        "board_name",
        "slug",
        "status",
        "created_at",
    )
    list_filter = ("status",)
    search_fields = ("board_code", "board_name", "slug")
    prepopulated_fields = {"slug": ("board_name",)}
    ordering = ("board_name",)


@admin.register(SchoolType)
class SchoolTypeAdmin(CatalogVisibleToSchoolAdminMixin, ModelAdmin):
    list_display = (
        "type_code",
        "type_name",
        "slug",
        "status",
        "created_at",
    )
    list_filter = ("status",)
    search_fields = ("type_code", "type_name", "slug")
    ordering = ("type_name",)
    readonly_fields = (
        "type_code",
        "type_name",
        "slug",
        "status",
        "created_at",
        "updated_at",
    )

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Grade)
class GradeAdmin(CatalogVisibleToSchoolAdminMixin, ModelAdmin):
    list_display = (
        "grade_code",
        "grade_name",
        "sort_order",
        "status",
        "created_at",
    )
    list_filter = ("status",)
    search_fields = ("grade_code", "grade_name")
    ordering = ("sort_order",)


@admin.register(SchoolFAQ)
class SchoolFAQAdmin(ModelAdmin):
    list_display = (
        "question",
        "category",
        "page_scope",
        "institution_type",
        "college_category",
        "country",
        "state",
        "city",
        "location",
        "board",
        "school_type",
        "sort_order",
        "status",
    )
    list_filter = (
        "page_scope",
        "institution_type",
        "college_category",
        "category",
        "status",
        "country",
        "state",
        "city",
        "location",
        "board",
        "school_type",
    )
    search_fields = ("question", "answer")
    ordering = ("sort_order", "question")


@admin.register(Facility)
class FacilityAdmin(CatalogVisibleToSchoolAdminMixin, ModelAdmin):
    list_display = (
        "facility_code",
        "facility_name",
        "category",
        "slug",
        "status",
        "created_at",
    )
    list_filter = ("category", "status")
    search_fields = (
        "facility_code",
        "facility_name",
        "slug",
        "category",
    )
    prepopulated_fields = {"slug": ("facility_name",)}
    ordering = ("category", "facility_name")


# ============================================================
# SCHOOL
# ============================================================

class SchoolContentApprovalInlineMixin:
    def has_add_permission(self, request, obj=None):
        return not manages_own_school(request.user) and super().has_add_permission(
            request, obj
        )

    def has_change_permission(self, request, obj=None):
        return not manages_own_school(request.user) and super().has_change_permission(
            request, obj
        )

    def has_delete_permission(self, request, obj=None):
        return not manages_own_school(request.user) and super().has_delete_permission(
            request, obj
        )


class SchoolFacilityInline(SchoolContentApprovalInlineMixin, TabularInline):
    model = SchoolFacility
    extra = 1
    autocomplete_fields = ("facility",)
    fields = (
        "facility",
        "available",
        "quantity_or_capacity",
        "description",
    )
    verbose_name = "Facility"
    verbose_name_plural = "Facilities"

class SchoolGradeInline(SchoolContentApprovalInlineMixin, TabularInline):
    model = SchoolGrade
    extra = 5
    autocomplete_fields = ("grade",)
    fields = (
        "grade",
        "seats_available",
        "entry_age_min",
        "entry_age_max",
        "is_active",
    )
    verbose_name = "Grade offered"
    verbose_name_plural = "Grades"

class SchoolPhotoInline(SchoolContentApprovalInlineMixin, TabularInline):
    model = SchoolPhoto
    extra = 1
    verbose_name = "Photograph"
    verbose_name_plural = "Photographs"
    readonly_fields = ("photo_preview",)
    fields = (
        "photo_url",
        "photo_preview",
        "caption",
        "alt_text",
        "category",
        "sort_order",
        "status",
    )

    @admin.display(description="Preview")
    def photo_preview(self, obj):
        return media_preview_html(getattr(obj, "photo_url", ""))

class SchoolVideoInline(TabularInline):
    model = SchoolVideo
    extra = 0
    verbose_name = "Video"
    verbose_name_plural = "Videos"
    fields = ("video_url", "thumbnail_url", "caption", "category", "sort_order", "status")


class ProfileGapFilter(admin.SimpleListFilter):
    title = "profile gaps"
    parameter_name = "profile_gap"

    def lookups(self, request, model_admin):
        return (
            ("logo", "Missing logo"),
            ("cover", "Missing cover photograph"),
            ("about", "Missing description"),
            ("contact", "Missing phone and email"),
            ("locality", "Missing locality"),
            ("board", "Missing education board"),
            ("fees", "Missing published fees"),
        )

    def queryset(self, request, queryset):
        blank = {
            "logo": Q(school_logo_url="") | Q(school_logo_url__isnull=True),
            "cover": Q(school_image_url="") | Q(school_image_url__isnull=True),
            "about": Q(about="") | Q(about__isnull=True),
            "contact": (Q(phone="") | Q(phone__isnull=True)) & (Q(email="") | Q(email__isnull=True)),
            "locality": Q(location__isnull=True),
        }
        if self.value() in blank:
            return queryset.filter(blank[self.value()])
        if self.value() == "board":
            return queryset.annotate(board_count=Count("boards", distinct=True)).filter(board_count=0)
        if self.value() == "fees":
            return queryset.exclude(fee_structures__published=True, fee_structures__status=True)
        return queryset


@admin.register(School)
class SchoolAdmin(AssignedSchoolAdminMixin, ModelAdmin):
    form = SchoolAdminForm
    school_filter = "pk"
    school_admin_can_add = False
    school_admin_can_delete = False
    change_list_template = "admin/schools/school/change_list.html"
    change_form_template = "admin/schools/school/change_form.html"
    list_per_page = 8
    list_display = (
        "school_code",
        "school_name",
        "institution_category_names",
        "city",
        "location",
        "board_names",
        "school_type_names",
        "gender",
        "ownership_type",
        "verification_status",
        "is_featured",
        "status",
    )

    @admin.action(description="Export selected institutions as CSV")
    def export_schools(self, request, queryset):
        import csv

        response = HttpResponse(content_type="text/csv")
        response["Content-Disposition"] = 'attachment; filename="boarding-schools.csv"'
        writer = csv.writer(response)
        writer.writerow([
            "school_code",
            "school_name",
            "institution_category",
            "state",
            "city",
            "verification_status",
            "logo_url",
            "cover_image_url",
        ])
        for school in queryset.select_related("state", "city").iterator():
            writer.writerow([
                school.school_code,
                school.school_name,
                school.institution_category,
                school.state.state_name,
                school.city.city_name,
                school.verification_status,
                school.school_logo_url,
                school.school_image_url,
            ])
        return response

    actions = ("export_schools",)

    @admin.display(description="Institution categories")
    def institution_category_names(self, obj):
        categories = {link.category for link in obj.category_links.all()}
        if obj.institution_category:
            categories.add(obj.institution_category)
        labels = dict(School.INSTITUTION_CATEGORY_CHOICES)
        return ", ".join(
            labels[category]
            for category, _label in School.INSTITUTION_CATEGORY_CHOICES
            if category in categories
        ) or "Unclassified"

    def has_delete_permission(self, request, obj=None):
        user = request.user
        if manages_own_school(user):
            return False
        if getattr(user, "is_superuser", False) or getattr(user, "role", None) == User.ROLE_SUPER_ADMIN:
            return True
        return super().has_delete_permission(request, obj)

    list_filter = (
        "status",
        "verification_status",
        InstitutionCategoryFilter,
        "is_featured",
        "gender",
        "school_types",
        "boards",
        "country",
        "state",
        "city",
        ProfileGapFilter,
    )

    search_fields = (
        "school_code",
        "school_name",
        "short_name",
        "school_logo_url",
        "school_image_url",
        "slug",
        "address",
        "pincode",
        "phone",
        "email",
    )

    autocomplete_fields = (
        "country",
        "state",
        "city",
        "location",
    )
    filter_horizontal = ("boards", "school_types")

    prepopulated_fields = {
        "slug": ("school_name",),
    }

    @admin.display(description="Fee structures")
    def fee_structures_panel(self, obj):
        return render_fee_structures_panel(obj)

    @admin.display(description="Fee management")
    def school_admin_fee_workspace_link(self, obj):
        from config.admin_dashboard import _school_workspace_section_url

        return format_html(
            '<a class="button" href="{}">Manage fees in the school workspace</a>',
            _school_workspace_section_url("fees", obj),
        )

    @admin.display(description="Logo preview")
    def school_logo_preview(self, obj):
        return media_preview_html(getattr(obj, "school_logo_url", ""))

    @admin.display(description="Cover preview")
    def school_image_preview(self, obj):
        return media_preview_html(getattr(obj, "school_image_url", ""))

    readonly_fields = (
        "created_at",
        "updated_at",
        "verification_status",
        "fee_structures_panel",
        "school_logo_preview",
        "school_image_preview",
        "profile_review_status",
        "review_count_updated_by",
        "review_count_updated_at",
        "view_count_updated_by",
        "view_count_updated_at",
    )

    fieldsets = (
        (
            "Logo and cover",
            {
                "fields": (
                    "school_logo_url",
                    "school_logo_preview",
                    "school_image_url",
                    "school_image_preview",
                ),
                "description": "Paste the image address already stored for this school. Saving does not upload a new file.",
            },
        ),
        (
            "Basic information",
            {
                "fields": (
                    "school_name",
                    "short_name",
                    "school_code",
                    "slug",
                    "established_year",
                    "ownership_type",
                )
            },
        ),
        (
            "Location",
            {
                "fields": (
                    "country",
                    "state",
                    "city",
                    "location",
                    "address",
                    "pincode",
                    "lat",
                    "lng",
                )
            },
        ),
        (
            "Academics",
            {
                "fields": (
                    "boards",
                    "school_types",
                    "gender",
                )
            },
        ),
        (
            "Contact",
            {
                "fields": (
                    "phone",
                    "email",
                    "website",
                    "principal_name",
                )
            },
        ),
        (
            "Profile",
            {
                "fields": (
                    "tagline",
                    "about",
                    "student_teacher_ratio",
                    "admission_open",
                    "profile_review_status",
                ),
                "description": (
                    "Keep the public profile factual and current. Core school details "
                    "and related facilities, grades, fees, documents, and photographs "
                    "remain unchanged publicly until a Super Admin approves them."
                ),
            },
        ),
        (
            "SEO",
            {
                "fields": (
                    "seo_title",
                    "seo_description",
                ),
                "description": (
                    "Optional search title and description. The title allows up to 300 characters "
                    "and the description allows up to 10,000 characters."
                ),
            },
        ),
        (
            "Publishing",
            {
                "fields": (
                    "boarding_required",
                    "is_featured",
                    "status",
                    "verification_status",
                    "published_at",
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
                    "and never overwrite genuine approved reviews or visitor analytics."
                ),
            },
        ),
        (
            "Fees",
            {
                "fields": ("fee_structures_panel",),
                "description": (
                    "Manage academic-year fee schedules and their fee items here. "
                    "Only active, published schedules appear on the public school profile."
                ),
            },
        ),
        (
            "System Information",
            {
                "fields": (
                    "created_at",
                    "updated_at",
                )
            },
        ),
    )

    inlines = [
        SchoolInstitutionCategoryInline,
        SchoolPhotoInline,
        SchoolVideoInline,
        SchoolFacilityInline,
        SchoolGradeInline,
    ]

    list_select_related = (
        "country",
        "state",
        "city",
        "location",
    )

    def get_queryset(self, request):
        return super().get_queryset(request).prefetch_related(
            "school_types",
            "category_links",
        )

    def get_urls(self):
        custom_urls = [
            path(
                "profile-review/",
                self.admin_site.admin_view(self.profile_review_queue_view),
                name="schools_school_profile_review_queue",
            ),
            path(
                "verification-queue/",
                self.admin_site.admin_view(self.verification_queue_view),
                name="schools_school_verification_queue",
            ),
            path(
                "boardingedu-bulk-publish/",
                self.admin_site.admin_view(self.boardingedu_bulk_publish_view),
                name="schools_school_boardingedu_bulk_publish",
            ),
            path(
                "bulk-publish-unverified/",
                self.admin_site.admin_view(
                    self.bulk_publish_unverified_schools_view
                ),
                name="schools_school_bulk_publish_unverified",
            ),
        ]
        return custom_urls + super().get_urls()

    def boardingedu_bulk_publish_view(self, request):
        return self.bulk_publish_unverified_schools_view(request)

    def bulk_publish_unverified_schools_view(self, request):
        if not is_school_change_reviewer(request.user):
            return HttpResponseForbidden(
                "Bulk School verification requires Super Admin."
            )

        unverified_schools = School.objects.filter(
            verification_status="UNVERIFIED"
        )
        pending_count = unverified_schools.count()

        if request.method == "POST":
            if request.POST.get("confirm_independent_review") != "yes":
                messages.error(
                    request,
                    "Confirm that you independently reviewed all selected School records.",
                )
                return redirect("admin:schools_school_bulk_publish_unverified")

            try:
                updated_ids = self._bulk_verify_schools(
                    request.user,
                    unverified_schools,
                )
            except SchoolBulkPublishError as error:
                messages.error(request, str(error))
                return redirect("admin:schools_school_bulk_publish_unverified")

            if not updated_ids:
                messages.info(request, "No unverified Schools were found.")
                return redirect("admin:schools_school_verification_queue")

            messages.success(
                request,
                f"Verified and published {len(updated_ids)} Schools. "
                "A search-index refresh will be attempted after the database commit.",
            )
            return redirect("admin:schools_school_verification_queue")

        return render(
            request,
            "admin/schools/school/bulk_verify_boardingedu.html",
            {
                **self.admin_site.each_context(request),
                "opts": self.model._meta,
                "pending_count": pending_count,
                "verification_queue_url": reverse(
                    "admin:schools_school_verification_queue"
                ),
            },
        )

    def _bulk_verify_schools(self, actor, queryset):
        from apps.search.meilisearch import update_school_documents_safely
        from apps.search.signals import defer_school_search_indexing

        updated_ids = []
        with defer_school_search_indexing():
            with transaction.atomic():
                schools = list(
                    queryset.filter(verification_status="UNVERIFIED")
                    .select_for_update()
                    .order_by("school_name", "school_id")
                )
                if not schools:
                    return updated_ids

                school_ids = [school.pk for school in schools]
                boardingedu_school_ids = [
                    school.pk
                    for school in schools
                    if school.official_id_scheme == "BOARDINGEDU"
                    and school.institution_category == School.CATEGORY_BOARDING_SCHOOL
                ]
                source_rows = list(
                    InstitutionFactSource.objects.select_for_update().filter(
                        school_id__in=boardingedu_school_ids,
                        source_name=BOARDINGEDU_SOURCE_NAME,
                    )
                )
                evidenced_school_ids = {row.school_id for row in source_rows}
                missing = [
                    school
                    for school in schools
                    if school.pk in boardingedu_school_ids
                    and school.pk not in evidenced_school_ids
                ]
                if missing:
                    raise SchoolBulkPublishError(
                        f"{len(missing)} BoardingEdu schools have no source evidence. "
                        "Nothing was published."
                    )

                note = (
                    "Bulk verified and published by Super Admin after explicit confirmation "
                    "of independent review of all unverified School records."
                )
                for school in schools:
                    set_school_verification_status(
                        school_id=school.pk,
                        actor=actor,
                        new_status="VERIFIED",
                        note=note,
                    )
                    updated_ids.append(school.pk)

                if boardingedu_school_ids:
                    InstitutionFactSource.objects.filter(
                        school_id__in=boardingedu_school_ids,
                        source_name=BOARDINGEDU_SOURCE_NAME,
                        verification_status__in=(
                            InstitutionFactSource.STATUS_SOURCE_CAPTURED,
                            InstitutionFactSource.STATUS_AWAITING,
                        ),
                    ).update(
                        verification_status=InstitutionFactSource.STATUS_VERIFIED,
                        verified_on=timezone.localdate(),
                        verified_by=actor,
                        updated_at=timezone.now(),
                    )

                committed_ids = tuple(updated_ids)
                transaction.on_commit(
                    lambda: update_school_documents_safely(committed_ids)
                )

        return updated_ids

    def profile_review_queue_view(self, request):
        if not is_school_change_reviewer(request.user):
            return HttpResponseForbidden(
                "School content review access requires Super Admin."
            )

        if request.method == "POST":
            action = request.POST.get("action")
            change_id = request.POST.get("change_id")
            content_change_id = request.POST.get("content_change_id")
            college_change_id = request.POST.get("college_change_id")
            note = request.POST.get("review_note", "").strip()
            if action in {"send_code", "verify_code"}:
                try:
                    selected_change_id = forms.UUIDField().clean(
                        college_change_id or content_change_id or change_id
                    )
                    if college_change_id:
                        change = CollegeProfileChange.objects.select_related(
                            "submitted_by"
                        ).get(
                            pk=selected_change_id,
                            status=CollegeProfileChange.STATUS_PENDING,
                        )
                    elif content_change_id:
                        change = SchoolContentChange.objects.select_related(
                            "submitted_by"
                        ).get(
                            pk=selected_change_id,
                            status=SchoolContentChange.STATUS_PENDING,
                        )
                    else:
                        change = SchoolProfileChange.objects.select_related(
                            "submitted_by"
                        ).get(
                            pk=selected_change_id,
                            status=SchoolProfileChange.STATUS_PENDING,
                        )
                except ValidationError:
                    messages.error(request, "Choose a valid pending institution change.")
                except (
                    CollegeProfileChange.DoesNotExist,
                    SchoolContentChange.DoesNotExist,
                    SchoolProfileChange.DoesNotExist,
                ):
                    messages.error(request, "That pending change no longer exists.")
                else:
                    try:
                        if action == "send_code":
                            recipient = request_change_approval_code(
                                change,
                                client_ip=request.META.get("REMOTE_ADDR", ""),
                            )
                            messages.success(
                                request,
                                f"A verification code was sent to {recipient}.",
                            )
                        else:
                            verify_change_approval_code(
                                change,
                                request.user,
                                request.POST.get("verification_code", ""),
                            )
                            messages.success(
                                request,
                                "The institution administrator's code was verified. You can now approve this change.",
                            )
                    except OtpError as error:
                        messages.error(
                            request,
                            {
                                "email_missing": "The submitting institution administrator has no email address.",
                                "cooldown": "Wait before requesting another verification code.",
                                "rate_limited": "Too many verification codes were requested. Try again later.",
                                "otp_store_unavailable": "The verification service is unavailable. Try again later.",
                                "expired": "That code has expired. Send a new code and try again.",
                                "invalid_code": "The verification code is incorrect.",
                                "too_many_attempts": "Too many incorrect codes were entered. Send a new code later.",
                            }.get(error.code, "The verification code could not be processed."),
                        )
                    except ValueError as error:
                        messages.error(request, str(error))
                return redirect("admin:schools_school_profile_review_queue")

            if action not in {"approve", "reject"}:
                messages.error(request, "Choose whether to approve or reject this submission.")
            elif action == "reject" and not note:
                messages.error(request, "Add a reason before rejecting a submission.")
            else:
                try:
                    selected_change_id = forms.UUIDField().clean(
                        college_change_id or content_change_id or change_id
                    )
                except ValidationError:
                    messages.error(request, "Choose a valid institution submission.")
                else:
                    if college_change_id:
                        try:
                            change = CollegeProfileChange.objects.select_related(
                                "college"
                            ).get(pk=selected_change_id)
                            if (
                                action == "approve"
                                and not change.verification_verified_at
                            ):
                                messages.error(
                                    request,
                                    "Send a verification code to the college administrator and verify it before approving.",
                                )
                                return redirect("admin:schools_school_profile_review_queue")
                            change = review_college_profile_change(
                                change_id=selected_change_id,
                                reviewer=request.user,
                                approve=action == "approve",
                                note=note,
                            )
                        except CollegeProfileChange.DoesNotExist:
                            messages.error(request, "That college profile submission no longer exists.")
                        except ValueError as error:
                            messages.error(request, str(error))
                        else:
                            messages.success(
                                request,
                                f"{change.college.college_name} profile submission {change.get_status_display().lower()}.",
                            )
                            return redirect("admin:schools_school_profile_review_queue")
                    elif content_change_id:
                        try:
                            pending_change = SchoolContentChange.objects.get(
                                pk=selected_change_id
                            )
                            if (
                                action == "approve"
                                and not pending_change.verification_verified_at
                            ):
                                messages.error(
                                    request,
                                    "Send a verification code to the school administrator and verify it before approving.",
                                )
                                return redirect("admin:schools_school_profile_review_queue")
                            change = review_school_content_change(
                                change_id=selected_change_id,
                                reviewer=request.user,
                                approve=action == "approve",
                                note=note,
                            )
                        except SchoolContentChange.DoesNotExist:
                            messages.error(request, "That content submission no longer exists.")
                        except (ValueError, ValidationError) as error:
                            messages.error(request, str(error))
                        except ObjectDoesNotExist:
                            messages.error(
                                request,
                                "A referenced record no longer exists. No public changes were applied.",
                            )
                        except IntegrityError:
                            messages.error(
                                request,
                                "This submission conflicts with current school data. No public changes were applied.",
                            )
                        else:
                            messages.success(
                                request,
                                f"{change.school.school_name} {change.get_content_type_display().lower()} submission {change.get_status_display().lower()}.",
                            )
                            return redirect("admin:schools_school_profile_review_queue")
                    else:
                        try:
                            pending_change = SchoolProfileChange.objects.get(
                                pk=selected_change_id
                            )
                            if (
                                action == "approve"
                                and not pending_change.verification_verified_at
                            ):
                                messages.error(
                                    request,
                                    "Send a verification code to the school administrator and verify it before approving.",
                                )
                                return redirect("admin:schools_school_profile_review_queue")
                            change = review_school_profile_change(
                                change_id=selected_change_id,
                                reviewer=request.user,
                                approve=action == "approve",
                                note=note,
                            )
                        except SchoolProfileChange.DoesNotExist:
                            messages.error(request, "That profile submission no longer exists.")
                        except ValueError as error:
                            messages.error(request, str(error))
                        else:
                            messages.success(
                                request,
                                f"{change.school.school_name} profile submission {change.get_status_display().lower()}.",
                            )
                            return redirect("admin:schools_school_profile_review_queue")

        pending_changes = (
            SchoolProfileChange.objects.filter(status=SchoolProfileChange.STATUS_PENDING)
            .select_related("school", "submitted_by", "school__country", "school__state", "school__city")
            .order_by("submitted_at")
        )
        rows = [
            {
                "change": change,
                "fields": profile_change_rows(change),
                "school_url": reverse("admin:schools_school_change", args=[change.school_id]),
            }
            for change in pending_changes
        ]
        pending_content_changes = (
            SchoolContentChange.objects.filter(
                status=SchoolContentChange.STATUS_PENDING
            )
            .select_related("school", "submitted_by")
            .order_by("submitted_at")
        )
        content_rows = [
            {
                "change": change,
                "fields": content_change_rows(change),
                "school_url": reverse(
                    "admin:schools_school_change", args=[change.school_id]
                ),
            }
            for change in pending_content_changes
        ]
        pending_college_changes = (
            CollegeProfileChange.objects.filter(
                status=CollegeProfileChange.STATUS_PENDING
            )
            .select_related("college", "submitted_by")
            .order_by("submitted_at")
        )
        college_rows = [
            {
                "change": change,
                "fields": college_profile_change_rows(change),
                "college_url": reverse(
                    "admin:colleges_college_change", args=[change.college_id]
                ),
            }
            for change in pending_college_changes
        ]
        context = {
            **self.admin_site.each_context(request),
            "opts": self.model._meta,
            "title": "Pending institution changes",
            "pending_changes": rows,
            "pending_content_changes": content_rows,
            "pending_college_changes": college_rows,
        }
        return render(
            request,
            "admin/schools/school/profile_change_queue.html",
            context,
        )

    def verification_queue_view(self, request):
        if not is_verification_admin(request.user):
            return HttpResponseForbidden(
                "Verification access requires Staff Admin or Super Admin."
            )

        error_form = None
        if request.method == "POST":
            form = SchoolVerificationAdminForm(request.POST)
            if form.is_valid():
                try:
                    school, _ = set_school_verification_status(
                        school_id=form.cleaned_data["school_id"],
                        actor=request.user,
                        new_status=form.cleaned_data["status"],
                        note=form.cleaned_data["note"],
                    )
                except School.DoesNotExist:
                    form.add_error("school_id", "The selected school no longer exists.")
                except SchoolVerificationError as error:
                    form.add_error(error.field, str(error))
                else:
                    messages.success(
                        request,
                        f"{school.school_name} verification status was updated.",
                    )
                    return redirect("admin:schools_school_verification_queue")
            error_form = form

        pending_schools = school_verification_review_queryset().select_related(
            "city", "state"
        ).order_by("-created_at", "school_name")
        paginator = Paginator(pending_schools, 50)
        page_obj = paginator.get_page(request.GET.get("p"))
        context = {
            **self.admin_site.each_context(request),
            "opts": self.model._meta,
            "title": "Schools awaiting verification",
            "schools": page_obj.object_list,
            "page_obj": page_obj,
            "verification_statuses": School.VERIFICATION_CHOICES,
            "error_form": error_form,
            "can_bulk_verify_unverified_schools": is_school_change_reviewer(
                request.user
            ),
            "unverified_school_count": School.objects.filter(
                verification_status="UNVERIFIED"
            ).count(),
        }
        return render(
            request,
            "admin/schools/school/verification_queue.html",
            context,
        )

    @admin.display(description="Boards")
    def board_names(self, obj):
        return ", ".join(obj.boards.values_list("board_name", flat=True))

    @admin.display(description="School types")
    def school_type_names(self, obj):
        return ", ".join(obj.school_types.values_list("type_name", flat=True))

    def get_readonly_fields(self, request, obj=None):
        fields = list(super().get_readonly_fields(request, obj))
        if obj is not None:
            for name in ("school_code",):
                if name not in fields:
                    fields.append(name)
        if (
            manages_own_school(request.user)
            or (
                not getattr(request.user, "is_superuser", False)
                and getattr(request.user, "role", None) != User.ROLE_SUPER_ADMIN
            )
        ):
            for name in (
                "school_code",
                "slug",
                "status",
                "is_featured",
                "verification_status",
                "published_at",
                "boarding_required",
                "school_admin_fee_workspace_link",
                "use_manual_review_count",
                "managed_review_count",
                "use_manual_view_count",
                "managed_view_count",
                "review_count_updated_by",
                "review_count_updated_at",
                "view_count_updated_by",
                "view_count_updated_at",
            ):
                if name not in fields:
                    fields.append(name)
        return fields

    def get_prepopulated_fields(self, request, obj=None):
        if obj is not None or manages_own_school(request.user):
            return {}
        return super().get_prepopulated_fields(request, obj)

    def get_fieldsets(self, request, obj=None):
        fieldsets = super().get_fieldsets(request, obj)
        if not manages_own_school(request.user):
            return fieldsets
        school_admin_fieldsets = []
        for title, options in fieldsets:
            options = dict(options)
            if title == "Fees":
                options["fields"] = ("school_admin_fee_workspace_link",)
            school_admin_fieldsets.append((title, options))
        return school_admin_fieldsets

    @admin.display(description="Profile review")
    def profile_review_status(self, obj):
        if obj is None or obj.pk is None:
            return "Save the profile before submitting changes for review."
        latest = obj.profile_changes.order_by("-submitted_at", "-pk").first()
        if latest is None:
            return "No profile edits are awaiting review."
        if latest.status == SchoolProfileChange.STATUS_PENDING:
            return (
                f"Submitted {latest.submitted_at:%b %d, %Y at %H:%M}. "
                "The currently approved profile remains public until these edits are approved."
            )
        if latest.status == SchoolProfileChange.STATUS_REJECTED:
            return (
                f"Your last profile submission was rejected on {latest.reviewed_at:%b %d, %Y}. "
                f"Review note: {latest.review_note or 'No reason was recorded.'}"
            )
        reviewed = (
            f" on {latest.reviewed_at:%b %d, %Y}"
            if latest.reviewed_at
            else ""
        )
        return f"Your last profile submission was {latest.get_status_display().lower()}{reviewed}."

    view_on_site = True

    def has_view_on_site_permission(self, request, obj=None):
        return bool(
            obj
            and obj.status
            and obj.verification_status == "VERIFIED"
        )

    def get_view_on_site_url(self, obj):
        if obj is None or obj._state.adding:
            return None
        return public_school_url(obj)

    def save_model(self, request, obj, form, change):
        if manages_own_school(request.user):
            values = {
                field_name: form.cleaned_data[field_name]
                for field_name in form.changed_data
                if field_name in PROFILE_CHANGE_FIELDS
            }
            pending = submit_school_profile_changes(obj, request.user, values)
            if pending:
                messages.success(
                    request,
                    "Your profile edits were submitted for Super Admin approval. The approved public profile remains live.",
                )
            elif values:
                messages.info(request, "There are no profile changes awaiting review.")
            return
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
        review_changed = change and previous_review and (
            previous_review["use_manual_review_count"] != obj.use_manual_review_count
            or previous_review["managed_review_count"] != obj.managed_review_count
        )
        view_changed = change and previous_view and (
            previous_view["use_manual_view_count"] != obj.use_manual_view_count
            or previous_view["managed_view_count"] != obj.managed_view_count
        )
        if review_changed:
            obj.review_count_updated_by = request.user
            obj.review_count_updated_at = now
            obj.save(update_fields=["review_count_updated_by", "review_count_updated_at"])
            InstitutionDisplayCountAudit.objects.create(
                school=obj,
                count_type=InstitutionDisplayCountAudit.COUNT_REVIEW,
                previous_value=previous_review["managed_review_count"],
                new_value=obj.managed_review_count,
                previous_manual_enabled=previous_review["use_manual_review_count"],
                new_manual_enabled=obj.use_manual_review_count,
                updated_by=request.user,
            )
        if view_changed:
            obj.view_count_updated_by = request.user
            obj.view_count_updated_at = now
            obj.save(update_fields=["view_count_updated_by", "view_count_updated_at"])
            InstitutionDisplayCountAudit.objects.create(
                school=obj,
                count_type=InstitutionDisplayCountAudit.COUNT_VIEW,
                previous_value=previous_view["managed_view_count"],
                new_value=obj.managed_view_count,
                previous_manual_enabled=previous_view["use_manual_view_count"],
                new_manual_enabled=obj.use_manual_view_count,
                updated_by=request.user,
            )

    def save_related(self, request, form, formsets, change):
        if manages_own_school(request.user):
            for formset in formsets:
                if formset.model is SchoolVideo:
                    self.save_formset(request, form, formset, change)
            return
        super().save_related(request, form, formsets, change)

    def save_formset(self, request, form, formset, change):
        if manages_own_school(request.user):
            if formset.model is not SchoolVideo:
                return
            videos = formset.save(commit=False)
            for video in formset.deleted_objects:
                submit_school_content_change(
                    form.instance,
                    request.user,
                    SchoolContentChange.TYPE_VIDEO,
                    f"VIDEO:{video.video_id}",
                    {},
                    action=SchoolContentChange.ACTION_DELETE,
                    target_id=video.video_id,
                )
            for video in videos:
                video.school = form.instance
                submit_school_content_change(
                    form.instance,
                    request.user,
                    SchoolContentChange.TYPE_VIDEO,
                    f"VIDEO:{video.video_id}",
                    {
                        "video_url": video.video_url,
                        "thumbnail_url": video.thumbnail_url,
                        "caption": video.caption,
                        "category": video.category,
                        "sort_order": video.sort_order,
                        "status": video.status,
                    },
                    target_id=video.video_id,
                )
            return
        super().save_formset(request, form, formset, change)


class SchoolClaimDocumentInline(TabularInline):
    model = SchoolClaimDocument
    extra = 0
    can_delete = False
    fields = ("document_type", "original_name", "mime_type", "uploaded_at")
    readonly_fields = fields


class SchoolClaimAuditLogInline(TabularInline):
    model = SchoolClaimAuditLog
    extra = 0
    can_delete = False
    fields = ("actor", "action", "from_status", "to_status", "note", "created_at")
    readonly_fields = fields


@admin.register(SchoolClaimRequest)
class SchoolClaimRequestAdmin(ModelAdmin):
    change_form_template = "admin/schools/schoolclaimrequest/change_form.html"
    list_display = (
        "institution_name",
        "applicant_full_name",
        "applicant_email",
        "designation",
        "official_email",
        "mobile_number",
        "status",
        "email_verified",
        "mobile_verified",
        "document_count",
        "submitted_at",
        "reviewed_by",
    )
    list_filter = ("status", "email_verified", "mobile_verified", "submitted_at", "reviewed_at")
    search_fields = (
        "school__school_name",
        "school__school_code",
        "college__college_name",
        "college__college_code",
        "applicant_full_name",
        "applicant__username",
        "applicant__email",
        "official_email",
        "mobile_number",
        "designation",
    )
    readonly_fields = (
        "claim_id",
        "school",
        "college",
        "applicant",
        "applicant_full_name",
        "designation",
        "official_email",
        "mobile_number",
        "school_name",
        "relationship",
        "reason",
        "status",
        "email_verified",
        "mobile_verified",
        "domain_verified",
        "admin_notes",
        "requested_information",
        "applicant_message",
        "applicant_email",
        "document_count",
        "reviewed_by",
        "reviewed_at",
        "submitted_at",
        "updated_at",
    )
    inlines = (SchoolClaimDocumentInline, SchoolClaimAuditLogInline)
    action_form = SchoolClaimActionForm
    actions = (
        "mark_claims_under_review",
        "approve_claims",
        "reject_claims",
        "request_claim_information",
        "suspend_claim_ownership",
        "reinstate_claim_ownership",
        "revoke_claim_ownership",
    )

    def has_module_permission(self, request):
        return is_claim_reviewer(request.user)

    @admin.display(description="Institution")
    def institution_name(self, obj):
        return obj.institution_name

    @admin.display(description="Account email")
    def applicant_email(self, obj):
        return obj.applicant.email

    @admin.display(description="Documents")
    def document_count(self, obj):
        return obj.documents.count()

    def has_view_permission(self, request, obj=None):
        return is_claim_reviewer(request.user)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return is_claim_reviewer(request.user) and (
            getattr(request.user, "is_superuser", False)
            or getattr(request.user, "role", None) == User.ROLE_SUPER_ADMIN
        )

    def has_delete_permission(self, request, obj=None):
        return False

    def render_change_form(self, request, context, add=False, change=False, form_url="", obj=None):
        can_manage = bool(
            obj
            and (
                getattr(request.user, "is_superuser", False)
                or getattr(request.user, "role", None) == User.ROLE_SUPER_ADMIN
            )
        )
        ownership = (
            obj.ownership_assignments.filter(is_active=True).first()
            if obj
            else None
        )
        context.update(
            {
                "claim_admin_actions_available": can_manage,
                "claim_can_review": bool(
                    obj
                    and obj.status
                    in {
                        SchoolClaimRequest.STATUS_PENDING,
                        SchoolClaimRequest.STATUS_UNDER_REVIEW,
                        SchoolClaimRequest.STATUS_INFO_REQUESTED,
                    }
                ),
                "claim_has_active_ownership": ownership is not None,
                "claim_ownership_is_suspended": bool(
                    ownership and ownership.is_suspended
                ),
            }
        )
        return super().render_change_form(
            request,
            context,
            add,
            change,
            form_url,
            obj,
        )

    def changeform_view(self, request, object_id=None, form_url="", extra_context=None):
        action_name = request.POST.get("_claim_admin_action", "")
        if request.method == "POST" and action_name:
            if not self.has_change_permission(request):
                return HttpResponseForbidden("Claim management requires Super Admin.")
            obj = self.get_object(request, object_id)
            if obj is None:
                return HttpResponse(status=404)
            action_methods = {
                "under_review": self.mark_claims_under_review,
                "approve": self.approve_claims,
                "reject": self.reject_claims,
                "request_information": self.request_claim_information,
                "suspend": self.suspend_claim_ownership,
                "reinstate": self.reinstate_claim_ownership,
                "revoke": self.revoke_claim_ownership,
            }
            action = action_methods.get(action_name)
            if action is None:
                return HttpResponse(status=400)
            request.claim_action_note = request.POST.get("claim_action_note", "")
            action(request, SchoolClaimRequest.objects.filter(pk=obj.pk))
            return redirect(
                reverse("admin:schools_schoolclaimrequest_change", args=[obj.pk])
            )
        return super().changeform_view(request, object_id, form_url, extra_context)

    def get_actions(self, request):
        actions = super().get_actions(request)
        is_super_admin = (
            getattr(request.user, "is_superuser", False)
            or getattr(request.user, "role", None) == User.ROLE_SUPER_ADMIN
        )
        if not is_super_admin:
            for action_name in (
                "mark_claims_under_review",
                "approve_claims",
                "reject_claims",
                "request_claim_information",
                "suspend_claim_ownership",
                "reinstate_claim_ownership",
                "revoke_claim_ownership",
            ):
                actions.pop(action_name, None)
        return actions

    def report_email_delivery(self, request, delivery, recipient):
        if not delivery or delivery.status != EmailDelivery.Status.ACCEPTED:
            error_code = delivery.error_code if delivery else "delivery_not_recorded"
            self.message_user(
                request,
                (
                    f"The claim action was saved, but its email to {recipient} was not "
                    f"accepted by the provider ({error_code}). Check Notifications > Email deliveries "
                    "and the configured email provider."
                ),
                level=messages.ERROR,
            )
            return
        self.message_user(
            request,
            f"Email to {recipient} was accepted by the provider.",
            level=messages.INFO,
        )

    def report_claim_email(self, request, claim, delivery):
        self.report_email_delivery(
            request,
            delivery,
            claim.applicant.email or claim.official_email,
        )

    @admin.action(description="Mark selected claims under review")
    def mark_claims_under_review(self, request, queryset):
        updated = 0
        for claim in queryset.select_related("applicant", "school", "college"):
            with transaction.atomic():
                claim = SchoolClaimRequest.objects.select_for_update().get(pk=claim.pk)
                if claim.status not in {
                    SchoolClaimRequest.STATUS_PENDING,
                    SchoolClaimRequest.STATUS_UNDER_REVIEW,
                    SchoolClaimRequest.STATUS_INFO_REQUESTED,
                }:
                    continue
                from_status = claim.status
                claim.status = SchoolClaimRequest.STATUS_UNDER_REVIEW
                claim.reviewed_by = request.user
                claim.reviewed_at = timezone.now()
                claim.save(update_fields=["status", "reviewed_by", "reviewed_at", "updated_at"])
                SchoolClaimAuditLog.objects.create(
                    claim=claim,
                    actor=request.user,
                    action="UNDER_REVIEW",
                    from_status=from_status,
                    to_status=claim.status,
                    note=_claim_action_note(request),
                )
            updated += 1
            delivery = _notify_school_claim_applicant(
                claim,
                f"Your claim for {claim.institution_name} is under review",
                "school_claim_under_review",
                "Institution claim under review",
                f"AdmissionTeam is reviewing your claim for {claim.institution_name}.",
            )
            self.report_claim_email(request, claim, delivery)
        self.message_user(request, f"{updated} claim request(s) marked under review.")

    @admin.action(description="Approve selected claim requests")
    def approve_claims(self, request, queryset):
        approved = 0
        skipped = 0
        for claim in queryset.select_related("school", "college", "applicant"):
            with transaction.atomic():
                institution_type = claim.institution_type
                institution = (
                    School.objects.select_for_update().get(pk=claim.school_id)
                    if claim.school_id
                    else College.objects.select_for_update().get(pk=claim.college_id)
                )
                claim = SchoolClaimRequest.objects.select_for_update().get(pk=claim.pk)
                if claim.status not in {
                    SchoolClaimRequest.STATUS_PENDING,
                    SchoolClaimRequest.STATUS_UNDER_REVIEW,
                    SchoolClaimRequest.STATUS_INFO_REQUESTED,
                }:
                    skipped += 1
                    continue
                if SchoolClaimRequest.objects.filter(
                    **({"school": institution} if claim.school_id else {"college": institution}),
                    status__in=[
                        SchoolClaimRequest.STATUS_PENDING,
                        SchoolClaimRequest.STATUS_UNDER_REVIEW,
                        SchoolClaimRequest.STATUS_INFO_REQUESTED,
                    ],
                ).exclude(pk=claim.pk).exists():
                    skipped += 1
                    continue
                ownership, _ = SchoolOwnership.objects.select_for_update().get_or_create(
                    **({"school": institution} if claim.school_id else {"college": institution}),
                    defaults={
                        "owner": claim.applicant,
                        "claim": claim,
                        "approved_by": request.user,
                        "is_active": False,
                    },
                )
                if ownership.is_active:
                    skipped += 1
                    continue
                if not ownership.is_active:
                    ownership.owner = claim.applicant
                    ownership.claim = claim
                    ownership.approved_by = request.user
                    ownership.approved_at = timezone.now()
                    ownership.revoked_at = None
                    ownership.revoked_by = None
                    ownership.is_active = True
                    ownership.suspended_by = None
                    ownership.suspended_at = None
                    ownership.suspension_reason = ""
                    ownership.suspended_account_was_active = True
                    ownership.reinstated_by = None
                    ownership.reinstated_at = None
                    ownership.save()

                profile, _ = SchoolAdminProfile.objects.get_or_create(
                    user=claim.applicant,
                    defaults={
                        "school": claim.school,
                        "college": claim.college,
                        "designation": claim.designation,
                    },
                )
                profile.school = claim.school
                profile.college = claim.college
                profile.designation = claim.designation
                profile.save(update_fields=["school", "college", "designation"])

                claim.applicant.role = User.ROLE_SCHOOL_ADMIN
                claim.applicant.save(update_fields=["role"])
                from_status = claim.status
                claim.status = SchoolClaimRequest.STATUS_APPROVED
                claim.reviewed_by = request.user
                claim.reviewed_at = timezone.now()
                claim.save(update_fields=["status", "reviewed_by", "reviewed_at", "updated_at"])
                institution.verification_status = "VERIFIED"
                institution.save(update_fields=["verification_status"])
                SchoolClaimAuditLog.objects.create(
                    claim=claim,
                    actor=request.user,
                    action="APPROVED",
                    from_status=from_status,
                    to_status=claim.status,
                    note="Approved from Django Admin.",
                )
                approved += 1
            delivery = _notify_school_claim_applicant(
                claim,
                f"Your claim for {claim.institution_name} was approved",
                "school_claim_approved",
                "Institution claim approved",
                f"You now have School Admin access for {claim.institution_name}.",
            )
            self.report_claim_email(request, claim, delivery)
        self.message_user(request, f"{approved} claim request(s) approved; {skipped} skipped.")

    @admin.action(description="Reject selected claim requests")
    def reject_claims(self, request, queryset):
        reason = _claim_action_note(request)
        if not reason:
            self.message_user(
                request,
                "Enter a reason before rejecting claim requests.",
                level=messages.ERROR,
            )
            return
        rejected = 0
        for claim in queryset.select_related("school", "college", "applicant"):
            with transaction.atomic():
                institution = (
                    School.objects.select_for_update().get(pk=claim.school_id)
                    if claim.school_id
                    else College.objects.select_for_update().get(pk=claim.college_id)
                )
                claim = SchoolClaimRequest.objects.select_for_update().get(pk=claim.pk)
                if claim.status not in {
                    SchoolClaimRequest.STATUS_PENDING,
                    SchoolClaimRequest.STATUS_UNDER_REVIEW,
                    SchoolClaimRequest.STATUS_INFO_REQUESTED,
                }:
                    continue
                from_status = claim.status
                claim.status = SchoolClaimRequest.STATUS_REJECTED
                claim.admin_notes = reason
                claim.applicant_message = reason
                claim.reviewed_by = request.user
                claim.reviewed_at = timezone.now()
                claim.save(update_fields=["status", "admin_notes", "applicant_message", "reviewed_by", "reviewed_at", "updated_at"])
                SchoolClaimAuditLog.objects.create(
                    claim=claim,
                    actor=request.user,
                    action="REJECTED",
                    from_status=from_status,
                    to_status=claim.status,
                    note=reason,
                )
            rejected += 1
            delivery = _notify_school_claim_applicant(
                claim,
                f"Your claim for {claim.institution_name} was rejected",
                "school_claim_rejected",
                "School claim rejected",
                claim.applicant_message,
            )
            self.report_claim_email(request, claim, delivery)
        self.message_user(request, f"{rejected} claim request(s) rejected.")

    @admin.action(description="Request additional information")
    def request_claim_information(self, request, queryset):
        reason = _claim_action_note(request)
        if not reason:
            self.message_user(
                request,
                "Enter the information required before requesting an update.",
                level=messages.ERROR,
            )
            return
        updated = 0
        for claim in queryset.select_related("school", "college", "applicant"):
            with transaction.atomic():
                institution = (
                    School.objects.select_for_update().get(pk=claim.school_id)
                    if claim.school_id
                    else College.objects.select_for_update().get(pk=claim.college_id)
                )
                claim = SchoolClaimRequest.objects.select_for_update().get(pk=claim.pk)
                if claim.status not in {
                    SchoolClaimRequest.STATUS_PENDING,
                    SchoolClaimRequest.STATUS_UNDER_REVIEW,
                    SchoolClaimRequest.STATUS_INFO_REQUESTED,
                }:
                    continue
                from_status = claim.status
                claim.status = SchoolClaimRequest.STATUS_INFO_REQUESTED
                claim.requested_information = reason
                claim.applicant_message = claim.requested_information
                claim.reviewed_by = request.user
                claim.reviewed_at = timezone.now()
                claim.save(update_fields=["status", "requested_information", "applicant_message", "reviewed_by", "reviewed_at", "updated_at"])
                SchoolClaimAuditLog.objects.create(
                    claim=claim,
                    actor=request.user,
                    action="INFO_REQUESTED",
                    from_status=from_status,
                    to_status=claim.status,
                    note=claim.requested_information,
                )
            updated += 1
            delivery = _notify_school_claim_applicant(
                claim,
                f"Additional information requested for {claim.institution_name}",
                "school_claim_info_requested",
                "Additional information requested",
                claim.requested_information,
            )
            self.report_claim_email(request, claim, delivery)
        self.message_user(request, f"Additional information requested for {updated} claim request(s).")

    @admin.action(description="Suspend selected school administrator access")
    def suspend_claim_ownership(self, request, queryset):
        reason = _claim_action_note(request)
        if not reason:
            self.message_user(
                request,
                "Enter a suspension reason before suspending administrator access.",
                level=messages.ERROR,
            )
            return
        from .ownership import suspend_school_ownership

        suspended = 0
        skipped = 0
        for claim in queryset.select_related("applicant", "school", "college"):
            ownership = SchoolOwnership.objects.filter(claim=claim, is_active=True).first()
            if ownership is None:
                skipped += 1
                continue
            started_at = timezone.now()
            try:
                suspend_school_ownership(
                    ownership_id=ownership.pk,
                    actor=request.user,
                    reason=reason,
                )
            except ValidationError as exc:
                skipped += 1
                self.message_user(
                    request,
                    f"{claim.institution_name}: {exc}",
                    level=messages.ERROR,
                )
                continue
            suspended += 1
            delivery = EmailDelivery.objects.filter(
                recipient=ownership.owner.email,
                notification_type="school_admin_access_suspended",
                created_at__gte=started_at,
            ).order_by("-created_at").first()
            self.report_email_delivery(request, delivery, ownership.owner.email)
        self.message_user(
            request,
            f"{suspended} administrator access record(s) suspended; {skipped} skipped.",
        )

    @admin.action(description="Reinstate selected school administrator access")
    def reinstate_claim_ownership(self, request, queryset):
        note = _claim_action_note(request)
        from .ownership import reinstate_school_ownership

        reinstated = 0
        skipped = 0
        for claim in queryset.select_related("applicant", "school", "college"):
            ownership = SchoolOwnership.objects.filter(claim=claim, is_active=True).first()
            if ownership is None:
                skipped += 1
                continue
            started_at = timezone.now()
            try:
                reinstate_school_ownership(
                    ownership_id=ownership.pk,
                    actor=request.user,
                    note=note,
                )
            except ValidationError as exc:
                skipped += 1
                self.message_user(
                    request,
                    f"{claim.institution_name}: {exc}",
                    level=messages.ERROR,
                )
                continue
            reinstated += 1
            delivery = EmailDelivery.objects.filter(
                recipient=ownership.owner.email,
                notification_type="school_admin_access_reinstated",
                created_at__gte=started_at,
            ).order_by("-created_at").first()
            self.report_email_delivery(request, delivery, ownership.owner.email)
        self.message_user(
            request,
            f"{reinstated} administrator access record(s) reinstated; {skipped} skipped.",
        )

    @admin.action(description="Revoke ownership for selected claims")
    def revoke_claim_ownership(self, request, queryset):
        note = _claim_action_note(request)
        revoked = 0
        for claim in queryset.select_related("school", "college", "applicant"):
            with transaction.atomic():
                institution = (
                    School.objects.select_for_update().get(pk=claim.school_id)
                    if claim.school_id
                    else College.objects.select_for_update().get(pk=claim.college_id)
                )
                claim = SchoolClaimRequest.objects.select_for_update().get(pk=claim.pk)
                if claim.status != SchoolClaimRequest.STATUS_APPROVED:
                    continue
                ownership = SchoolOwnership.objects.select_for_update().filter(
                    **({"school": institution} if claim.school_id else {"college": institution}),
                    is_active=True,
                ).first()
                if not ownership or ownership.owner_id != claim.applicant_id or ownership.claim_id != claim.pk:
                    continue
                was_suspended = ownership.is_suspended
                ownership.is_active = False
                ownership.revoked_at = timezone.now()
                ownership.revoked_by = request.user
                ownership.save(update_fields=["is_active", "revoked_at", "revoked_by"])
                if claim.applicant.role == User.ROLE_SCHOOL_ADMIN:
                    claim.applicant.role = User.ROLE_PARENT
                    update_fields = ["role", "updated_at"]
                    if was_suspended and ownership.suspended_account_was_active:
                        claim.applicant.is_active = True
                        update_fields.append("is_active")
                    claim.applicant.save(update_fields=update_fields)
                elif was_suspended and ownership.suspended_account_was_active:
                    claim.applicant.is_active = True
                    claim.applicant.save(update_fields=["is_active", "updated_at"])
                profile = SchoolAdminProfile.objects.filter(
                    user=claim.applicant,
                    school=claim.school,
                    college=claim.college,
                ).first()
                if profile:
                    profile.delete()
                institution.verification_status = "UNVERIFIED"
                institution.save(update_fields=["verification_status"])
                from_status = claim.status
                claim.status = SchoolClaimRequest.STATUS_REVOKED
                claim.applicant_message = "Ownership and School Admin access were revoked."
                claim.save(update_fields=["status", "applicant_message", "updated_at"])
                SchoolClaimAuditLog.objects.create(
                    claim=claim,
                    actor=request.user,
                    action="OWNERSHIP_REVOKED",
                    from_status=from_status,
                    to_status=claim.status,
                    note=note or "Ownership revoked from Django Admin.",
                )
                revoked += 1
            delivery = _notify_school_claim_applicant(
                claim,
                f"Ownership revoked for {claim.institution_name}",
                "school_ownership_revoked",
                "School ownership revoked",
                note or claim.applicant_message,
            )
            self.report_claim_email(request, claim, delivery)
        self.message_user(request, f"Ownership revoked for {revoked} claim request(s).")


@admin.register(SchoolClaimDocument)
class SchoolClaimDocumentAdmin(ModelAdmin):
    list_display = ("claim", "document_type", "original_name", "mime_type", "uploaded_at")
    list_filter = ("document_type", "uploaded_at")
    search_fields = ("claim__school__school_name", "original_name")
    readonly_fields = ("document_id", "claim", "document_type", "file", "original_name", "mime_type", "uploaded_at")

    def has_module_permission(self, request):
        return is_claim_reviewer(request.user)

    def has_view_permission(self, request, obj=None):
        return is_claim_reviewer(request.user)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(SchoolClaimVerification)
class SchoolClaimVerificationAdmin(ModelAdmin):
    list_display = ("claim", "method", "verified", "reference", "verified_at", "created_at")
    list_filter = ("method", "verified", "created_at")
    readonly_fields = ("verification_id", "claim", "method", "verified", "reference", "verified_at", "created_at")

    def has_module_permission(self, request):
        return is_claim_reviewer(request.user)

    def has_view_permission(self, request, obj=None):
        return is_claim_reviewer(request.user)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(SchoolOwnership)
class SchoolOwnershipAdmin(ModelAdmin):
    list_display = (
        "school", "owner", "is_active", "suspended_at",
        "approved_by", "approved_at", "revoked_at",
    )
    list_filter = ("is_active", "suspended_at", "approved_at", "revoked_at")
    search_fields = ("school__school_name", "owner__username", "owner__email")
    readonly_fields = (
        "ownership_id", "school", "owner", "claim", "is_active",
        "approved_by", "approved_at", "revoked_at", "revoked_by",
        "suspended_by", "suspended_at", "suspension_reason",
        "suspended_account_was_active", "reinstated_by", "reinstated_at",
    )

    def has_module_permission(self, request):
        return is_claim_reviewer(request.user)

    def has_view_permission(self, request, obj=None):
        return is_claim_reviewer(request.user)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(SchoolClaimAuditLog)
class SchoolClaimAuditLogAdmin(ModelAdmin):
    list_display = ("claim", "actor", "action", "from_status", "to_status", "created_at")
    list_filter = ("action", "created_at")
    search_fields = ("claim__school__school_name", "actor__username", "note")
    readonly_fields = (
        "audit_id", "claim", "actor", "action", "from_status",
        "to_status", "note", "created_at",
    )

    def has_module_permission(self, request):
        return is_claim_reviewer(request.user)

    def has_view_permission(self, request, obj=None):
        return is_claim_reviewer(request.user)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(SchoolVerificationEvent)
class SchoolVerificationEventAdmin(ModelAdmin):
    list_display = (
        "school",
        "previous_status",
        "new_status",
        "actor",
        "created_at",
    )
    list_filter = ("previous_status", "new_status", "created_at")
    search_fields = ("school__school_name", "school__school_code", "actor__username", "note")
    readonly_fields = (
        "event_id",
        "school",
        "previous_status",
        "new_status",
        "note",
        "actor",
        "created_at",
    )

    def has_module_permission(self, request):
        return is_verification_admin(request.user)

    def has_view_permission(self, request, obj=None):
        return is_verification_admin(request.user)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(SchoolFacility)
class SchoolFacilityAdmin(AssignedSchoolAdminMixin, ModelAdmin):
    school_admin_can_add = False
    school_admin_can_change = False
    school_admin_can_delete = False

    list_display = (
        "school",
        "facility",
        "available",
        "quantity_or_capacity",
        "created_at",
    )

    list_filter = (
        "available",
    )

    search_fields = (
        "school__school_name",
        "school__school_code",
        "facility__facility_name",
        "facility__facility_code",
    )

    autocomplete_fields = (
        "school",
        "facility",
    )

    def changelist_view(self, request, extra_context=None):
        from config.admin_dashboard import _school_workspace_section_url

        school_id = assigned_school_id(request.user)
        if school_id is not None:
            return redirect(_school_workspace_section_url(
                "facilities",
                School.objects.filter(pk=school_id).first(),
                campus="ACADEMIC",
            ))
        return redirect(_school_workspace_section_url("facilities"))


@admin.register(SchoolGrade)
class SchoolGradeAdmin(AssignedSchoolAdminMixin, ModelAdmin):
    school_admin_can_add = False
    school_admin_can_change = False
    school_admin_can_delete = False

    list_display = (
        "school",
        "grade",
        "seats_available",
        "entry_age_min",
        "entry_age_max",
        "is_active",
    )

    list_filter = (
        "is_active",
        "grade",
    )

    search_fields = (
        "school__school_name",
        "school__school_code",
        "grade__grade_name",
        "grade__grade_code",
    )

    autocomplete_fields = (
        "school",
        "grade",
    )

    list_select_related = ("school", "grade")

    def changelist_view(self, request, extra_context=None):
        from config.admin_dashboard import _school_workspace_section_url

        school_id = assigned_school_id(request.user)
        if school_id is not None:
            return redirect(_school_workspace_section_url(
                "grades",
                School.objects.filter(pk=school_id).first(),
                grade_group="EARLY",
            ))
        return redirect(_school_workspace_section_url("grades"))


@admin.register(SchoolEngagement)
class SchoolEngagementAdmin(ModelAdmin):
    list_display = ("school", "event_type", "occurred_at", "suspicious")
    list_filter = ("event_type", "suspicious", "occurred_at")
    date_hierarchy = "occurred_at"
    search_fields = ("school__school_name", "school__school_code")
    list_select_related = ("school",)
    fields = (
        "event_id",
        "school",
        "event_type",
        "dedupe_bucket",
        "occurred_at",
        "suspicious",
    )
    readonly_fields = fields

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(InstitutionDisplayCountAudit)
class InstitutionDisplayCountAuditAdmin(ModelAdmin):
    list_display = (
        "institution",
        "count_type",
        "previous_value",
        "new_value",
        "previous_manual_enabled",
        "new_manual_enabled",
        "updated_by",
        "created_at",
    )
    list_filter = ("count_type", "new_manual_enabled", "created_at")
    search_fields = (
        "school__school_name",
        "school__school_code",
        "college__college_name",
        "college__college_code",
        "updated_by__username",
    )
    readonly_fields = tuple(field.name for field in InstitutionDisplayCountAudit._meta.fields)

    @admin.display(description="Institution")
    def institution(self, obj):
        return obj.school or obj.college

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def has_change_permission(self, request, obj=None):
        return False


@admin.register(SchoolPopularity)
class SchoolPopularityAdmin(ModelAdmin):
    list_display = (
        "school",
        "popularity_score",
        "unique_school_views",
        "unique_listing_clicks",
        "unique_comparisons",
        "unique_shortlists",
        "unique_enquiries",
        "calculated_at",
    )
    list_filter = ("calculated_at", "window_start")
    date_hierarchy = "calculated_at"
    search_fields = ("school__school_name", "school__school_code")
    list_select_related = ("school",)
    actions = ("recalculate_rankings",)
    readonly_fields = tuple(field.name for field in SchoolPopularity._meta.fields)

    @admin.action(description="Recalculate popularity rankings")
    def recalculate_rankings(self, request, queryset):
        from .tasks import refresh_school_popularity

        refresh_school_popularity.delay()
        self.message_user(
            request,
            "Popularity rankings have been queued for recalculation.",
            messages.SUCCESS,
        )

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(SchoolEngagementWeight)
class SchoolEngagementWeightAdmin(ModelAdmin):
    list_display = ("event_type", "weight", "enabled")
    list_editable = ("weight", "enabled")
    ordering = ("event_type",)


@admin.register(SchoolPopularityConfig)
class SchoolPopularityConfigAdmin(ModelAdmin):
    list_display = (
        "rolling_window_days",
        "half_life_days",
        "quality_weight",
        "review_saturation_count",
    )
    fields = (
        "rolling_window_days",
        "half_life_days",
        "quality_weight",
        "review_saturation_count",
    )

    def has_add_permission(self, request):
        return not SchoolPopularityConfig.objects.exists()

    def has_delete_permission(self, request, obj=None):
        return False


def _is_platform_promotion_admin(user, permission=None):
    if not getattr(user, "is_authenticated", False):
        return False
    if (
        getattr(user, "is_superuser", False)
        or getattr(user, "role", None) == User.ROLE_SUPER_ADMIN
    ):
        return True
    if getattr(user, "role", None) != User.ROLE_STAFF_ADMIN:
        return False

    if permission:
        return user.has_perm(f"schools.{permission}_featuredpromotion")
    return any(
        user.has_perm(f"schools.{action}_featuredpromotion")
        for action in ("view", "add", "change", "delete")
    )


class FeaturedPromotionAdminForm(forms.ModelForm):
    banner_upload = forms.ImageField(
        required=False,
        help_text=(
            "Upload a promotional image. It is resized to at most 1600px, "
            "saved as WebP, watermarked, and stored in Cloudflare R2. "
            "Leave this empty to keep or paste an existing image address."
        ),
    )

    class Meta:
        model = FeaturedPromotion
        fields = "__all__"

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.optimized_banner: bytes | None = None

    def clean_banner_upload(self):
        upload = self.cleaned_data.get("banner_upload")
        if not upload:
            return upload

        from .images import optimize_school_image

        try:
            upload.seek(0)
            self.optimized_banner = optimize_school_image(
                upload.read(),
                add_watermark=True,
            )
        except ValidationError as error:
            raise forms.ValidationError(error.messages) from error
        finally:
            upload.seek(0)
        return upload

    def clean(self):
        cleaned_data = super().clean()
        upload = cleaned_data.get("banner_upload")
        starts_on = cleaned_data.get("starts_on")
        ends_on = cleaned_data.get("ends_on")
        if (
            self.errors
            or not upload
            or self.optimized_banner is None
            or (starts_on and ends_on and ends_on < starts_on)
        ):
            return cleaned_data

        from uuid import uuid4

        try:
            stored_name = default_storage.save(
                f"schools/promos/{uuid4().hex}.webp",
                ContentFile(self.optimized_banner),
            )
            cleaned_data["banner_url"] = default_storage.url(stored_name)
        except (
            BotoCoreError,
            ClientError,
            OSError,
            SuspiciousFileOperation,
            ValueError,
        ):
            logger.exception("Could not store a featured promotion banner")
            self.add_error(
                "banner_upload",
                "The banner was processed but could not be saved to Cloudflare R2. "
                "Check the configuration and confirm the token has Object Read & "
                "Write permission for the configured bucket.",
            )
        return cleaned_data


@admin.register(FeaturedPromotion)
class FeaturedPromotionAdmin(ModelAdmin):
    form = FeaturedPromotionAdminForm
    autocomplete_fields = ("school",)
    list_select_related = ("school", "school__city")
    list_display = (
        "school",
        "label",
        "priority",
        "is_active",
        "starts_on",
        "ends_on",
        "updated_at",
    )
    list_filter = ("label", "is_active")
    search_fields = ("school__school_name", "school__school_code", "description")
    ordering = ("-priority", "school__school_name")
    readonly_fields = ("created_at", "updated_at", "banner_preview")
    fieldsets = (
        (
            None,
            {
                "fields": (
                    "school",
                    "label",
                    "heading",
                    "description",
                    "highlights",
                    "banner_upload",
                    "banner_url",
                    "banner_preview",
                )
            },
        ),
        (
            "Schedule",
            {
                "fields": (
                    "is_active",
                    "priority",
                    "starts_on",
                    "ends_on",
                    "created_at",
                    "updated_at",
                )
            },
        ),
    )

    def has_module_permission(self, request):
        return _is_platform_promotion_admin(request.user)

    def has_view_permission(self, request, obj=None):
        return (
            _is_platform_promotion_admin(request.user, "view")
            or _is_platform_promotion_admin(request.user, "change")
        )

    def has_add_permission(self, request):
        return _is_platform_promotion_admin(request.user, "add")

    def has_change_permission(self, request, obj=None):
        return _is_platform_promotion_admin(request.user, "change")

    def has_delete_permission(self, request, obj=None):
        return _is_platform_promotion_admin(request.user, "delete")

    @admin.display(description="Banner preview")
    def banner_preview(self, obj):
        if obj is None or obj.pk is None:
            return "Save the promotion to preview its school and banner."
        location = ", ".join(
            value
            for value in (
                getattr(obj.school.city, "city_name", ""),
                getattr(obj.school.state, "state_name", ""),
            )
            if value
        ) or "Location not set"
        highlights = [
            item.strip()
            for item in (obj.highlights or "").splitlines()
            if item.strip()
        ][:4]
        highlight_list = format_html_join(
            "",
            "<li>{}</li>",
            ((item,) for item in highlights),
        )
        return format_html(
            '<div style="max-width:520px"><strong>{}</strong><p>{} · {}</p>'
            '<p>{}</p><ul>{}</ul>{}</div>',
            obj.heading or obj.school.school_name,
            location,
            obj.get_label_display(),
            obj.description or "No promotional description",
            highlight_list,
            media_preview_html(obj.banner_url),
        )


@admin.register(InstitutionFactSource)
class InstitutionFactSourceAdmin(ModelAdmin):
    list_display = ("school", "fact_scope", "fact_key", "source_name", "collected_on", "verification_status")
    list_filter = ("fact_scope", "verification_status")
    search_fields = ("school__school_name", "fact_key", "source_name", "source_url", "import_key")
    autocomplete_fields = ["school", "verified_by"]

    @admin.action(description="Export selected import evidence as CSV")
    def export_fact_sources(self, request, queryset):
        import csv

        response = HttpResponse(content_type="text/csv")
        response["Content-Disposition"] = 'attachment; filename="institution-fact-sources.csv"'
        writer = csv.writer(response)
        writer.writerow([
            "school",
            "fact_scope",
            "fact_key",
            "source_name",
            "source_url",
            "collected_on",
            "verification_status",
            "verification_notes",
            "import_key",
        ])
        for record in queryset.select_related("school").iterator():
            writer.writerow([
                record.school.school_name,
                record.fact_scope,
                record.fact_key,
                record.source_name,
                record.source_url,
                record.collected_on,
                record.verification_status,
                record.verification_notes,
                record.import_key,
            ])
        return response

    actions = ("export_fact_sources",)


@admin.register(BoardingSchoolProfile)
class BoardingSchoolProfileAdmin(ModelAdmin):
    list_display = ("school", "boarding_pattern", "hostel_available", "meals_provided")
    search_fields = ("school__school_name", "school__school_code")
    autocomplete_fields = ["school", "fact_source"]
