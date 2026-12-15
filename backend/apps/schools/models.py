import uuid
from django.core.exceptions import ValidationError
from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Q
from django.utils.text import slugify
from django.utils import timezone
from rest_framework.exceptions import ValidationError as RestValidationError
from apps.geography.models import Country, State, City, Location
from apps.contact_validation import normalize_phone_number
from apps.provenance import SourceEvidence
from apps.admissions.storage import private_application_storage


def normalized_institution_name(value):
    import re

    text = re.sub(r"[^a-z0-9]+", " ", (value or "").lower())
    parts = [part for part in text.split() if part not in {"the", "of", "and"}]
    return " ".join(parts)[:255]


def website_host(value):
    from urllib.parse import urlparse

    raw = (value or "").strip()
    if not raw:
        return ""
    parsed = urlparse(raw if "://" in raw else f"https://{raw}")
    return (parsed.hostname or "").lower()[:255]

# ---------- MASTER DATA (matches your 3rd diagram GREEN section: MASTER DATA) ----------
class Board(models.Model):
    board_id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    board_code = models.CharField(max_length=10, unique=True, null=False)  # CBSE, IB, ICSE
    board_name = models.CharField(max_length=100, null=False)
    slug = models.SlugField(max_length=100, unique=True, null=False)
    status = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    class Meta:
        db_table = 'boards'
        ordering = ['board_name']
        verbose_name = "Board"
        verbose_name_plural = "Boards"
    def save(self, *args, **kwargs):
        if not self.slug: self.slug = slugify(self.board_name)
        super().save(*args, **kwargs)
    def __str__(self): return self.board_name

class SchoolType(models.Model):
    """Canonical school types are Day, Day Boarding, and Boarding."""
    school_type_id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    type_code = models.CharField(max_length=20, unique=True, null=False)  # DAY, DAY-BOARDING, FULL-BOARDING
    type_name = models.CharField(max_length=50, unique=True, null=False)
    slug = models.SlugField(max_length=50, unique=True, null=False)
    status = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    class Meta:
        db_table = 'school_types'
        verbose_name = "School Type"
        verbose_name_plural = "School Types"
    def save(self, *args, **kwargs):
        if not self.slug: self.slug = slugify(self.type_name)
        super().save(*args, **kwargs)
    def __str__(self): return self.type_name

class Grade(models.Model):
    grade_id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    grade_code = models.CharField(max_length=10, unique=True, null=False)  # G1, G12, LKG
    grade_name = models.CharField(max_length=20, unique=True, null=False)
    sort_order = models.PositiveSmallIntegerField(unique=True, null=False)
    status = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    class Meta:
        db_table = 'grades'
        ordering = ['sort_order']
        verbose_name = "Grade"
        verbose_name_plural = "Grades"
    def __str__(self): return self.grade_name

class Facility(models.Model):
    facility_id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    facility_code = models.CharField(max_length=20, unique=True, null=False)
    category = models.CharField(max_length=50, null=False)  # ACADEMIC, SPORTS, ACCOMMODATION, DINING, HEALTH, SAFETY, TRANSPORT, TECHNOLOGY
    facility_name = models.CharField(max_length=100, null=False)
    slug = models.SlugField(max_length=100, unique=True, null=False)
    icon_url = models.CharField(max_length=255, blank=True)
    description = models.TextField(blank=True)
    status = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    class Meta:
        db_table = 'facilities'
        ordering = ['category', 'facility_name']
        verbose_name = "Facility"
        verbose_name_plural = "Facilities"
    def save(self, *args, **kwargs):
        if not self.slug: self.slug = slugify(self.facility_name)
        super().save(*args, **kwargs)
    def __str__(self): return f"{self.category}: {self.facility_name}"


