import uuid
from decimal import Decimal
from django.db import models
from django.core.validators import MinValueValidator, MaxValueValidator


class CollegeDetail(models.Model):
    """
    1-to-1 extension table for Management Colleges & Engineering Colleges.
    Attaches to the central School (Institution) entity.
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

    school = models.OneToOneField(
        "schools.School",
        primary_key=True,
        on_delete=models.CASCADE,
        related_name="college_detail",
        db_column="school_id",
    )
    approval_bodies = models.CharField(
        max_length=200,
        blank=True,
        help_text="Approving bodies, e.g. AICTE, UGC, DEC, BCI",
    )
    naac_grade = models.CharField(
        max_length=10,
        choices=NAAC_CHOICES,
        default=NAAC_NA,
        db_index=True,
    )
    nba_accredited = models.BooleanField(
        default=False,
        help_text="Whether programs are NBA accredited",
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
        default=OWNERSHIP_PRIVATE,
        db_index=True,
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
        default=True,
        help_text="On-campus hostel accommodations available",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "college_details"
        verbose_name = "College Detail"
        verbose_name_plural = "College Details"

    def __str__(self):
        return f"College Details for {self.school.school_name}"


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
    DEGREE_MCA = "MCA"
    DEGREE_BCA = "BCA"
    DEGREE_DIPLOMA = "DIPLOMA"
    DEGREE_PHD = "PHD"
    DEGREE_CHOICES = [
        (DEGREE_BTECH, "B.Tech (Bachelor of Technology)"),
        (DEGREE_BE, "B.E. (Bachelor of Engineering)"),
        (DEGREE_MTECH, "M.Tech (Master of Technology)"),
        (DEGREE_ME, "M.E. (Master of Engineering)"),
        (DEGREE_MBA, "MBA (Master of Business Administration)"),
        (DEGREE_PGDM, "PGDM (Post Graduate Diploma in Management)"),
        (DEGREE_BBA, "BBA (Bachelor of Business Administration)"),
        (DEGREE_MCA, "MCA (Master of Computer Applications)"),
        (DEGREE_BCA, "BCA (Bachelor of Computer Applications)"),
        (DEGREE_DIPLOMA, "Polytechnic / Diploma"),
        (DEGREE_PHD, "Ph.D. / Doctoral"),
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
        "schools.School",
        on_delete=models.CASCADE,
        related_name="college_programs",
        db_column="school_id",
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
        default=LEVEL_UG,
        db_index=True,
    )
    duration_years = models.PositiveSmallIntegerField(
        default=4,
        validators=[MinValueValidator(1), MaxValueValidator(6)],
        help_text="Course duration in academic years",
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
        return f"{self.program_name} — {self.institution.school_name}"


class CollegePlacement(models.Model):
    """
    Placement metrics by institution and academic year.
    Crucial for Engineering & Management college discovery and comparison.
    """
    placement_id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    institution = models.ForeignKey(
        "schools.School",
        on_delete=models.CASCADE,
        related_name="college_placements",
        db_column="school_id",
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
        return f"{self.institution.school_name} Placement ({self.academic_year.year_code})"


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
        default=QUOTA_ALL_INDIA,
    )
    category = models.CharField(
        max_length=15,
        choices=CATEGORY_CHOICES,
        default=CATEGORY_GENERAL,
    )
    round_number = models.PositiveSmallIntegerField(default=1)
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
