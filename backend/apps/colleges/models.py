import uuid
from decimal import Decimal
from django.conf import settings
from django.db import models
from django.core.validators import MinValueValidator, MaxValueValidator
from django.utils import timezone

from apps.provenance import SourceEvidence


class College(models.Model):
    CATEGORY_ENGINEERING = "ENGINEERING"
    CATEGORY_MANAGEMENT = "MANAGEMENT"
    CATEGORY_CHOICES = [
        (CATEGORY_ENGINEERING, "Engineering"),
        (CATEGORY_MANAGEMENT, "Management"),
    ]
    GENDER_CHOICES = [
        ("COED", "Co-ed"),
        ("BOYS", "Boys"),
        ("GIRLS", "Girls"),
    ]

    VERIFICATION_CHOICES = [
        ("UNVERIFIED", "Unverified"),
        ("PENDING", "Pending Verification"),
        ("VERIFIED", "Verified"),
    ]

    college_id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    college_code = models.CharField(max_length=64, unique=True)
    college_name = models.CharField(max_length=255)
    slug = models.SlugField(max_length=300, unique=True)
    country = models.ForeignKey(
        "geography.Country",
        on_delete=models.RESTRICT,
        related_name="colleges",
    )
    state = models.ForeignKey(
        "geography.State",
        on_delete=models.RESTRICT,
        related_name="colleges",
    )
    city = models.ForeignKey(
        "geography.City",
        on_delete=models.RESTRICT,
        related_name="colleges",
    )
    address = models.CharField(max_length=500, blank=True)
    locality = models.CharField(max_length=255, blank=True)
    pincode = models.CharField(max_length=20, blank=True)
    phone = models.CharField(max_length=50, blank=True)
    email = models.EmailField(blank=True)
    website = models.URLField(max_length=500, blank=True)
    about = models.TextField(blank=True)
    established_year = models.PositiveSmallIntegerField(null=True, blank=True)
    ownership = models.CharField(max_length=120, blank=True)
    institution_type = models.CharField(max_length=120, blank=True)
    gender = models.CharField(max_length=10, choices=GENDER_CHOICES, blank=True)
    logo_url = models.URLField(max_length=500, blank=True)
    cover_image_url = models.URLField(max_length=500, blank=True)
    source_name = models.CharField(max_length=160, blank=True)
    source_url = models.URLField(max_length=500, blank=True)
    status = models.BooleanField(default=True, db_index=True)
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
    verification_status = models.CharField(
        max_length=20,
        choices=VERIFICATION_CHOICES,
        default="UNVERIFIED",
        db_index=True,
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    categories = models.ManyToManyField(
        "CollegeCategory",
        related_name="colleges",
        through="CollegeCategoryAssignment",
    )

    class Meta:
        db_table = "colleges"
        ordering = ["college_name"]
        indexes = [
            models.Index(fields=["state", "city", "status"]),
            models.Index(fields=["verification_status", "status"]),
        ]

    def __str__(self):
        return f"{self.college_code} - {self.college_name}"

    @property
    def actual_review_count(self):
        from apps.reviews.models import Review
        return Review.objects.filter(college_id=self.pk, status=Review.STATUS_APPROVED).count()

    @property
    def actual_average_rating(self):
        from apps.reviews.models import Review
        value = Review.objects.filter(
            college_id=self.pk,
            status=Review.STATUS_APPROVED,
        ).aggregate(value=models.Avg("rating"))["value"]
        return round(float(value), 2) if value is not None else None

    @property
    def actual_view_count(self):
        return CollegeEngagement.objects.filter(
            college_id=self.pk,
            event_type=CollegeEngagement.EVENT_PROFILE_VIEW,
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


class CollegeEngagement(models.Model):
    EVENT_PROFILE_VIEW = "PROFILE_VIEW"
    EVENT_LISTING_CLICK = "LISTING_CLICK"
    EVENT_SEARCH_RESULT_CLICK = "SEARCH_RESULT_CLICK"
    EVENT_SHORTLIST_ADD = "SHORTLIST_ADD"
    EVENT_ENQUIRY_SUBMIT = "ENQUIRY_SUBMIT"
    EVENT_CHOICES = [
        (EVENT_PROFILE_VIEW, "College profile view"),
        (EVENT_LISTING_CLICK, "Directory listing click"),
        (EVENT_SEARCH_RESULT_CLICK, "Search result click"),
        (EVENT_SHORTLIST_ADD, "Added to shortlist"),
        (EVENT_ENQUIRY_SUBMIT, "Admission enquiry"),
    ]

    event_id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    college = models.ForeignKey(
        College,
        on_delete=models.CASCADE,
        related_name="engagement_events",
    )
    event_type = models.CharField(max_length=24, choices=EVENT_CHOICES)
    identity_hash = models.CharField(max_length=64)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        related_name="college_engagement_events",
        blank=True,
        null=True,
    )
    dedupe_bucket = models.DateField(
        help_text="UTC date; at most one event per visitor, college, and event type per day.",
    )
    occurred_at = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = "college_engagement_events"
        ordering = ["-occurred_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["college", "event_type", "identity_hash", "dedupe_bucket"],
                name="clg_eng_event_dedupe_uniq",
            )
        ]
        indexes = [
            models.Index(
                fields=["college", "event_type", "occurred_at"],
                name="clg_eng_college_type_time_idx",
            ),
            models.Index(
                fields=["event_type", "occurred_at"],
                name="clg_eng_type_time_idx",
            ),
        ]

    def __str__(self):
        return f"{self.college.college_name} · {self.get_event_type_display()}"