class SchoolFAQ(models.Model):
    """Staff-managed FAQs shared by school and college directory surfaces."""

    CATEGORY_CHOICES = [
        ("GENERAL", "General Information"),
        ("FINDING", "Finding and Comparing Institutions"),
        ("ADMISSIONS", "Admissions"),
        ("COLLEGE_ADMISSIONS", "College Admissions"),
        ("FEES", "Fees and Payments"),
        ("BOARDING", "Boarding and Hostel Facilities"),
        ("COURSES", "College Courses and Programs"),
        ("PARENT_ACCOUNTS", "Parent Dashboard and Accounts"),
        ("SCHOOL_PROFILES", "School Admin and School Profiles"),
        ("COLLEGE_PROFILES", "College Admin and Profiles"),
        ("PRIVACY", "Privacy, Security and Documents"),
    ]
    PAGE_SCOPE_CHOICES = [
        ("ALL", "All directory pages"),
        ("HOME", "Home page"),
        ("LISTING", "Directory listings"),
        ("PROFILE", "Institution profiles"),
    ]
    INSTITUTION_TYPE_CHOICES = [
        ("ALL", "All institutions"),
        ("SCHOOL", "Schools"),
        ("COLLEGE", "Colleges"),
    ]
    COLLEGE_CATEGORY_CHOICES = [
        ("ENGINEERING", "Engineering colleges"),
        ("MANAGEMENT", "Management colleges"),
    ]

    faq_id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    question = models.CharField(max_length=300)
    answer = models.TextField()
    category = models.CharField(
        max_length=20,
        choices=CATEGORY_CHOICES,
        default="GENERAL",
        db_index=True,
    )
    page_scope = models.CharField(
        max_length=10,
        choices=PAGE_SCOPE_CHOICES,
        default="ALL",
        db_index=True,
    )
    institution_type = models.CharField(
        max_length=8,
        choices=INSTITUTION_TYPE_CHOICES,
        default="SCHOOL",
        db_index=True,
    )
    college_category = models.CharField(
        max_length=12,
        choices=COLLEGE_CATEGORY_CHOICES,
        blank=True,
        default="",
    )
    country = models.ForeignKey(
        Country, on_delete=models.SET_NULL, null=True, blank=True, related_name="school_faqs"
    )
    state = models.ForeignKey(
        State, on_delete=models.SET_NULL, null=True, blank=True, related_name="school_faqs"
    )
    city = models.ForeignKey(
        City, on_delete=models.SET_NULL, null=True, blank=True, related_name="school_faqs"
    )
    location = models.ForeignKey(
        Location, on_delete=models.SET_NULL, null=True, blank=True, related_name="school_faqs"
    )
    board = models.ForeignKey(
        "Board", on_delete=models.SET_NULL, null=True, blank=True, related_name="school_faqs"
    )
    school_type = models.ForeignKey(
        "SchoolType", on_delete=models.SET_NULL, null=True, blank=True, related_name="school_faqs"
    )
    sort_order = models.PositiveSmallIntegerField(default=0)
    status = models.BooleanField(default=False, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "school_directory_faqs"
        ordering = ["sort_order", "question"]
        verbose_name = "Directory FAQ"
        verbose_name_plural = "Directory FAQs"

    def __str__(self):
        return self.question


# ---------- SCHOOLS — CENTRAL ENTITY (matches your 2nd diagram DARK GREEN box) ----------
class School(models.Model):
    CATEGORY_BOARDING_SCHOOL = 'BOARDING_SCHOOL'
    CATEGORY_MANAGEMENT_COLLEGE = 'MANAGEMENT_COLLEGE'
    CATEGORY_ENGINEERING_COLLEGE = 'ENGINEERING_COLLEGE'
    INSTITUTION_CATEGORY_CHOICES = [
        (CATEGORY_BOARDING_SCHOOL, 'Boarding School'),
        (CATEGORY_MANAGEMENT_COLLEGE, 'Management College'),
        (CATEGORY_ENGINEERING_COLLEGE, 'Engineering College'),
    ]

    GENDER_CHOICES = [('COED', 'Co-Ed'), ('BOYS', 'Boys Only'), ('GIRLS', 'Girls Only')]
    OWNERSHIP_GOVERNMENT = 'GOVERNMENT'
    OWNERSHIP_GOVERNMENT_AIDED = 'GOVERNMENT_AIDED'
    OWNERSHIP_PRIVATE = 'PRIVATE'
    OWNERSHIP_CENTRAL_GOVERNMENT = 'CENTRAL_GOVERNMENT'
    OWNERSHIP_LOCAL_BODY = 'LOCAL_BODY'
    OWNERSHIP_CHOICES = [
        (OWNERSHIP_GOVERNMENT, 'Government'),
        (OWNERSHIP_GOVERNMENT_AIDED, 'Government Aided'),
        (OWNERSHIP_PRIVATE, 'Private'),
        (OWNERSHIP_CENTRAL_GOVERNMENT, 'Central Government'),
        (OWNERSHIP_LOCAL_BODY, 'Local Body'),
    ]
    VERIFICATION_CHOICES = [('UNVERIFIED', 'Unverified'), ('PENDING', 'Pending Verification'), ('VERIFIED', 'Verified')]

    school_id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    institution_category = models.CharField(
        max_length=30,
        choices=INSTITUTION_CATEGORY_CHOICES,
        null=True,
        blank=True,
        db_index=True,
        help_text="Platform category. Leave empty when it is not known. Do not assume a boarding school.",
    )
    school_code = models.CharField(max_length=64, unique=True, null=False)  # SCH001 / MIGRATE-FULL-BOARDING
    school_name = models.CharField(max_length=255, null=False)
    short_name = models.CharField(max_length=50, blank=True)
    school_logo_url = models.URLField(max_length=500, blank=True)
    school_image_url = models.URLField(max_length=500, blank=True)
    slug = models.SlugField(max_length=300, unique=True, null=False)
    seo_title = models.CharField(max_length=300, blank=True)
    seo_description = models.TextField(max_length=10000, blank=True)

    # YOUR 4-LEVEL GEOGRAPHY FK CHAIN (matches ER diagram arrows)
    country = models.ForeignKey(Country, on_delete=models.RESTRICT, related_name='schools', db_column='country_id', null=False)
    state = models.ForeignKey(State, on_delete=models.RESTRICT, related_name='schools', db_column='state_id', null=False)
    city = models.ForeignKey(City, on_delete=models.RESTRICT, related_name='schools', db_column='city_id', null=False)
    location = models.ForeignKey(Location, on_delete=models.RESTRICT, related_name='schools', db_column='location_id', null=True, blank=True)

    # MASTER DATA
    boards = models.ManyToManyField(Board, related_name='schools')
    school_types = models.ManyToManyField(SchoolType, related_name='schools')

    # SCHOOL ATTRIBUTES
    gender = models.CharField(max_length=10, choices=GENDER_CHOICES, default='COED', null=False)
    ownership_type = models.CharField(
        max_length=24,
        choices=OWNERSHIP_CHOICES,
        blank=True,
        help_text="Set only when ownership is verified. Leave blank when it is unknown.",
    )
    established_year = models.PositiveSmallIntegerField(null=True, blank=True)
    student_teacher_ratio = models.PositiveSmallIntegerField(
        verbose_name="Students per teacher",
        null=True,
        blank=True,
        validators=[MinValueValidator(1)],
        help_text="Enter students per teacher; the public profile displays this as N:1.",
    )
    pincode = models.CharField(max_length=20, blank=True)
    address = models.CharField(max_length=500, null=False)
    lat = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    lng = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    phone = models.CharField(max_length=50, blank=True)
    email = models.EmailField(blank=True)
    website = models.URLField(max_length=500, blank=True)
    principal_name = models.CharField(max_length=100, blank=True)
    tagline = models.CharField(
        max_length=200,
        blank=True,
        help_text="One-line summary shown on the public school profile.",
    )
    about = models.TextField(
        blank=True,
        help_text="School-written overview used on the public profile and in search snippets.",
    )
    admission_open = models.BooleanField(
        null=True,
        blank=True,
        default=None,
        help_text="Whether the institution is accepting enquiries. Empty means unknown, not closed.",
    )

    # ENTERPRISE FIELDS
    boarding_required = models.BooleanField(default=False, null=False)
    is_featured = models.BooleanField(default=False, db_index=True)
    use_manual_review_count = models.BooleanField(
        default=False,
        help_text="When enabled, the public review count uses the managed value below.",
    )
    managed_review_count = models.PositiveIntegerField(
        default=0,
        help_text="Promotional display review count. This never changes approved review records.",
    )
    use_manual_view_count = models.BooleanField(
        default=False,
        help_text="When enabled, the public view count uses the managed value below.",
    )
    managed_view_count = models.PositiveIntegerField(
        default=0,
        help_text="Promotional display view count. This never changes visitor analytics.",
    )
    review_count_updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )
    review_count_updated_at = models.DateTimeField(null=True, blank=True)
    view_count_updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )
    view_count_updated_at = models.DateTimeField(null=True, blank=True)
    status = models.BooleanField(default=True, null=False)
    verification_status = models.CharField(max_length=20, choices=VERIFICATION_CHOICES, default='UNVERIFIED', null=False)
    normalized_name = models.CharField(
        max_length=255,
        blank=True,
        db_index=True,
        help_text="Lower-case name used only to detect duplicates. Maintained on save.",
    )
    website_host = models.CharField(
        max_length=255,
        blank=True,
        db_index=True,
        help_text="Website hostname used only to detect duplicates. Maintained on save.",
    )
    official_id_scheme = models.CharField(
        max_length=20,
        blank=True,
        help_text="Identifier scheme, such as AICTE, AISHE, CBSE, or CISCE.",
    )
    official_id = models.CharField(
        max_length=64,
        blank=True,
        help_text="Official identifier from the named scheme. Blank when the source has none.",
    )
    published_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'schools'
        ordering = ['school_name']
        verbose_name = "School"
        verbose_name_plural = "Schools"
        indexes = [
            models.Index(fields=['country', 'state', 'city', 'status']),
            models.Index(fields=['city', 'location', 'status', 'verification_status']),
            models.Index(fields=['institution_category', 'status']),
            models.Index(
                fields=["institution_category", "city", "normalized_name"],
                name="school_dup_name_idx",
            ),
            models.Index(
                fields=["official_id_scheme", "official_id"],
                name="school_official_id_idx",
            ),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["official_id_scheme", "official_id"],
                condition=~Q(official_id=""),
                name="uq_school_official_identifier",
            ),
        ]

    def clean(self):
        super().clean()
        phone = (self.phone or "").strip()
        if phone:
            try:
                normalize_phone_number(phone)
            except RestValidationError:
                raise ValidationError({
                    "phone": "Enter a country code followed by exactly 10 phone number digits.",
                })

    def save(self, *args, **kwargs):
        from .slug_utils import seo_slug
        from .utils import next_school_code, unique_school_slug
        import re

        if not self.school_code:
            self.school_code = next_school_code()

        self.normalized_name = normalized_institution_name(self.school_name)
        self.website_host = website_host(self.website)
        update_fields = kwargs.get("update_fields")
        if update_fields is not None:
            kwargs["update_fields"] = set(update_fields) | {"normalized_name", "website_host"}

        normalized = seo_slug(self.slug) if self.slug else ""
        uuid_like = bool(re.fullmatch(
            r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}",
            (self.slug or ""),
            flags=re.I,
        ))
        if not normalized or uuid_like:
            self.slug = unique_school_slug(self.school_name, self.school_id if self.pk else None)
        elif normalized != self.slug:
            self.slug = unique_school_slug(self.slug, self.school_id if self.pk else None)
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.school_code} - {self.school_name}"

    @property
    def actual_review_count(self):
        from apps.reviews.models import Review
        return Review.objects.filter(school_id=self.pk, status=Review.STATUS_APPROVED).count()

    @property
    def actual_average_rating(self):
        from apps.reviews.models import Review
        value = Review.objects.filter(
            school_id=self.pk,
            status=Review.STATUS_APPROVED,
        ).aggregate(value=models.Avg("rating"))["value"]
        return round(float(value), 2) if value is not None else None

    @property
    def actual_view_count(self):
        return SchoolEngagement.objects.filter(
            school_id=self.pk,
            event_type=SchoolEngagement.EVENT_SCHOOL_VIEW,
        ).values("identity_hash").distinct().count()

    @property
    def display_review_count(self):
        return self.managed_review_count if self.use_manual_review_count else self.actual_review_count

    @property
    def display_view_count(self):
        return self.managed_view_count if self.use_manual_view_count else self.actual_view_count

    @property
    def manual_review_count_enabled(self):
        return self.use_manual_review_count

    @property
    def manual_view_count_enabled(self):
        return self.use_manual_view_count


class SchoolInstitutionCategory(models.Model):
    school = models.ForeignKey(
        School,
        on_delete=models.CASCADE,
        related_name="category_links",
    )
    category = models.CharField(max_length=30, choices=School.INSTITUTION_CATEGORY_CHOICES)

    class Meta:
        db_table = "school_institution_categories"
        constraints = [
            models.UniqueConstraint(
                fields=["school", "category"],
                name="uq_school_institution_category",
            ),
        ]
        ordering = ["category"]


class FeaturedPromotion(models.Model):
    """Platform-wide promotional placement for one published school.

    School administrators do not own this record. Public pages show it only
    while it is active and inside the optional date window.
    """

    LABEL_FEATURED = "FEATURED"
    LABEL_SPONSORED = "SPONSORED"
    LABEL_CHOICES = [
        (LABEL_FEATURED, "Featured"),
        (LABEL_SPONSORED, "Sponsored"),
    ]

    promotion_id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    school = models.OneToOneField(
        School,
        on_delete=models.CASCADE,
        related_name="featured_promotion",
        db_column="school_id",
    )
    heading = models.CharField(max_length=120, blank=True)
    banner_url = models.URLField(
        max_length=500,
        blank=True,
        help_text="Promotional image. Leave blank to use the school's cover image.",
    )
    description = models.CharField(
        max_length=280,
        blank=True,
        help_text="Short line shown on the homepage and listing banners.",
    )
    highlights = models.TextField(
        blank=True,
        help_text="One facility or highlight per line. Up to four are shown.",
    )
    label = models.CharField(max_length=20, choices=LABEL_CHOICES, default=LABEL_FEATURED)
    priority = models.PositiveIntegerField(
        default=0,
        db_index=True,
        help_text="Higher numbers are shown first.",
    )
    is_active = models.BooleanField(default=True, db_index=True)
    starts_on = models.DateField(null=True, blank=True)
    ends_on = models.DateField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "featured_promotions"
        ordering = ["-priority", "school__school_name"]
        verbose_name = "Featured promotion"
        verbose_name_plural = "Featured promotions"

    def clean(self):
        from django.core.exceptions import ValidationError

        if self.starts_on and self.ends_on and self.ends_on < self.starts_on:
            raise ValidationError({"ends_on": "The end date must be on or after the start date."})

    def is_publicly_active(self, today=None):
        from django.utils import timezone

        if not self.is_active:
            return False
        today = today or timezone.localdate()
        if self.starts_on and self.starts_on > today:
            return False
        if self.ends_on and self.ends_on < today:
            return False
        return True

    def sync_school_featured_flag(self):
        School.objects.filter(pk=self.school_id).update(is_featured=self.is_publicly_active())

    def save(self, *args, **kwargs):
        self.clean()
        super().save(*args, **kwargs)
        self.sync_school_featured_flag()

    def delete(self, *args, **kwargs):
        school_id = self.school_id
        result = super().delete(*args, **kwargs)
        School.objects.filter(pk=school_id).update(is_featured=False)
        return result

    def __str__(self):
        return f"{self.get_label_display()} · {self.school}"