class CollegeProfileChange(models.Model):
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
    college = models.ForeignKey(
        College,
        on_delete=models.CASCADE,
        related_name="profile_changes",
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
        related_name="submitted_college_profile_changes",
    )
    submitted_at = models.DateTimeField(auto_now_add=True)
    verification_verified_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )
    verification_verified_at = models.DateTimeField(null=True, blank=True)
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="reviewed_college_profile_changes",
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)
    review_note = models.TextField(blank=True, max_length=1000)

    class Meta:
        db_table = "college_profile_changes"
        ordering = ["-submitted_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["college"],
                condition=models.Q(status="PENDING"),
                name="uq_college_profile_pending_change",
            ),
        ]
        indexes = [
            models.Index(
                fields=["status", "submitted_at"],
                name="college_prof_status_sub_idx",
            ),
        ]

    def __str__(self):
        return f"{self.college.college_name}: {self.get_status_display()}"


class CollegeCategory(models.Model):
    category = models.CharField(max_length=20, choices=College.CATEGORY_CHOICES, unique=True)

    class Meta:
        db_table = "college_categories"
        ordering = ["category"]

    def __str__(self):
        return self.get_category_display()


class CollegeCategoryAssignment(models.Model):
    college = models.ForeignKey(
        College,
        on_delete=models.CASCADE,
        related_name="category_assignments",
    )
    category = models.ForeignKey(
        CollegeCategory,
        on_delete=models.CASCADE,
        related_name="assignments",
    )

    class Meta:
        db_table = "college_category_assignments"
        constraints = [
            models.UniqueConstraint(
                fields=["college", "category"],
                name="uq_college_category_assignment",
            ),
        ]


class CollegeSourceRecord(models.Model):
    SCOPE_INSTITUTION = "INSTITUTION"
    SCOPE_COLLEGE_DETAIL = "COLLEGE_DETAIL"
    SCOPE_PROGRAM = "PROGRAM"
    SCOPE_SPECIALIZATION = "SPECIALIZATION"
    SCOPE_EXAM = "EXAM"
    SCOPE_ACCREDITATION = "ACCREDITATION"
    SCOPE_PLACEMENT = "PLACEMENT"
    SCOPE_CUTOFF = "CUTOFF"

    STATUS_SOURCE_CAPTURED = "SOURCE_CAPTURED"
    STATUS_AWAITING = "AWAITING_VERIFICATION"
    STATUS_VERIFIED = "VERIFIED"
    STATUS_CHOICES = [
        (STATUS_SOURCE_CAPTURED, "Source captured"),
        (STATUS_AWAITING, "Awaiting verification"),
        (STATUS_VERIFIED, "Verified"),
    ]

    source_id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    college = models.ForeignKey(
        College,
        on_delete=models.CASCADE,
        related_name="source_records",
    )
    fact_scope = models.CharField(max_length=32, blank=True)
    fact_key = models.CharField(max_length=80, blank=True)
    related_id = models.UUIDField(null=True, blank=True)
    dataset = models.CharField(max_length=40)
    source_name = models.CharField(max_length=160)
    source_url = models.URLField(max_length=500, blank=True)
    collected_on = models.DateField(null=True, blank=True)
    academic_year_label = models.CharField(max_length=20, blank=True)
    section_name = models.TextField(blank=True, default="")
    section_type = models.CharField(max_length=100, blank=True, default="")
    record_type = models.CharField(max_length=100, blank=True, default="")
    heading = models.TextField(blank=True, default="")
    page_title = models.TextField(blank=True, default="")
    field = models.TextField(blank=True, default="")
    value = models.TextField(blank=True, default="")
    verification_status = models.CharField(
        max_length=24,
        choices=STATUS_CHOICES,
        default=STATUS_SOURCE_CAPTURED,
    )
    verification_notes = models.TextField(blank=True)
    import_key = models.CharField(max_length=120, blank=True)
    payload_hash = models.CharField(max_length=64)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "college_source_records"
        constraints = [
            models.UniqueConstraint(
                fields=["college", "dataset", "payload_hash"],
                name="uq_college_source_record_hash",
            ),
        ]
        indexes = [
            models.Index(fields=["college", "dataset"]),
        ]