class SchoolVerificationEvent(models.Model):
    event_id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    school = models.ForeignKey(
        School,
        on_delete=models.PROTECT,
        related_name="verification_events",
        db_column="school_id",
    )
    previous_status = models.CharField(max_length=20, choices=School.VERIFICATION_CHOICES)
    new_status = models.CharField(max_length=20, choices=School.VERIFICATION_CHOICES)
    note = models.TextField(max_length=1000)
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="school_verification_events",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "school_verification_events"
        ordering = ["-created_at"]
        indexes = [
            models.Index(
                fields=["school", "created_at"],
                name="sch_ver_ev_sch_created_idx",
            )
        ]

    def __str__(self):
        return f"{self.school.school_name}: {self.previous_status} to {self.new_status}"


class SchoolProfileChange(models.Model):
    STATUS_PENDING = "PENDING"
    STATUS_APPROVED = "APPROVED"
    STATUS_REJECTED = "REJECTED"
    STATUS_SUPERSEDED = "SUPERSEDED"
    STATUS_WITHDRAWN = "WITHDRAWN"
    STATUS_CHOICES = [
        (STATUS_PENDING, "Pending review"),
        (STATUS_APPROVED, "Approved"),
        (STATUS_REJECTED, "Rejected"),
        (STATUS_SUPERSEDED, "Replaced by a newer submission"),
        (STATUS_WITHDRAWN, "Withdrawn"),
    ]

    change_id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    school = models.ForeignKey(
        School,
        on_delete=models.CASCADE,
        related_name="profile_changes",
        db_column="school_id",
    )
    changes = models.JSONField()
    status = models.CharField(
        max_length=12,
        choices=STATUS_CHOICES,
        default=STATUS_PENDING,
        db_index=True,
    )
    submitted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="submitted_school_profile_changes",
    )
    submitted_at = models.DateTimeField(auto_now_add=True)
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="reviewed_school_profile_changes",
    )
    verification_verified_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )
    verification_verified_at = models.DateTimeField(null=True, blank=True)
    reviewed_at = models.DateTimeField(null=True, blank=True)
    review_note = models.TextField(blank=True, max_length=1000)

    class Meta:
        db_table = "school_profile_changes"
        ordering = ["-submitted_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["school"],
                condition=Q(status="PENDING"),
                name="uq_school_profile_pending_change",
            ),
        ]
        indexes = [
            models.Index(
                fields=["status", "submitted_at"],
                name="school_prof_status_sub_idx",
            ),
        ]

    def __str__(self):
        return f"{self.school.school_name}: {self.get_status_display()}"


class SchoolContentChange(models.Model):
    TYPE_FACILITY = "FACILITY"
    TYPE_GRADE = "GRADE"
    TYPE_PHOTO = "PHOTO"
    TYPE_RESOURCE = "RESOURCE"
    TYPE_VIDEO = "VIDEO"
    TYPE_FEE_ITEM = "FEE_ITEM"
    TYPE_FEE_STRUCTURE = "FEE_STRUCTURE"
    CONTENT_TYPE_CHOICES = [
        (TYPE_FACILITY, "Facility"),
        (TYPE_GRADE, "Grade"),
        (TYPE_PHOTO, "Photograph"),
        (TYPE_RESOURCE, "Admission resource"),
        (TYPE_VIDEO, "Video"),
        (TYPE_FEE_ITEM, "Fee item"),
        (TYPE_FEE_STRUCTURE, "Fee structure"),
    ]

    ACTION_UPSERT = "UPSERT"
    ACTION_DELETE = "DELETE"
    ACTION_PUBLISH = "PUBLISH"
    ACTION_CHOICES = [
        (ACTION_UPSERT, "Add or update"),
        (ACTION_DELETE, "Remove"),
        (ACTION_PUBLISH, "Publish or unpublish"),
    ]

    STATUS_PENDING = "PENDING"
    STATUS_APPROVED = "APPROVED"
    STATUS_REJECTED = "REJECTED"
    STATUS_CHOICES = [
        (STATUS_PENDING, "Pending review"),
        (STATUS_APPROVED, "Approved"),
        (STATUS_REJECTED, "Rejected"),
    ]

    change_id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    school = models.ForeignKey(
        School,
        on_delete=models.CASCADE,
        related_name="content_changes",
    )
    change_key = models.CharField(max_length=180)
    content_type = models.CharField(max_length=20, choices=CONTENT_TYPE_CHOICES)
    action = models.CharField(max_length=10, choices=ACTION_CHOICES)
    target_id = models.UUIDField(null=True, blank=True)
    payload = models.JSONField(default=dict, blank=True)
    status = models.CharField(
        max_length=10,
        choices=STATUS_CHOICES,
        default=STATUS_PENDING,
        db_index=True,
    )
    submitted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="submitted_school_content_changes",
    )
    submitted_at = models.DateTimeField(auto_now_add=True)
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="reviewed_school_content_changes",
    )
    verification_verified_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )
    verification_verified_at = models.DateTimeField(null=True, blank=True)
    reviewed_at = models.DateTimeField(null=True, blank=True)
    review_note = models.TextField(blank=True, max_length=1000)

    class Meta:
        db_table = "school_content_changes"
        ordering = ["submitted_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["school", "change_key"],
                condition=Q(status="PENDING"),
                name="uq_school_content_pending_change",
            ),
        ]
        indexes = [
            models.Index(
                fields=["status", "submitted_at"],
                name="school_cont_status_sub_idx",
            ),
        ]

    def __str__(self):
        return f"{self.school.school_name}: {self.get_content_type_display()} pending review"


class SchoolPhoto(models.Model):
    CATEGORY_CHOICES = [
        ("CAMPUS", "Campus"),
        ("CLASSROOM", "Classroom"),
        ("SPORTS", "Sports"),
        ("LIBRARY", "Library"),
        ("HOSTEL", "Hostel"),
        ("OTHER", "Other"),
    ]

    photo_id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    school = models.ForeignKey(
        School,
        on_delete=models.CASCADE,
        related_name="photos",
        db_column="school_id",
    )
    photo_url = models.URLField(
        max_length=500,
        help_text="Paste a publicly accessible image URL.",
    )
    caption = models.CharField(max_length=200, blank=True)
    alt_text = models.CharField(max_length=250, blank=True)
    source_url = models.URLField(max_length=500, blank=True)
    collected_on = models.DateField(null=True, blank=True)
    rights_note = models.TextField(
        blank=True,
        help_text="Permission or licence that allows this photograph to be published.",
    )
    category = models.CharField(
        max_length=20,
        choices=CATEGORY_CHOICES,
        default="CAMPUS",
    )
    sort_order = models.PositiveSmallIntegerField(default=0)
    status = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "school_photos"
        ordering = ["sort_order", "created_at"]
        indexes = [models.Index(fields=["school", "status", "sort_order"])]

    def __str__(self):
        return self.caption or f"Photo for {self.school.school_name}"


class SchoolAdmissionResource(models.Model):
    RESOURCE_BROCHURE = "BROCHURE"
    RESOURCE_REQUIRED_DOCUMENT = "REQUIRED_DOCUMENT"
    RESOURCE_TYPE_CHOICES = [
        (RESOURCE_BROCHURE, "School brochure"),
        (RESOURCE_REQUIRED_DOCUMENT, "Required admission document"),
    ]

    resource_id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    school = models.ForeignKey(
        School,
        on_delete=models.CASCADE,
        related_name="admission_resources",
        db_column="school_id",
    )
    resource_type = models.CharField(max_length=32, choices=RESOURCE_TYPE_CHOICES)
    title = models.CharField(max_length=180)
    description = models.CharField(max_length=500, blank=True)
    document_url = models.URLField(max_length=1000, blank=True)
    sort_order = models.PositiveSmallIntegerField(default=0)
    status = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "school_admission_resources"
        ordering = ["resource_type", "sort_order", "created_at"]
        indexes = [models.Index(fields=["school", "resource_type", "status"])]

    def __str__(self):
        return f"{self.title} — {self.school.school_name}"


class SchoolVideo(models.Model):
    CATEGORY_CHOICES = [
        ("CAMPUS", "Campus"),
        ("CLASSROOM", "Classroom"),
        ("SPORTS", "Sports"),
        ("LIBRARY", "Library"),
        ("HOSTEL", "Hostel"),
        ("OTHER", "Other"),
    ]

    video_id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    school = models.ForeignKey(
        School,
        on_delete=models.CASCADE,
        related_name="videos",
        db_column="school_id",
    )
    video_url = models.URLField(
        max_length=500,
        help_text="Paste a public YouTube link or direct MP4/WebM/OGG URL.",
    )
    thumbnail_url = models.URLField(
        max_length=500,
        blank=True,
        help_text="Optional publicly accessible video thumbnail image URL.",
    )
    caption = models.CharField(max_length=200, blank=True)
    category = models.CharField(
        max_length=20,
        choices=CATEGORY_CHOICES,
        default="CAMPUS",
    )
    sort_order = models.PositiveSmallIntegerField(default=0)
    status = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "school_videos"
        ordering = ["sort_order", "created_at"]
        indexes = [models.Index(fields=["school", "status", "sort_order"])]

    def __str__(self):
        return self.caption or f"Video for {self.school.school_name}"


# ---------- M2M JUNCTION: SCHOOL ↔ FACILITIES (matches ER diagram 1 SCHOOL_FACILITIES) ----------
class SchoolFacility(models.Model):
    school_facility_id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    school = models.ForeignKey(School, on_delete=models.CASCADE, related_name='school_facilities', db_column='school_id', null=False)
    facility = models.ForeignKey(Facility, on_delete=models.RESTRICT, related_name='school_facilities', db_column='facility_id', null=False)
    available = models.BooleanField(default=True, null=False)
    quantity_or_capacity = models.PositiveIntegerField(null=True, blank=True, help_text="E.g., no. of computers, bed capacity")
    description = models.CharField(max_length=500, blank=True, help_text="Notes, e.g., Olympic size pool")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'school_facilities'
        verbose_name = "School Facility"
        verbose_name_plural = "School Facilities"
        constraints = [
            models.UniqueConstraint(fields=['school', 'facility'], name='uq_school_facility'),
        ]

    def __str__(self):
        return f"{self.school.short_name or self.school.school_code} + {self.facility.facility_name}"