class CollegePhoto(models.Model):
    college = models.ForeignKey(
        College,
        on_delete=models.CASCADE,
        related_name="photos",
    )
    image_url = models.URLField(max_length=1000)
    source_url = models.URLField(max_length=500, blank=True)
    category = models.CharField(max_length=20, blank=True)
    caption = models.CharField(max_length=160, blank=True)
    alt_text = models.CharField(max_length=160, blank=True)
    rights_note = models.TextField(blank=True)
    collected_on = models.DateField(null=True, blank=True)
    status = models.BooleanField(default=True)
    sort_order = models.PositiveSmallIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "college_photos"
        ordering = ["sort_order", "created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["college", "image_url"],
                name="uq_college_photo_url",
            ),
        ]


class CollegeFacility(models.Model):
    college = models.ForeignKey(
        College,
        on_delete=models.CASCADE,
        related_name="college_facilities",
    )
    facility = models.ForeignKey(
        "schools.Facility",
        on_delete=models.RESTRICT,
        related_name="college_facilities",
    )
    available = models.BooleanField(default=True)
    quantity_or_capacity = models.PositiveIntegerField(null=True, blank=True)
    description = models.TextField(blank=True)

    class Meta:
        db_table = "college_facilities"
        constraints = [
            models.UniqueConstraint(
                fields=["college", "facility"],
                name="uq_college_facility",
            ),
        ]


class CollegeDetail(models.Model):
    """
    1-to-1 extension table for Management Colleges & Engineering Colleges.
    Attaches to a College catalogue record.
    """
    OWNERSHIP_GOVERNMENT = "GOVERNMENT"
    OWNERSHIP_PRIVATE = "PRIVATE"
    OWNERSHIP_DEEMED = "DEEMED"
    OWNERSHIP_AUTONOMOUS = "AUTONOMOUS"
    OWNERSHIP_CENTRAL = "CENTRAL"
    OWNERSHIP_CHOICES = [
        (OWNERSHIP_GOVERNMENT, "Government / State University"),
        (OWNERSHIP_PRIVATE, "Private University / Institute"),
        (OWNERSHIP_DEEMED, "Deemed-to-be University"),
        (OWNERSHIP_AUTONOMOUS, "Autonomous College"),
        (OWNERSHIP_CENTRAL, "Central University"),
    ]

    NAAC_A_PLUS_PLUS = "A++"
    NAAC_A_PLUS = "A+"
    NAAC_A = "A"
    NAAC_B_PLUS_PLUS = "B++"
    NAAC_B_PLUS = "B+"
    NAAC_B = "B"
    NAAC_C = "C"
    NAAC_NA = "NA"
    NAAC_CHOICES = [
        (NAAC_A_PLUS_PLUS, "NAAC Grade A++"),
        (NAAC_A_PLUS, "NAAC Grade A+"),
        (NAAC_A, "NAAC Grade A"),
        (NAAC_B_PLUS_PLUS, "NAAC Grade B++"),
        (NAAC_B_PLUS, "NAAC Grade B+"),
        (NAAC_B, "NAAC Grade B"),
        (NAAC_C, "NAAC Grade C"),
        (NAAC_NA, "Not Accredited / In Process"),
    ]

    college = models.OneToOneField(
        College,
        primary_key=True,
        on_delete=models.CASCADE,
        related_name="detail",
        db_column="college_id",
    )
    approval_bodies = models.CharField(
        max_length=200,
        blank=True,
        help_text="Approving bodies, e.g. AICTE, UGC, DEC, BCI",
    )
    naac_grade = models.CharField(
        max_length=10,
        choices=NAAC_CHOICES,
        blank=True,
        db_index=True,
        help_text="NAAC grade only when a NAAC source states it. Blank means unknown, not unaccredited.",
    )
    nba_accredited = models.BooleanField(
        null=True,
        blank=True,
        default=None,
        help_text="NBA accreditation only when a source states it. Empty means unknown.",
    )
    nirf_ranking = models.PositiveIntegerField(
        null=True,
        blank=True,
        db_index=True,
        help_text="NIRF ranking rank band or exact rank (e.g. 45 or 101 for 101-150)",
    )
    university_affiliation = models.CharField(
        max_length=250,
        blank=True,
        help_text="Affiliating university, e.g., VTU, Mumbai University, Anna University",
    )
    ownership_type = models.CharField(
        max_length=20,
        choices=OWNERSHIP_CHOICES,
        blank=True,
        db_index=True,
        help_text="Set only when the source states the ownership. Blank means unknown.",
    )
    campus_size_acres = models.DecimalField(
        max_digits=6,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[MinValueValidator(Decimal("0.1"))],
        help_text="Total campus area in acres",
    )
    hostel_available = models.BooleanField(
        null=True,
        blank=True,
        default=None,
        help_text="On-campus hostel only when a source states it. Empty means unknown.",
    )
    profile_detail_pages = models.JSONField(
        default=list,
        blank=True,
        help_text=(
            "Trimmed source 'detail tables' (course/fee tables) powering the "
            "profile Fees and detail sections. Stores only pages that contain tables."
        ),
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "college_details"
        verbose_name = "College Detail"
        verbose_name_plural = "College Details"

    def __str__(self):
        return f"College Details for {self.college.college_name}"


class CollegeProgram(models.Model):
    """
    Programs, degrees and courses offered by Management and Engineering Colleges.
    (e.g., B.Tech CSE, MBA Finance, PGDM, M.Tech, BBA).
    """
    DEGREE_BTECH = "BTECH"
    DEGREE_BE = "BE"
    DEGREE_MTECH = "MTECH"
    DEGREE_ME = "ME"
    DEGREE_MBA = "MBA"
    DEGREE_PGDM = "PGDM"
    DEGREE_BBA = "BBA"
    DEGREE_BCOM = "BCOM"
    DEGREE_MCOM = "MCOM"
    DEGREE_MCA = "MCA"
    DEGREE_BCA = "BCA"
    DEGREE_DIPLOMA = "DIPLOMA"
    DEGREE_PHD = "PHD"
    DEGREE_OTHER = "OTHER"
    DEGREE_CHOICES = [
        (DEGREE_BTECH, "B.Tech (Bachelor of Technology)"),
        (DEGREE_BE, "B.E. (Bachelor of Engineering)"),
        (DEGREE_MTECH, "M.Tech (Master of Technology)"),
        (DEGREE_ME, "M.E. (Master of Engineering)"),
        (DEGREE_MBA, "MBA (Master of Business Administration)"),
        (DEGREE_PGDM, "PGDM (Post Graduate Diploma in Management)"),
        (DEGREE_BBA, "BBA (Bachelor of Business Administration)"),
        (DEGREE_BCOM, "B.Com (Bachelor of Commerce)"),
        (DEGREE_MCOM, "M.Com (Master of Commerce)"),
        (DEGREE_MCA, "MCA (Master of Computer Applications)"),
        (DEGREE_BCA, "BCA (Bachelor of Computer Applications)"),
        (DEGREE_DIPLOMA, "Polytechnic / Diploma"),
        (DEGREE_PHD, "Ph.D. / Doctoral"),
        (DEGREE_OTHER, "Other / unclassified degree"),
    ]

    LEVEL_UG = "UG"
    LEVEL_PG = "PG"
    LEVEL_DIPLOMA = "DIPLOMA"
    LEVEL_DOCTORAL = "DOCTORAL"
    LEVEL_CHOICES = [
        (LEVEL_UG, "Undergraduate (UG)"),
        (LEVEL_PG, "Postgraduate (PG)"),
        (LEVEL_DIPLOMA, "Diploma"),
        (LEVEL_DOCTORAL, "Doctoral"),
    ]

    program_id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    institution = models.ForeignKey(
        College,
        on_delete=models.CASCADE,
        related_name="college_programs",
        db_column="college_id",
    )
    degree_type = models.CharField(
        max_length=20,
        choices=DEGREE_CHOICES,
        db_index=True,
    )
    program_name = models.CharField(
        max_length=200,
        help_text="Full program title, e.g., B.Tech in Computer Science and Engineering",
    )
    specialization = models.CharField(
        max_length=150,
        blank=True,
        help_text="Stream or specialization, e.g., Artificial Intelligence, Finance, Marketing",
    )
    degree_level = models.CharField(
        max_length=10,
        choices=LEVEL_CHOICES,
        null=True,
        blank=True,
        db_index=True,
        help_text="Leave empty when the source does not state the level.",
    )
    duration_years = models.PositiveSmallIntegerField(
        null=True,
        blank=True,
        validators=[MinValueValidator(1), MaxValueValidator(6)],
        help_text="Course duration in academic years. Empty when the source does not state it.",
    )
    seats_available = models.PositiveIntegerField(
        null=True,
        blank=True,
        help_text="Approved intake capacity",
    )
    annual_tuition_fee = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[MinValueValidator(Decimal("0.00"))],
        help_text="Annual tuition fee in INR",
    )
    total_course_fee = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[MinValueValidator(Decimal("0.00"))],
        help_text="Total estimated course tuition across all years",
    )
    fee_source_text = models.TextField(
        blank=True,
        help_text="Fee text as stated by the source when its period or category is unspecified.",
    )
    fee_source_url = models.URLField(max_length=500, blank=True)
    source_url = models.URLField(max_length=500, blank=True)
    eligibility_source_url = models.URLField(max_length=500, blank=True)
    entrance_exams_source_url = models.URLField(max_length=500, blank=True)
    eligibility_criteria = models.TextField(
        blank=True,
        help_text="e.g., 10+2 with minimum 50% in PCM, or Graduation with 50% for MBA",
    )
    accepted_exams = models.CharField(
        max_length=300,
        blank=True,
        help_text="Accepted entrance examinations, e.g. JEE Main, CAT, MAT, GATE, State CET",
    )
    is_active = models.BooleanField(
        default=True,
        db_index=True,
    )
    sort_order = models.PositiveSmallIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "college_programs"
        ordering = ["sort_order", "degree_level", "program_name"]
        verbose_name = "College Program"
        verbose_name_plural = "College Programs"
        indexes = [
            models.Index(fields=["institution", "is_active"]),
            models.Index(fields=["degree_type", "degree_level"]),
        ]

    def __str__(self):
        return f"{self.program_name} — {self.institution.college_name}"