# ---------- M2M JUNCTION: SCHOOL ↔ GRADES OFFERED (missing ERD link) ----------
class SchoolGrade(models.Model):
    """
    Which grades a school actually offers for enrolment.
    Grade is master data; this table scopes it to a specific school with
    real-world capacity fields.
    """
    school_grade_id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    school = models.ForeignKey(
        School,
        on_delete=models.CASCADE,
        related_name='school_grades',
        db_column='school_id',
        null=False,
    )
    grade = models.ForeignKey(
        Grade,
        on_delete=models.RESTRICT,
        related_name='school_grades',
        db_column='grade_id',
        null=False,
    )
    seats_available = models.PositiveIntegerField(
        null=True,
        blank=True,
        help_text="Available seats for current / next intake",
    )
    entry_age_min = models.PositiveSmallIntegerField(
        null=True,
        blank=True,
        help_text="Minimum age at admission (years)",
    )
    entry_age_max = models.PositiveSmallIntegerField(
        null=True,
        blank=True,
        help_text="Maximum age at admission (years)",
    )
    is_active = models.BooleanField(
        default=True,
        null=False,
        db_index=True,
        help_text="School currently accepting applications for this grade",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'school_grades'
        verbose_name = "School Grade Offered"
        verbose_name_plural = "School Grades Offered"
        ordering = ['grade__sort_order']
        constraints = [
            models.UniqueConstraint(fields=['school', 'grade'], name='uq_school_grade'),
        ]

    def clean(self):
        super().clean()
        if (
            self.entry_age_min is not None
            and self.entry_age_max is not None
            and self.entry_age_min > self.entry_age_max
        ):
            raise ValidationError({
                "entry_age_max": "Maximum admission age must be greater than or equal to minimum admission age.",
            })
        indexes = [
            models.Index(fields=['school', 'grade', 'is_active']),
        ]

    def __str__(self):
        return f"{self.school.short_name or self.school.school_code} offers {self.grade.grade_name}"


class InstitutionDisplayCountAudit(models.Model):
    COUNT_REVIEW = "REVIEW"
    COUNT_VIEW = "VIEW"
    COUNT_CHOICES = [
        (COUNT_REVIEW, "Review count"),
        (COUNT_VIEW, "View count"),
    ]

    audit_id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    school = models.ForeignKey(
        "School",
        on_delete=models.CASCADE,
        related_name="display_count_audits",
        null=True,
        blank=True,
    )
    college = models.ForeignKey(
        "colleges.College",
        on_delete=models.CASCADE,
        related_name="display_count_audits",
        null=True,
        blank=True,
    )
    count_type = models.CharField(max_length=10, choices=COUNT_CHOICES)
    previous_value = models.PositiveIntegerField(default=0)
    new_value = models.PositiveIntegerField(default=0)
    previous_manual_enabled = models.BooleanField(default=False)
    new_manual_enabled = models.BooleanField(default=False)
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )
    note = models.CharField(max_length=500, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "institution_display_count_audits"
        ordering = ["-created_at"]
        constraints = [
            models.CheckConstraint(
                condition=(
                    models.Q(school__isnull=False, college__isnull=True)
                    | models.Q(school__isnull=True, college__isnull=False)
                ),
                name="ck_display_audit_one_institution",
            ),
        ]

    def __str__(self):
        institution = self.school or self.college
        return f"{institution} · {self.get_count_type_display()} · {self.previous_value}->{self.new_value}"


class SchoolEngagement(models.Model):
    EVENT_SCHOOL_VIEW = "SCHOOL_VIEW"
    EVENT_LISTING_CLICK = "LISTING_CLICK"
    EVENT_COMPARE_ADD = "COMPARE_ADD"
    EVENT_SHORTLIST_ADD = "SHORTLIST_ADD"
    EVENT_ENQUIRY_SUBMIT = "ENQUIRY_SUBMIT"
    EVENT_CHOICES = [
        (EVENT_SCHOOL_VIEW, "School detail view"),
        (EVENT_LISTING_CLICK, "Listing card click"),
        (EVENT_COMPARE_ADD, "Added to comparison"),
        (EVENT_SHORTLIST_ADD, "Added to shortlist"),
        (EVENT_ENQUIRY_SUBMIT, "Admission enquiry"),
    ]

    event_id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    school = models.ForeignKey(
        School,
        on_delete=models.CASCADE,
        related_name="engagement_events",
        db_column="school_id",
    )
    event_type = models.CharField(max_length=24, choices=EVENT_CHOICES)
    identity_hash = models.CharField(max_length=64)
    session_hash = models.CharField(max_length=64, blank=True, null=True)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        related_name="school_engagement_events",
        blank=True,
        null=True,
    )
    dedupe_bucket = models.DateField(
        help_text="UTC date; at most one event per visitor, school, and event type per day.",
    )
    occurred_at = models.DateTimeField(default=timezone.now)
    suspicious = models.BooleanField(default=False)

    class Meta:
        db_table = "school_engagement_events"
        ordering = ["-occurred_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["school", "event_type", "identity_hash", "dedupe_bucket"],
                name="sch_eng_event_dedupe_uniq",
            )
        ]
        indexes = [
            models.Index(
                fields=["school", "event_type", "occurred_at"],
                name="sch_eng_school_type_time_idx",
            ),
            models.Index(
                fields=["event_type", "occurred_at"],
                name="sch_eng_type_time_idx",
            ),
            models.Index(
                fields=["identity_hash", "occurred_at"],
                name="sch_eng_identity_time_idx",
            ),
            models.Index(
                fields=["occurred_at"],
                name="sch_eng_time_idx",
            ),
        ]

    def __str__(self):
        return f"{self.school.school_name} · {self.get_event_type_display()}"


class SchoolEngagementWeight(models.Model):
    event_type = models.CharField(
        max_length=24,
        choices=SchoolEngagement.EVENT_CHOICES,
        unique=True,
    )
    weight = models.DecimalField(
        max_digits=6,
        decimal_places=3,
        default=1,
        validators=[MinValueValidator(0), MaxValueValidator(100)],
        help_text="Contribution to the weighted engagement score.",
    )
    enabled = models.BooleanField(default=True)

    class Meta:
        db_table = "school_engagement_weights"
        ordering = ["event_type"]

    def __str__(self):
        return f"{self.get_event_type_display()} · {self.weight}"


class SchoolPopularityConfig(models.Model):
    config_id = models.PositiveSmallIntegerField(primary_key=True, default=1, editable=False)
    rolling_window_days = models.PositiveSmallIntegerField(
        default=30,
        validators=[MinValueValidator(1), MaxValueValidator(365)],
        help_text="Only events within this rolling window contribute to rankings.",
    )
    half_life_days = models.PositiveSmallIntegerField(
        default=14,
        validators=[MinValueValidator(1), MaxValueValidator(365)],
        help_text="Engagement score halves after this many days.",
    )
    quality_weight = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=1,
        validators=[MinValueValidator(0), MaxValueValidator(1)],
        help_text="Maximum additional score from verified reviews (capped at 1).",
    )
    review_saturation_count = models.PositiveSmallIntegerField(
        default=5,
        validators=[MinValueValidator(1), MaxValueValidator(100)],
    )

    class Meta:
        db_table = "school_popularity_config"
        verbose_name = "School popularity settings"
        verbose_name_plural = "School popularity settings"

    def __str__(self):
        return "School popularity settings"


class SchoolPopularity(models.Model):
    school = models.OneToOneField(
        School,
        primary_key=True,
        on_delete=models.CASCADE,
        related_name="popularity",
        db_column="school_id",
    )
    popularity_score = models.DecimalField(max_digits=14, decimal_places=4, default=0, db_index=True)
    unique_school_views = models.PositiveIntegerField(default=0)
    unique_listing_clicks = models.PositiveIntegerField(default=0)
    unique_comparisons = models.PositiveIntegerField(default=0)
    unique_shortlists = models.PositiveIntegerField(default=0)
    unique_enquiries = models.PositiveIntegerField(default=0)
    engagement_score = models.DecimalField(max_digits=14, decimal_places=4, default=0)
    quality_score = models.DecimalField(max_digits=8, decimal_places=4, default=0)
    window_start = models.DateTimeField()
    calculated_at = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = "school_popularity"
        ordering = ["-popularity_score", "-unique_school_views", "school__school_name"]

    def __str__(self):
        return f"{self.school.school_name} · {self.popularity_score}"