class CollegePlacement(models.Model):
    """
    Placement metrics by institution and academic year.
    Crucial for Engineering & Management college discovery and comparison.
    """
    placement_id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    institution = models.ForeignKey(
        College,
        on_delete=models.CASCADE,
        related_name="college_placements",
        db_column="college_id",
    )
    academic_year = models.ForeignKey(
        "fees.AcademicYear",
        on_delete=models.RESTRICT,
        related_name="college_placements",
        db_column="academic_year_id",
    )
    highest_package_lpa = models.DecimalField(
        max_digits=7,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[MinValueValidator(Decimal("0.00"))],
        help_text="Highest salary package offered in Lakhs Per Annum (LPA)",
    )
    average_package_lpa = models.DecimalField(
        max_digits=7,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[MinValueValidator(Decimal("0.00"))],
        help_text="Average salary package in LPA",
    )
    median_package_lpa = models.DecimalField(
        max_digits=7,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[MinValueValidator(Decimal("0.00"))],
        help_text="Median salary package in LPA",
    )
    placement_percentage = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[MinValueValidator(Decimal("0.00")), MaxValueValidator(Decimal("100.00"))],
        help_text="Percentage of eligible graduating students placed",
    )
    total_offers = models.PositiveIntegerField(
        null=True,
        blank=True,
        help_text="Total number of job offers received",
    )
    total_recruiters = models.PositiveIntegerField(
        null=True,
        blank=True,
        help_text="Number of visiting recruiting companies",
    )
    top_recruiters = models.JSONField(
        default=list,
        blank=True,
        help_text="List of top marquee recruiter names, e.g. ['Microsoft', 'Amazon', 'TCS']",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "college_placements"
        ordering = ["-academic_year__start_date"]
        verbose_name = "College Placement Report"
        verbose_name_plural = "College Placement Reports"
        constraints = [
            models.UniqueConstraint(
                fields=["institution", "academic_year"],
                name="uq_college_placement_year",
            )
        ]

    def __str__(self):
        return f"{self.institution.college_name} Placement ({self.academic_year.year_code})"


class CollegeCutoff(models.Model):
    """
    Admission cutoff scores or opening/closing ranks for college programs.
    """
    QUOTA_ALL_INDIA = "ALL_INDIA"
    QUOTA_HOME_STATE = "HOME_STATE"
    QUOTA_MANAGEMENT = "MANAGEMENT"
    QUOTA_CHOICES = [
        (QUOTA_ALL_INDIA, "All India Quota"),
        (QUOTA_HOME_STATE, "Home State Quota"),
        (QUOTA_MANAGEMENT, "Management / Institutional Quota"),
    ]

    CATEGORY_GENERAL = "GENERAL"
    CATEGORY_OBC = "OBC"
    CATEGORY_SC = "SC"
    CATEGORY_ST = "ST"
    CATEGORY_EWS = "EWS"
    CATEGORY_CHOICES = [
        (CATEGORY_GENERAL, "General / Open"),
        (CATEGORY_OBC, "OBC"),
        (CATEGORY_SC, "SC"),
        (CATEGORY_ST, "ST"),
        (CATEGORY_EWS, "EWS"),
    ]

    cutoff_id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    program = models.ForeignKey(
        CollegeProgram,
        on_delete=models.CASCADE,
        related_name="cutoffs",
        db_column="program_id",
    )
    academic_year = models.ForeignKey(
        "fees.AcademicYear",
        on_delete=models.RESTRICT,
        related_name="college_cutoffs",
        db_column="academic_year_id",
    )
    exam_name = models.CharField(
        max_length=80,
        db_index=True,
        help_text="Name of the entrance examination (e.g. JEE Main, CAT, MHT CET, KCET)",
    )
    quota = models.CharField(
        max_length=20,
        choices=QUOTA_CHOICES,
        blank=True,
        help_text="Leave empty when the counselling source does not name a quota.",
    )
    category = models.CharField(
        max_length=15,
        choices=CATEGORY_CHOICES,
        blank=True,
        help_text="Leave empty when the counselling source does not name a category.",
    )
    round_number = models.PositiveSmallIntegerField(null=True, blank=True)
    opening_rank = models.PositiveIntegerField(null=True, blank=True)
    closing_rank = models.PositiveIntegerField(null=True, blank=True)
    percentile_score = models.DecimalField(
        max_digits=6,
        decimal_places=3,
        null=True,
        blank=True,
        validators=[MinValueValidator(Decimal("0.000")), MaxValueValidator(Decimal("100.000"))],
        help_text="Cutoff percentile (e.g. for CAT, MAT, or CMAT)",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "college_cutoffs"
        ordering = ["-academic_year__start_date", "round_number", "exam_name"]
        verbose_name = "College Program Cutoff"
        verbose_name_plural = "College Program Cutoffs"
        indexes = [
            models.Index(fields=["program", "exam_name", "category"]),
        ]

    def __str__(self):
        return f"{self.program.program_name} Cutoff: {self.exam_name} ({self.category} Round {self.round_number})"


class CollegeProgramSpecialization(models.Model):
    specialization_id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    program = models.ForeignKey(
        CollegeProgram,
        on_delete=models.CASCADE,
        related_name="specializations",
        db_column="program_id",
    )
    name = models.CharField(max_length=150)
    sort_order = models.PositiveSmallIntegerField(default=0)
    fact_source = models.ForeignKey(
        "colleges.CollegeSourceRecord",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="program_specializations",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "college_program_specializations"
        ordering = ["sort_order", "name"]
        verbose_name = "Programme specialization"
        verbose_name_plural = "Programme specializations"
        constraints = [
            models.UniqueConstraint(
                fields=["program", "name"],
                name="uq_program_specialization_name",
            ),
        ]

    def __str__(self):
        return f"{self.name} — {self.program.program_name}"


class CollegeProgramExam(models.Model):
    exam_id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    program = models.ForeignKey(
        CollegeProgram,
        on_delete=models.CASCADE,
        related_name="entrance_exams",
        db_column="program_id",
    )
    exam_name = models.CharField(max_length=80)
    exam_code = models.CharField(max_length=20, blank=True)
    sort_order = models.PositiveSmallIntegerField(default=0)
    fact_source = models.ForeignKey(
        "colleges.CollegeSourceRecord",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="program_exams",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "college_program_exams"
        ordering = ["sort_order", "exam_name"]
        verbose_name = "Programme entrance examination"
        verbose_name_plural = "Programme entrance examinations"
        constraints = [
            models.UniqueConstraint(
                fields=["program", "exam_name"],
                name="uq_program_exam_name",
            ),
        ]

    def __str__(self):
        return f"{self.exam_name} — {self.program.program_name}"


class InstitutionAccreditation(SourceEvidence):
    """One approval, recognition, accreditation, affiliation, or rank.

    These kinds stay in separate rows so a NIRF band is never stored as NAAC or AICTE approval.
    """

    BODY_AICTE = "AICTE"
    BODY_UGC = "UGC"
    BODY_NAAC = "NAAC"
    BODY_NBA = "NBA"
    BODY_NIRF = "NIRF"
    BODY_UNIVERSITY = "UNIVERSITY"
    BODY_OTHER = "OTHER"
    BODY_CHOICES = [
        (BODY_AICTE, "AICTE"),
        (BODY_UGC, "UGC"),
        (BODY_NAAC, "NAAC"),
        (BODY_NBA, "NBA"),
        (BODY_NIRF, "NIRF"),
        (BODY_UNIVERSITY, "University"),
        (BODY_OTHER, "Other named body"),
    ]

    KIND_APPROVAL = "APPROVAL"
    KIND_RECOGNITION = "RECOGNITION"
    KIND_ACCREDITATION = "ACCREDITATION"
    KIND_AFFILIATION = "AFFILIATION"
    KIND_RANK = "RANK"
    KIND_CHOICES = [
        (KIND_APPROVAL, "Approval"),
        (KIND_RECOGNITION, "Recognition"),
        (KIND_ACCREDITATION, "Accreditation"),
        (KIND_AFFILIATION, "Affiliation"),
        (KIND_RANK, "Rank"),
    ]

    accreditation_id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    college = models.ForeignKey(
        College,
        on_delete=models.CASCADE,
        related_name="accreditations",
        db_column="college_id",
    )
    program = models.ForeignKey(
        CollegeProgram,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="accreditations",
        db_column="program_id",
        help_text="Set when the record applies to one programme. Empty means the source stated an institution-level record.",
    )
    body = models.CharField(max_length=20, choices=BODY_CHOICES)
    kind = models.CharField(max_length=20, choices=KIND_CHOICES)
    grade_or_status = models.CharField(max_length=80, blank=True)
    scope_label = models.CharField(max_length=200, blank=True)
    valid_from = models.DateField(null=True, blank=True)
    valid_to = models.DateField(null=True, blank=True)
    rank_year = models.PositiveSmallIntegerField(null=True, blank=True)
    rank_category = models.CharField(max_length=80, blank=True)
    rank_value = models.PositiveIntegerField(null=True, blank=True)
    rank_band = models.CharField(
        max_length=40,
        blank=True,
        help_text="NIRF or similar band, such as 101-150. Do not collapse a band into one rank.",
    )
    fact_source = models.ForeignKey(
        "colleges.CollegeSourceRecord",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="accreditations",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "institution_accreditations"
        ordering = ["college", "body", "kind"]
        verbose_name = "Accreditation or approval"
        verbose_name_plural = "Accreditations and approvals"
        indexes = [
            models.Index(fields=["college", "body", "kind"], name="accr_college_body_kind_idx"),
            models.Index(fields=["rank_year", "rank_category"], name="accr_rank_year_idx"),
        ]

    def __str__(self):
        return f"{self.get_body_display()} {self.get_kind_display()} — {self.college.college_name}"