class InstitutionFactSource(models.Model):
    """Evidence for one institution fact or fact group.

    Public pages may show the fact only when this row exists and the institution
    itself is verified. A missing value stays blank.
    """

    SCOPE_INSTITUTION = "INSTITUTION"
    SCOPE_COLLEGE_DETAIL = "COLLEGE_DETAIL"
    SCOPE_PROGRAM = "PROGRAM"
    SCOPE_SPECIALIZATION = "SPECIALIZATION"
    SCOPE_EXAM = "EXAM"
    SCOPE_ACCREDITATION = "ACCREDITATION"
    SCOPE_BOARDING_PROFILE = "BOARDING_PROFILE"
    SCOPE_PLACEMENT = "PLACEMENT"
    SCOPE_CUTOFF = "CUTOFF"
    SCOPE_FEE = "FEE"
    SCOPE_PHOTO = "PHOTO"
    SCOPE_CHOICES = [
        (SCOPE_INSTITUTION, "Institution"),
        (SCOPE_COLLEGE_DETAIL, "College detail"),
        (SCOPE_PROGRAM, "Programme"),
        (SCOPE_SPECIALIZATION, "Specialization"),
        (SCOPE_EXAM, "Entrance examination"),
        (SCOPE_ACCREDITATION, "Accreditation or approval"),
        (SCOPE_BOARDING_PROFILE, "Boarding profile"),
        (SCOPE_PLACEMENT, "Placement"),
        (SCOPE_CUTOFF, "Cutoff"),
        (SCOPE_FEE, "Fee"),
        (SCOPE_PHOTO, "Photograph"),
    ]

    STATUS_SOURCE_CAPTURED = "SOURCE_CAPTURED"
    STATUS_AWAITING = "AWAITING_VERIFICATION"
    STATUS_VERIFIED = "VERIFIED"
    STATUS_CHOICES = [
        (STATUS_SOURCE_CAPTURED, "Source captured"),
        (STATUS_AWAITING, "Awaiting verification"),
        (STATUS_VERIFIED, "Verified"),
    ]

    source_id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    school = models.ForeignKey(
        School,
        on_delete=models.CASCADE,
        related_name="fact_sources",
        db_column="school_id",
    )
    fact_scope = models.CharField(max_length=32, choices=SCOPE_CHOICES)
    fact_key = models.CharField(
        max_length=80,
        help_text="Field or fact group this evidence supports, such as address or annual_tuition_fee.",
    )
    related_id = models.UUIDField(
        null=True,
        blank=True,
        help_text="Primary key of the related programme, placement, photo, or other fact row.",
    )
    source_name = models.CharField(max_length=160)
    source_url = models.URLField(max_length=500)
    collected_on = models.DateField()
    academic_year_label = models.CharField(
        max_length=20,
        blank=True,
        help_text="Academic or graduating year label from the source, such as 2024-25.",
    )
    verification_status = models.CharField(
        max_length=24,
        choices=STATUS_CHOICES,
        default=STATUS_SOURCE_CAPTURED,
    )
    verification_notes = models.TextField(blank=True)
    verified_on = models.DateField(null=True, blank=True)
    verified_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="verified_institution_facts",
    )
    import_key = models.CharField(
        max_length=120,
        blank=True,
        help_text="Stable key so a later import updates this evidence instead of inserting another row.",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "institution_fact_sources"
        ordering = ["school", "fact_scope", "fact_key"]
        verbose_name = "Institution fact source"
        verbose_name_plural = "Institution fact sources"
        constraints = [
            models.UniqueConstraint(
                fields=["school", "import_key"],
                condition=~Q(import_key=""),
                name="uq_fact_source_import_key",
            ),
        ]
        indexes = [
            models.Index(fields=["school", "fact_scope", "fact_key"], name="fact_source_scope_idx"),
            models.Index(fields=["related_id"], name="fact_source_related_idx"),
        ]

    def __str__(self):
        return f"{self.school.school_name}: {self.fact_scope} {self.fact_key}"


class BoardingSchoolProfile(SourceEvidence):
    """Hostel, meals, and safety facts for a boarding school.

    Every factual field is empty until a source states it.
    """

    PATTERN_FULL = "FULL"
    PATTERN_WEEKLY = "WEEKLY"
    PATTERN_DAY = "DAY_BOARDING"
    PATTERN_CHOICES = [
        (PATTERN_FULL, "Full boarding"),
        (PATTERN_WEEKLY, "Weekly boarding"),
        (PATTERN_DAY, "Day boarding"),
    ]

    school = models.OneToOneField(
        School,
        primary_key=True,
        on_delete=models.CASCADE,
        related_name="boarding_profile",
        db_column="school_id",
    )
    boarding_pattern = models.CharField(max_length=20, choices=PATTERN_CHOICES, blank=True)
    hostel_available = models.BooleanField(null=True, blank=True, default=None)
    hostel_capacity = models.PositiveIntegerField(null=True, blank=True)
    accommodation_notes = models.TextField(blank=True)
    meals_provided = models.BooleanField(null=True, blank=True, default=None)
    meals_notes = models.TextField(blank=True)
    medical_support_available = models.BooleanField(null=True, blank=True, default=None)
    safety_notes = models.TextField(blank=True)
    fact_source = models.ForeignKey(
        InstitutionFactSource,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="boarding_profiles",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "boarding_school_profiles"
        verbose_name = "Boarding school profile"
        verbose_name_plural = "Boarding school profiles"

    def __str__(self):
        return f"Boarding profile for {self.school.school_name}"

class SchoolClaimRequest(models.Model):
    STATUS_PENDING = "PENDING"
    STATUS_UNDER_REVIEW = "UNDER_REVIEW"
    STATUS_APPROVED = "APPROVED"
    STATUS_REJECTED = "REJECTED"
    STATUS_INFO_REQUESTED = "ADDITIONAL_INFORMATION_REQUIRED"
    STATUS_WITHDRAWN = "WITHDRAWN"
    STATUS_REVOKED = "REVOKED"
    STATUS_CHOICES = [
        (STATUS_PENDING, "Pending"),
        (STATUS_UNDER_REVIEW, "Under review"),
        (STATUS_APPROVED, "Approved"),
        (STATUS_REJECTED, "Rejected"),
        (STATUS_INFO_REQUESTED, "Additional information required"),
        (STATUS_WITHDRAWN, "Withdrawn"),
        (STATUS_REVOKED, "Revoked"),
    ]

    claim_id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    school = models.ForeignKey(
        School,
        on_delete=models.PROTECT,
        related_name="claim_requests",
        null=True,
        blank=True,
    )
    college = models.ForeignKey(
        "colleges.College",
        on_delete=models.PROTECT,
        related_name="claim_requests",
        null=True,
        blank=True,
    )
    applicant = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="school_claim_requests")
    applicant_full_name = models.CharField(max_length=150)
    designation = models.CharField(max_length=150)
    official_email = models.EmailField()
    mobile_number = models.CharField(max_length=17)
    school_name = models.CharField(max_length=255)
    relationship = models.CharField(max_length=100)
    reason = models.TextField(max_length=4000)
    status = models.CharField(max_length=32, choices=STATUS_CHOICES, default=STATUS_PENDING, db_index=True)
    email_verified = models.BooleanField(default=False)
    mobile_verified = models.BooleanField(default=False)
    domain_verified = models.BooleanField(default=False)
    admin_notes = models.TextField(blank=True)
    requested_information = models.TextField(blank=True)
    applicant_message = models.TextField(blank=True)
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="reviewed_school_claim_requests",
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)
    submitted_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "school_claim_requests"
        ordering = ["-submitted_at"]
        constraints = [
            models.CheckConstraint(
                condition=(
                    models.Q(school__isnull=False, college__isnull=True)
                    | models.Q(school__isnull=True, college__isnull=False)
                ),
                name="ck_school_claim_one_institution",
            ),
            models.UniqueConstraint(
                fields=["school"],
                condition=models.Q(
                    status__in=[
                        "PENDING",
                        "UNDER_REVIEW",
                        "ADDITIONAL_INFORMATION_REQUIRED",
                    ]
                ),
                name="uq_active_school_claim_per_school",
            ),
            models.UniqueConstraint(
                fields=["school", "applicant"],
                condition=models.Q(status__in=["PENDING", "UNDER_REVIEW", "ADDITIONAL_INFORMATION_REQUIRED"]),
                name="uq_active_school_claim_per_applicant",
            ),
            models.UniqueConstraint(
                fields=["college"],
                condition=models.Q(
                    college__isnull=False,
                    status__in=[
                        "PENDING",
                        "UNDER_REVIEW",
                        "ADDITIONAL_INFORMATION_REQUIRED",
                    ],
                ),
                name="uq_active_college_claim_per_college",
            ),
            models.UniqueConstraint(
                fields=["college", "applicant"],
                condition=models.Q(
                    college__isnull=False,
                    status__in=["PENDING", "UNDER_REVIEW", "ADDITIONAL_INFORMATION_REQUIRED"],
                ),
                name="uq_active_college_claim_per_applicant",
            ),
        ]

    @property
    def institution(self):
        return self.school or self.college

    @property
    def institution_name(self):
        return self.school.school_name if self.school_id else self.college.college_name

    @property
    def institution_type(self):
        return "SCHOOL" if self.school_id else "COLLEGE"


class SchoolClaimDocument(models.Model):
    TYPE_AUTHORIZATION = "AUTHORIZATION"
    TYPE_SUPPORTING = "SUPPORTING"
    TYPE_CHOICES = [
        (TYPE_AUTHORIZATION, "Authorization letter"),
        (TYPE_SUPPORTING, "Supporting document"),
    ]

    document_id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    claim = models.ForeignKey(SchoolClaimRequest, on_delete=models.CASCADE, related_name="documents")
    document_type = models.CharField(max_length=20, choices=TYPE_CHOICES)
    file = models.FileField(upload_to="school-claims/", storage=private_application_storage)
    original_name = models.CharField(max_length=255)
    mime_type = models.CharField(max_length=100, blank=True)
    uploaded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "school_claim_documents"
        ordering = ["-uploaded_at"]


class SchoolClaimVerification(models.Model):
    METHOD_EMAIL_OTP = "EMAIL_OTP"
    METHOD_MOBILE_OTP = "MOBILE_OTP"
    METHOD_DOMAIN = "OFFICIAL_DOMAIN"
    METHOD_MANUAL = "MANUAL"
    METHOD_CHOICES = [
        (METHOD_EMAIL_OTP, "Email OTP"),
        (METHOD_MOBILE_OTP, "Mobile OTP"),
        (METHOD_DOMAIN, "Official school domain"),
        (METHOD_MANUAL, "Manual administrator review"),
    ]

    verification_id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    claim = models.ForeignKey(SchoolClaimRequest, on_delete=models.CASCADE, related_name="verifications")
    method = models.CharField(max_length=20, choices=METHOD_CHOICES)
    verified = models.BooleanField(default=False)
    reference = models.CharField(max_length=255, blank=True)
    verified_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "school_claim_verifications"
        ordering = ["-created_at"]


class SchoolOwnership(models.Model):
    ownership_id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    school = models.OneToOneField(
        School,
        on_delete=models.PROTECT,
        related_name="ownership",
        null=True,
        blank=True,
    )
    college = models.OneToOneField(
        "colleges.College",
        on_delete=models.PROTECT,
        related_name="claim_ownership",
        null=True,
        blank=True,
    )
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="school_ownerships")
    claim = models.ForeignKey(SchoolClaimRequest, on_delete=models.PROTECT, related_name="ownership_assignments")
    is_active = models.BooleanField(default=True)
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="approved_school_ownerships",
    )
    approved_at = models.DateTimeField(auto_now_add=True)
    revoked_at = models.DateTimeField(null=True, blank=True)
    revoked_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="revoked_school_ownerships",
    )
    suspended_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="suspended_school_ownerships",
    )
    suspended_at = models.DateTimeField(null=True, blank=True)
    suspension_reason = models.TextField(blank=True, max_length=1000)
    suspended_account_was_active = models.BooleanField(default=True)
    reinstated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="reinstated_school_ownerships",
    )
    reinstated_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "school_ownerships"
        constraints = [
            models.CheckConstraint(
                condition=(
                    models.Q(school__isnull=False, college__isnull=True)
                    | models.Q(school__isnull=True, college__isnull=False)
                ),
                name="ck_school_ownership_one_institution",
            ),
        ]

    @property
    def is_suspended(self):
        return bool(
            self.suspended_at
            and (
                self.reinstated_at is None
                or self.reinstated_at < self.suspended_at
            )
        )


class SchoolClaimAuditLog(models.Model):
    audit_id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    claim = models.ForeignKey(SchoolClaimRequest, on_delete=models.PROTECT, related_name="audit_logs")
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="school_claim_audit_actions")
    action = models.CharField(max_length=50)
    from_status = models.CharField(max_length=32, blank=True)
    to_status = models.CharField(max_length=32, blank=True)
    note = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "school_claim_audit_logs"
        ordering = ["-created_at"]

# ----------------------------------------------------------------------
# Gallery image model – stores each image belonging to a School (used by import script)
# ----------------------------------------------------------------------
class GalleryImage(models.Model):
    """Image belonging to a School – for the gallery view."""
    gallery_image_id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    school = models.ForeignKey('School', on_delete=models.CASCADE, related_name='gallery_images')
    image_url = models.URLField(max_length=500, blank=False)
    alt_text = models.CharField(max_length=200, blank=True)
    uploaded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'school_gallery_images'
        ordering = ['-uploaded_at']
        verbose_name = 'School gallery image'
        verbose_name_plural = 'School gallery images'

    def __str__(self):
        return f"{self.school.school_name} – {self.alt_text or self.gallery_image_id}"