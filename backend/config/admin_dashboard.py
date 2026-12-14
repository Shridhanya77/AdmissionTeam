"""Branding and statistics for the Django admin.

Kept out of settings.py so the whole admin configuration lives in one place.
Statistics are computed only on the admin index request, never on change forms.
"""
from datetime import timedelta
from decimal import Decimal, InvalidOperation
import re
import uuid

from django.contrib import admin, messages
from django.contrib.admin.models import LogEntry
from django.contrib.auth import logout as auth_logout
from django.conf import settings
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from django.db.models import Avg, Count, Max, Q
from django.db.models.functions import TruncMonth, TruncWeek
from django.core.validators import URLValidator
from django.http import HttpResponseNotAllowed, JsonResponse
from django.shortcuts import redirect, render
from django.urls import path, reverse
from django.utils.http import urlencode
from django.utils import timezone
from django.utils.text import slugify
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_GET

from apps.users.school_admin_scope import (
    BoardingEduAdminAuthenticationForm,
    assigned_school_id,
    school_admin_is_approved,
)
from apps.schools.content_changes import submit_school_content_change
from apps.schools.public_urls import public_school_url

SITE_HEADER = "AdmissionTeam Administration"
SITE_TITLE = "AdmissionTeam Admin"
INDEX_TITLE = "Platform Overview"

TREND_MONTHS = 6

CAMPUS_GROUPS = (
    ("ACADEMIC", "Classrooms & laboratories", "Add each classroom, laboratory, or academic space."),
    ("SPORTS", "Sports", "Indoor sports, outdoor sports, grounds, and courts."),
    ("ACCOMMODATION", "Hostel", "Hostel capacity only. Do not record which student is in which room."),
    ("DINING", "Dining", "Dining halls, seating, and meal arrangements."),
    ("HEALTH", "Healthcare", "Medical room and staff availability. Do not enter private medical records."),
    ("SAFETY", "Safety", "Facilities parents should know about. Do not publish internal security procedures."),
    ("TRANSPORT", "Transport", "Vehicles and routes. Do not enter student assignments or driver personal details."),
    ("TECHNOLOGY", "Student services", "Library, Wi-Fi, counselling, laundry, and other campus services."),
)

GRADE_GROUPS = (
    ("EARLY", "Early years"),
    ("PRIMARY", "Primary (Classes 1-5)"),
    ("MIDDLE", "Middle (Classes 6-8)"),
    ("SECONDARY", "Secondary (Classes 9-10)"),
    ("SENIOR", "Senior secondary (Classes 11-12)"),
    ("OTHER", "Other grades"),
)


def _card(label, value, url_name=None, tone="neutral", hint="", query=""):
    url = None
    if url_name:
        url = reverse(f"admin:{url_name}")
        if query:
            url = f"{url}?{query}"
    return {
        "label": label,
        "value": value,
        "hint": hint,
        "tone": tone,
        "url": url,
    }


def _enquiry_trend(now):
    """Count new enquiries per month for the last TREND_MONTHS months."""
    start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    for _ in range(TREND_MONTHS - 1):
        start = (start - timedelta(days=1)).replace(day=1)
    from apps.admissions.models import AdmissionEnquiry

    rows = (
        AdmissionEnquiry.objects.filter(created_at__gte=start)
        .annotate(bucket=TruncMonth("created_at"))
        .values("bucket")
        .annotate(n=Count("pk"))
        .order_by("bucket")
    )
    counts = {
        row["bucket"].strftime("%Y-%m"): row["n"]
        for row in rows
        if row["bucket"]
    }

    months = []
    cursor = start
    for _ in range(TREND_MONTHS):
        month_key = cursor.strftime("%Y-%m")
        months.append({
            "label": cursor.strftime("%b"),
            "value": counts.get(month_key, 0),
        })
        cursor = (cursor + timedelta(days=32)).replace(day=1)

    peak = max([month["value"] for month in months] + [1])
    for month in months:
        month["pct"] = max(4, round(month["value"] / peak * 100))
    return months


@require_GET
def panel_notifications(request):
    user = request.user
    role = getattr(user, "role", None)
    is_platform_admin = user.is_superuser or role in {"STAFF_ADMIN", "SUPER_ADMIN"}
    is_assigned_school_admin = (
        role == "SCHOOL_ADMIN" and assigned_school_id(user) is not None
    )
    if not (is_platform_admin or is_assigned_school_admin):
        return JsonResponse(
            {"detail": "You do not have permission to view notifications."},
            status=403,
        )

    from apps.notifications.models import AdminPanelNotification

    notifications = AdminPanelNotification.objects.filter(recipient=user)
    if is_assigned_school_admin:
        notifications = notifications.filter(school_id=assigned_school_id(user))
    latest_id = notifications.aggregate(latest_id=Max("pk"))["latest_id"] or 0
    if "after" not in request.GET:
        return JsonResponse({"cursor": latest_id, "results": []})

    try:
        after = int(request.GET["after"])
    except (TypeError, ValueError):
        return JsonResponse(
            {"detail": "The notification cursor must be an integer."},
            status=400,
        )
    if after < 0:
        return JsonResponse(
            {"detail": "The notification cursor must be non-negative."},
            status=400,
        )

    results = list(notifications.filter(pk__gt=after).order_by("pk")[:20])
    cursor = results[-1].pk if results else latest_id
    return JsonResponse(
        {
            "cursor": cursor,
            "results": [
                {
                    "id": notification.pk,
                    "title": notification.title,
                    "body": notification.body,
                    "url": notification.url,
                }
                for notification in results
            ],
        }
    )


@csrf_protect
def school_action(request):
    if request.method != "POST":
        return HttpResponseNotAllowed(["POST"])
    role = getattr(request.user, "role", None)
    if not (request.user.is_superuser or role in {"STAFF_ADMIN", "SUPER_ADMIN"}):
        return JsonResponse({"detail": "You do not have permission to review schools."}, status=403)

    school_id = request.POST.get("school_id")
    action = request.POST.get("action")
    status = request.POST.get("status")
    note = request.POST.get("note", "").strip()
    if not school_id or action not in {"approve", "reject"}:
        return JsonResponse({"detail": "Choose a valid school action."}, status=400)

    new_status = "VERIFIED" if action == "approve" else "UNVERIFIED"
    if status in {"VERIFIED", "UNVERIFIED", "PENDING"}:
        new_status = status
    if not note:
        note = "Verified by administrator." if new_status == "VERIFIED" else "Unverified by administrator."

    from apps.schools.models import School
    from apps.schools.services import SchoolVerificationError, set_school_verification_status

    if not School.objects.filter(pk=school_id).exists():
        return JsonResponse({"detail": "School not found."}, status=404)
    try:
        set_school_verification_status(
            school_id=school_id,
            actor=request.user,
            new_status=new_status,
            note=note,
        )
    except SchoolVerificationError as error:
        messages.error(request, str(error))
    else:
        messages.success(request, "School verification status updated.")
    return redirect(request.META.get("HTTP_REFERER") or reverse("admin:index"))


@csrf_protect
def review_action(request):
    if request.method != "POST":
        return HttpResponseNotAllowed(["POST"])
    role = getattr(request.user, "role", None)
    if not (request.user.is_superuser or role in {"STAFF_ADMIN", "SUPER_ADMIN"}):
        return JsonResponse({"detail": "You do not have permission to moderate reviews."}, status=403)

    review_id = request.POST.get("review_id")
    action = request.POST.get("action")
    if not review_id or action not in {"approve", "reject"}:
        return JsonResponse({"detail": "Choose a valid review action."}, status=400)

    from apps.reviews.models import Review

    review = Review.objects.filter(pk=review_id).first()
    if review is None:
        return JsonResponse({"detail": "Review not found."}, status=404)
    if review.status != Review.STATUS_PENDING:
        messages.warning(request, "Only pending reviews can be moderated.")
        return redirect(request.META.get("HTTP_REFERER") or reverse("admin:index"))

    review.status = (
        Review.STATUS_APPROVED if action == "approve" else Review.STATUS_REJECTED
    )
    review.moderated_by = request.user
    review.moderated_at = timezone.now()
    review.save(update_fields=["status", "moderated_by", "moderated_at", "updated_at"])
    messages.success(
        request,
        "Review approved and published." if action == "approve" else "Review rejected.",
    )
    return redirect(request.META.get("HTTP_REFERER") or reverse("admin:index"))


@csrf_protect
def lead_action(request):
    if request.method != "POST":
        return HttpResponseNotAllowed(["POST"])

    role = getattr(request.user, "role", None)
    is_platform_admin = request.user.is_superuser or role in {"STAFF_ADMIN", "SUPER_ADMIN"}
    if not (is_platform_admin or role == "SCHOOL_ADMIN"):
        return JsonResponse({"detail": "You do not have permission to update leads."}, status=403)

    kind = request.POST.get("kind")
    pk = request.POST.get("pk")
    action = request.POST.get("action")
    assignee_id = request.POST.get("assigned_to")

    if kind not in {"enquiry", "counselling"} or not pk or not action:
        return JsonResponse({"detail": "Invalid lead action."}, status=400)

    from apps.admissions.models import AdmissionEnquiry, CounsellingRequest
    from apps.users.models import User

    assigned_to = None
    if assignee_id:
        assigned_to = User.objects.filter(pk=assignee_id, is_active=True).first()
        if assigned_to is None:
            return JsonResponse({"detail": "The selected assignee is not available."}, status=400)

    if kind == "enquiry":
        queryset = AdmissionEnquiry.objects.all()
        if role == "SCHOOL_ADMIN":
            school_id = assigned_school_id(request.user)
            if school_id is None:
                return JsonResponse({"detail": "No school is assigned to this account."}, status=403)
            queryset = queryset.filter(school_id=school_id)
        lead = queryset.filter(pk=pk).first()
        if lead is None:
            return JsonResponse({"detail": "Lead not found."}, status=404)
        status_map = {
            "approve": "ASSIGNED",
            "reject": "CLOSED_LOST",
            "callback": "CALL_BACK",
            "assign": "ASSIGNED",
            "contacted": "IN_PROGRESS",
            "converted": "CONVERTED",
        }
        if action not in status_map:
            return JsonResponse({"detail": "Unsupported lead action."}, status=400)
        lead.status = status_map[action]
        if assigned_to is not None:
            lead.assigned_to = assigned_to
        lead.save(update_fields=["status", "assigned_to", "updated_at"])
        messages.success(request, f"Lead {lead.enquiry_code} updated to {lead.get_status_display()}.")
    else:
        queryset = CounsellingRequest.objects.all()
        if role == "SCHOOL_ADMIN":
            school_id = assigned_school_id(request.user)
            if school_id is None:
                return JsonResponse({"detail": "No school is assigned to this account."}, status=403)
            queryset = queryset.filter(preferred_school_id=school_id)
        lead = queryset.filter(pk=pk).first()
        if lead is None:
            return JsonResponse({"detail": "Counselling request not found."}, status=404)
        status_map = {
            "approve": "APPROVED",
            "reject": "REJECTED",
            "callback": "CALL_BACK",
            "assign": "ASSIGNED",
            "contacted": "CONTACTED",
            "converted": "CONVERTED",
        }
        if action not in status_map:
            return JsonResponse({"detail": "Unsupported counselling action."}, status=400)
        lead.status = status_map[action]
        if assigned_to is not None:
            lead.assigned_to = assigned_to
        lead.save(update_fields=["status", "assigned_to", "updated_at"])
        messages.success(request, f"Counselling request {lead.reference} updated to {lead.get_status_display()}.")

    return redirect(request.META.get("HTTP_REFERER") or reverse("admin:index"))


def build_stats():
    """Aggregate every admin-facing metric with a small, fixed number of queries."""
    from apps.admissions.models import AdmissionEnquiry, CounsellingRequest
    from apps.colleges.models import (
        College,
        CollegeProgram,
        CollegeSourceRecord,
    )
    from apps.dashboards.institution_counts import (
        build_institution_counts,
        institution_id_sets,
    )
    from apps.geography.models import City, Country, Location, State
    from apps.reviews.models import Review
    from apps.schools.models import (
        School,
        SchoolContentChange,
        SchoolPopularity,
        SchoolProfileChange,
        InstitutionFactSource,
        SchoolOwnership,
    )
    from apps.schools.querysets import school_verification_review_queryset
    from apps.users.models import User

    now = timezone.now()
    institution_identity = institution_id_sets()
    institution_counts = build_institution_counts(institution_identity)
    boarding_school_ids = institution_identity["category_ids"]["BOARDING_SCHOOLS"]
    boarding_schools = School.objects.filter(pk__in=boarding_school_ids)

    schools = boarding_schools.aggregate(
        total=Count("pk"),
        active=Count("pk", filter=Q(status=True)),
        verified=Count("pk", filter=Q(verification_status="VERIFIED")),
        pending_verification=Count("pk", filter=Q(verification_status="PENDING")),
        unverified=Count("pk", filter=Q(verification_status="UNVERIFIED")),
        admission_open=Count("pk", filter=Q(admission_open=True, status=True)),
    )
    colleges = College.objects.aggregate(
        total=Count("pk"),
        active=Count("pk", filter=Q(status=True)),
        verified=Count("pk", filter=Q(verification_status="VERIFIED")),
        pending=Count("pk", filter=Q(verification_status="PENDING")),
        unverified=Count("pk", filter=Q(verification_status="UNVERIFIED")),
        featured=Count("pk", filter=Q(is_featured=True)),
    )
    directory_schools = School.objects.aggregate(
        total=Count("pk"),
        verified=Count("pk", filter=Q(verification_status="VERIFIED")),
        pending=Count("pk", filter=Q(verification_status="PENDING")),
        featured=Count("pk", filter=Q(is_featured=True)),
    )
    claimed_schools = SchoolOwnership.objects.filter(
        is_active=True,
        school__isnull=False,
    ).count()
    claimed_colleges = SchoolOwnership.objects.filter(
        is_active=True,
        college__isnull=False,
    ).count()
    institution_category_counts = {
        "BOARDING_SCHOOLS": institution_counts["boarding_schools"],
        "MANAGEMENT_COLLEGES": institution_counts["management_colleges"],
        "ENGINEERING_COLLEGES": institution_counts["engineering_colleges"],
    }
    management_colleges = institution_category_counts["MANAGEMENT_COLLEGES"]
    engineering_colleges = institution_category_counts["ENGINEERING_COLLEGES"]
    total_institutions = institution_counts["total"]
    academic_programs = CollegeProgram.objects.count()
    imported_records = (
        CollegeSourceRecord.objects.count()
        + InstitutionFactSource.objects.count()
    )
    verification_queue_count = school_verification_review_queryset(
        boarding_schools
    ).count()

    reviews = Review.objects.aggregate(
        total=Count("pk"),
        pending=Count("pk", filter=Q(status=Review.STATUS_PENDING)),
        published=Count("pk", filter=Q(status=Review.STATUS_PUBLISHED)),
        average=Avg("rating"),
    )

    enquiries = AdmissionEnquiry.objects.aggregate(
        total=Count("pk"),
        new=Count("pk", filter=Q(status="NEW")),
        converted=Count("pk", filter=Q(status="CONVERTED")),
        urgent=Count("pk", filter=Q(priority="URGENT")),
        this_month=Count("pk", filter=Q(created_at__gte=now.replace(day=1, hour=0, minute=0, second=0, microsecond=0))),
    )

    counselling = CounsellingRequest.objects.aggregate(
        total=Count("pk"),
        new=Count("pk", filter=Q(status="NEW")),
        assigned=Count("pk", filter=Q(status="ASSIGNED")),
        callback=Count("pk", filter=Q(status="CALL_BACK")),
        converted=Count("pk", filter=Q(status="CONVERTED")),
    )

    users = User.objects.aggregate(
        total=Count("pk"),
        active=Count("pk", filter=Q(is_active=True)),
        staff=Count("pk", filter=Q(is_staff=True)),
    )
    role_counts = {
        row["role"]: row["n"] for row in User.objects.values("role").annotate(n=Count("pk"))
    }

    gaps = boarding_schools.aggregate(
        missing_logo=Count("pk", filter=Q(school_logo_url="") | Q(school_logo_url__isnull=True)),
        missing_cover=Count("pk", filter=Q(school_image_url="") | Q(school_image_url__isnull=True)),
        missing_about=Count("pk", filter=Q(about="") | Q(about__isnull=True)),
        missing_locality=Count("pk", filter=Q(location__isnull=True)),
    )
    day_boarding = {
        row["school_types__type_code"]: row["total"]
        for row in boarding_schools.values("school_types__type_code").annotate(total=Count("pk", distinct=True))
        if row["school_types__type_code"]
    }

    cards = [
        _card("Total institutions", total_institutions, "schools_school_changelist", "brand", f"{schools['total']} schools and {colleges['total']} colleges"),
        _card("Boarding schools", institution_category_counts["BOARDING_SCHOOLS"], "schools_school_changelist", "brand"),
        _card("Management colleges", management_colleges, "colleges_college_changelist", "info"),
        _card("Engineering colleges", engineering_colleges, "colleges_college_changelist", "info"),
        _card("Verified institutions", institution_counts["verified"], "schools_school_changelist", "info"),
        _card("Unverified institutions", institution_counts["unverified"], "colleges_college_changelist", "warn"),
        _card("Pending verification", institution_counts["pending"], "schools_school_changelist", "warn"),
        _card("Cross-model duplicate IDs", institution_counts["cross_model_duplicates"], None, "warn", "Same migrated institution in School and College tables"),
        _card("Unclassified institutions", institution_counts["unclassified"], None, "warn", "No recognized directory category is assigned"),
        _card("Multi-category institutions", institution_counts["multi_category"], None, "info", "Category totals can overlap"),
        _card("Academic programs", academic_programs, "colleges_collegeprogram_changelist", "brand"),
        _card("Imported source records", imported_records, "colleges_collegesourcerecord_changelist", "info"),
        _card("Total Schools", schools["total"], "schools_school_changelist", "info", f"{schools['active']} active"),
        _card("Day schools", day_boarding.get("DAY", 0), "schools_school_changelist", "info", "Type filter is in the school list"),
        _card("Boarding schools", day_boarding.get("FULL-BOARDING", day_boarding.get("BOARDING", 0)), "schools_school_changelist", "brand"),
        _card("Day boarding", day_boarding.get("DAY-BOARDING", 0), "schools_school_changelist", "brand"),
        _card("Verified schools", schools["verified"], "schools_school_changelist", "info", "Approved for public search"),
        _card("Schools awaiting verification", verification_queue_count, "schools_school_verification_queue", "warn", "Includes unreviewed imports"),
        _card("Unverified schools", schools["unverified"], "schools_school_changelist", "warn", "Not yet submitted or rejected"),
        _card("Missing logos", gaps["missing_logo"], "schools_school_changelist", "warn", "Open the missing-logo filter", "profile_gap=logo"),
        _card("Missing cover photos", gaps["missing_cover"], "schools_school_changelist", "warn", "Open the missing-cover filter", "profile_gap=cover"),
        _card("Missing descriptions", gaps["missing_about"], "schools_school_changelist", "warn", "Open the missing-description filter", "profile_gap=about"),
        _card("Missing locality", gaps["missing_locality"], "schools_school_changelist", "warn", "Open the missing-locality filter", "profile_gap=locality"),
        _card("New Enquiries", enquiries["new"], "admissions_admissionenquiry_changelist", "brand", f"{enquiries['total']} total"),
        _card("New counselling requests", counselling["new"], "admissions_counsellingrequest_changelist", "warn", f"{counselling['total']} total"),
        _card("Counselling call backs", counselling["callback"], "admissions_counsellingrequest_changelist", "info", "Call-back schedule"),
        _card("Featured schools", boarding_schools.filter(is_featured=True).count(), "schools_school_changelist", "brand", "Featured directory", "is_featured__exact=1"),
        _card("Active Users", users["active"], "users_user_changelist", "info", f"{role_counts.get('PARENT', 0)} parents"),
        _card("School administrators", role_counts.get("SCHOOL_ADMIN", 0), "users_user_changelist", "info"),
        _card("Pending Reviews", reviews["pending"], "reviews_review_changelist", "warn", "Awaiting moderation"),
    ]

    institution_category_distribution = [
        {
            "label": "Boarding Schools",
            "value": institution_category_counts["BOARDING_SCHOOLS"],
        },
        {
            "label": "Management Colleges",
            "value": management_colleges,
        },
        {
            "label": "Engineering Colleges",
            "value": engineering_colleges,
        },
        {
            "label": "Unclassified",
            "value": institution_counts["unclassified"],
        },
    ]

    unique_school_records = School.objects.exclude(
        pk__in=College.objects.values("pk")
    )
    state_counts = {}
    for row in unique_school_records.exclude(state__isnull=True).values(
        "state__state_name"
    ).annotate(value=Count("pk")).order_by("-value"):
        label = row["state__state_name"]
        if label:
            state_counts[label] = state_counts.get(label, 0) + row["value"]
    for row in College.objects.exclude(state__isnull=True).values(
        "state__state_name"
    ).annotate(value=Count("pk")).order_by("-value"):
        label = row["state__state_name"]
        if label:
            state_counts[label] = state_counts.get(label, 0) + row["value"]
    institution_state_distribution = [
        {"label": label, "value": value}
        for label, value in sorted(
            state_counts.items(), key=lambda item: (-item[1], item[0])
        )[:10]
    ]

    city_counts = {}
    for row in unique_school_records.exclude(city__isnull=True).values(
        "city__city_name"
    ).annotate(value=Count("pk")).order_by("-value"):
        label = row["city__city_name"]
        if label:
            city_counts[label] = city_counts.get(label, 0) + row["value"]
    for row in College.objects.exclude(city__isnull=True).values(
        "city__city_name"
    ).annotate(value=Count("pk")).order_by("-value"):
        label = row["city__city_name"]
        if label:
            city_counts[label] = city_counts.get(label, 0) + row["value"]
    institution_city_distribution = [
        {"label": label, "value": value}
        for label, value in sorted(
            city_counts.items(), key=lambda item: (-item[1], item[0])
        )[:10]
    ]

    weekly_counts = {}
    start_week = (now - timedelta(days=7 * 7)).replace(
        hour=0, minute=0, second=0, microsecond=0
    )
    for queryset in (
        unique_school_records,
        College.objects.all(),
    ):
        rows = (
            queryset.filter(created_at__gte=start_week)
            .annotate(bucket=TruncWeek("created_at"))
            .values("bucket")
            .annotate(value=Count("pk"))
        )
        for row in rows:
            if row["bucket"]:
                key = row["bucket"].strftime("%Y-%m-%d")
                weekly_counts[key] = weekly_counts.get(key, 0) + row["value"]
    weekly_institution_additions = []
    cursor = (start_week - timedelta(days=start_week.weekday()))
    for index in range(8):
        key = cursor.strftime("%Y-%m-%d")
        weekly_institution_additions.append({
            "label": cursor.strftime("%d %b"),
            "value": weekly_counts.get(key, 0),
        })
        cursor += timedelta(days=7)
    weekly_peak = max(
        [item["value"] for item in weekly_institution_additions] + [1]
    )
    for item in weekly_institution_additions:
        item["pct"] = max(4, round(item["value"] / weekly_peak * 100))

    import_counts = {}
    for model in (CollegeSourceRecord, InstitutionFactSource):
        rows = (
            model.objects.filter(created_at__gte=now.replace(
                day=1, hour=0, minute=0, second=0, microsecond=0
            ) - timedelta(days=185))
            .annotate(bucket=TruncMonth("created_at"))
            .values("bucket")
            .annotate(value=Count("pk"))
        )
        for row in rows:
            if row["bucket"]:
                key = row["bucket"].strftime("%Y-%m")
                import_counts[key] = import_counts.get(key, 0) + row["value"]
    monthly_import_activity = []
    month_cursor = now.replace(
        day=1, hour=0, minute=0, second=0, microsecond=0
    )
    for _ in range(TREND_MONTHS - 1):
        month_cursor = (month_cursor - timedelta(days=1)).replace(day=1)
    for _ in range(TREND_MONTHS):
        key = month_cursor.strftime("%Y-%m")
        monthly_import_activity.append({
            "label": month_cursor.strftime("%b"),
            "value": import_counts.get(key, 0),
        })
        month_cursor = (month_cursor + timedelta(days=32)).replace(day=1)
    import_peak = max(
        [item["value"] for item in monthly_import_activity] + [1]
    )
    for item in monthly_import_activity:
        item["pct"] = max(4, round(item["value"] / import_peak * 100))

    program_distribution = [
        {
            "label": dict(CollegeProgram.LEVEL_CHOICES).get(row["degree_level"], row["degree_level"] or "Unclassified"),
            "value": row["value"],
        }
        for row in (
            CollegeProgram.objects.exclude(degree_level="")
            .values("degree_level")
            .annotate(value=Count("pk"))
            .order_by("-value")
        )
    ]
    institution_verification = [
        {"label": "Verified", "value": institution_counts["verified"]},
        {"label": "Pending", "value": institution_counts["pending"]},
        {"label": "Unverified", "value": institution_counts["unverified"]},
    ]

    coverage = [
        {"label": "Published reviews", "value": reviews["published"]},
        {"label": "Average rating", "value": f"{reviews['average']:.2f}" if reviews["average"] else "\u2014"},
        {"label": "Urgent enquiries", "value": enquiries["urgent"]},
        {"label": "Converted enquiries", "value": enquiries["converted"]},
        {"label": "Verified schools", "value": schools["verified"]},
        {"label": "Staff accounts", "value": users["staff"]},
        {"label": "Countries", "value": Country.objects.count()},
        {"label": "States", "value": State.objects.count()},
        {"label": "Cities", "value": City.objects.count()},
        {"label": "Locations", "value": Location.objects.count()},
    ]

    role_labels = dict(User.ROLE_CHOICES)
    role_total = users["total"] or 1
    roles = [
        {
            "label": role_labels.get(role, role),
            "value": count,
            "pct": round(count / role_total * 100),
        }
        for role, count in sorted(role_counts.items(), key=lambda item: -item[1])
    ]

    staff_users = list(
        User.objects.filter(is_active=True, role__in=(User.ROLE_STAFF_ADMIN, User.ROLE_SUPER_ADMIN))
        .order_by("first_name", "username")
        .values("pk", "first_name", "last_name", "username")[:30]
    )

    recent_enquiries = list(
        AdmissionEnquiry.objects.select_related("school")
        .prefetch_related("school__school_types")
        .order_by("-created_at")
        .values(
            "enquiry_id",
            "enquiry_code",
            "school__school_name",
            "school__city__city_name",
            "status",
            "created_at",
            "guest_full_name",
            "guest_phone",
            "guest_email",
        )[:8]
    )
    for enquiry in recent_enquiries:
        enquiry["url"] = reverse(
            "admin:admissions_admissionenquiry_change",
            args=[enquiry["enquiry_id"]],
        )
    recent_reviews = [
        {**row, "url": reverse("admin:reviews_review_change", args=[row["review_id"]])}
        for row in Review.objects.filter(status=Review.STATUS_PENDING)
        .select_related("school")
        .order_by("-created_at")
        .values("review_id", "school__school_name", "rating", "author_name", "created_at")[:6]
    ]
    recent_counselling = []
    for request in (
        CounsellingRequest.objects.select_related(
            "preferred_state", "preferred_country", "preferred_school"
        )
        .prefetch_related("preferred_cities", "school_types")
        .order_by("-created_at")[:8]
    ):
        types = {item.type_code for item in request.school_types.all()}
        category = (
            "Boarding"
            if types & {"FULL-BOARDING", "BOARDING", "DAY-BOARDING"}
            else "Day school"
        )
        location = request.home_city or (
            request.preferred_cities.all()[0].city_name
            if request.preferred_cities.exists()
            else (request.preferred_state.state_name if request.preferred_state_id else "")
        )
        recent_counselling.append({
            "reference": str(request.reference),
            "parent_name": request.parent_name,
            "email": request.email or "—",
            "phone": request.phone,
            "status": request.status,
            "status_label": request.get_status_display(),
            "category": category,
            "location": location or "—",
            "created_at": request.created_at,
            "pk": str(request.pk),
        })

    pending = verification_queue_count
    school_total = schools["total"] or 1
    review_total = reviews["total"] or 1
    pending_school_changes = (
        SchoolProfileChange.objects.filter(
            status=SchoolProfileChange.STATUS_PENDING
        ).count()
        + SchoolContentChange.objects.filter(
            status=SchoolContentChange.STATUS_PENDING
        ).count()
    )
    quick_links = [
        {
            "label": "Verify schools",
            "hint": f"{pending} waiting" if pending else "Queue is clear",
            "url": reverse("admin:schools_school_verification_queue"),
        },
        {
            "label": "Review school changes",
            "hint": f"{pending_school_changes} waiting" if pending_school_changes else "Queue is clear",
            "url": reverse("admin:schools_school_profile_review_queue"),
        },
        {
            "label": "Review enquiries",
            "hint": f"{enquiries['new']} new",
            "url": reverse("admin:admissions_admissionenquiry_changelist"),
        },
        {
            "label": "Handle counselling requests",
            "hint": f"{counselling['new']} new",
            "url": reverse("admin:admissions_counsellingrequest_changelist"),
        },
        {
            "label": "Moderate reviews",
            "hint": f"{reviews['pending']} pending",
            "url": reverse("admin:reviews_review_changelist"),
        },
        {
            "label": "Manage schools",
            "hint": f"{schools['verified']} verified",
            "url": reverse("admin:schools_school_changelist"),
        },
    ]

    return {
        "generated_at": now,
        "cards": cards,
        "quick_links": quick_links,
        "coverage": coverage,
        "total_institutions": total_institutions,
        "institution_counts": institution_counts,
        "management_colleges": management_colleges,
        "engineering_colleges": engineering_colleges,
        "academic_programs": academic_programs,
        "imported_records": imported_records,
        "institution_category_distribution": institution_category_distribution,
        "institution_state_distribution": institution_state_distribution,
        "institution_city_distribution": institution_city_distribution,
        "weekly_institution_additions": weekly_institution_additions,
        "monthly_import_activity": monthly_import_activity,
        "institution_verification": institution_verification,
        "program_distribution": program_distribution,
        "roles": roles,
        "staff_users": staff_users,
        "verification": {
            "verified": schools["verified"],
            "pending": schools["pending_verification"],
            "awaiting": verification_queue_count,
            "unverified": schools["unverified"],
            "total": school_total,
            "verified_pct": round(schools["verified"] / school_total * 100),
            "pending_pct": round(schools["pending_verification"] / school_total * 100),
            "unverified_pct": round(schools["unverified"] / school_total * 100),
        },
        "review_status": [
            {
                "label": "Published",
                "value": reviews["published"],
                "pct": round(reviews["published"] / review_total * 100),
            },
            {
                "label": "Pending",
                "value": reviews["pending"],
                "pct": round(reviews["pending"] / review_total * 100),
            },
            {
                "label": "Rejected",
                "value": max(0, reviews["total"] - reviews["published"] - reviews["pending"]),
                "pct": round(
                    max(0, reviews["total"] - reviews["published"] - reviews["pending"])
                    / review_total
                    * 100
                ),
            },
        ],
        "months": _enquiry_trend(now),
        "total_reviews": reviews["total"],
        "pending_reviews": reviews["pending"],
        "total_counselling": counselling["total"],
        "new_counselling": counselling["new"],
        "popularity_rows": SchoolPopularity.objects.count(),
        "featured_schools": directory_schools["featured"],
        "school_total": directory_schools["total"],
        "school_approved_total": directory_schools["verified"],
        "school_pending_total": directory_schools["pending"],
        "school_claimed_total": claimed_schools,
        "college_total": colleges["total"],
        "college_approved_total": colleges["verified"],
        "college_pending_total": colleges["pending"],
        "featured_colleges": colleges["featured"],
        "college_claimed_total": claimed_colleges,
        "enquiry_new": enquiries["new"],
        "recent_enquiries": recent_enquiries,
        "recent_reviews": recent_reviews,
        "recent_counselling": recent_counselling,
        "recent_schools": list(
            boarding_schools.select_related("country", "state", "city")
            .prefetch_related("school_types")
            .order_by("-created_at")[:6]
        ),
        "recent_colleges": list(
            College.objects.select_related("state", "city")
            .order_by("-created_at")[:6]
        ),
        "recent_admin_activity": list(
            LogEntry.objects.select_related("user", "content_type")
            .order_by("-action_time")[:8]
        ),
        "pending_colleges": list(
            College.objects.filter(
                verification_status__in=("UNVERIFIED", "PENDING")
            ).select_related("state", "city").order_by("-created_at")[:50]
        ),
        "section_schools": [
            {
                "object": school,
                "school_name": school.school_name,
                "school_code": school.school_code,
                "city_name": school.city.city_name,
                "state_name": school.state.state_name,
                "verification_status": school.verification_status,
                "public_url": public_school_url(school) if school.status and school.verification_status == "VERIFIED" else "",
            }
            for school in boarding_schools.select_related("country", "state", "city")
            .prefetch_related("school_types")
            .order_by("-created_at")[:50]
        ],
        "approved_schools": [
            {
                "object": school,
                "school_name": school.school_name,
                "school_code": school.school_code,
                "city_name": school.city.city_name,
                "state_name": school.state.state_name,
                "published_at": school.published_at,
                "public_url": public_school_url(school),
            }
            for school in boarding_schools.filter(verification_status="VERIFIED")
            .select_related("country", "state", "city")
            .order_by("-published_at", "-created_at")[:50]
        ],
        "pending_schools": [
            {
                "object": school,
                "school_name": school.school_name,
                "school_code": school.school_code,
                "city_name": school.city.city_name,
                "state_name": school.state.state_name,
                "verification_status": school.verification_status,
            }
            for school in school_verification_review_queryset(boarding_schools)
            .select_related("country", "state", "city")
            .order_by("-created_at")[:50]
        ],
        "featured_schools_list": [
            {
                "object": school,
                "school_name": school.school_name,
                "school_code": school.school_code,
                "city_name": school.city.city_name,
                "state_name": school.state.state_name,
                "verification_status": school.verification_status,
                "public_url": public_school_url(school) if school.status and school.verification_status == "VERIFIED" else "",
            }
            for school in boarding_schools.filter(is_featured=True)
            .select_related("country", "state", "city")
            .order_by("-published_at", "-created_at")[:50]
        ],
        "popular_schools": list(
            SchoolPopularity.objects.select_related(
                "school",
                "school__country",
                "school__state",
                "school__city",
            )
            .order_by("-popularity_score", "-unique_school_views", "school__school_name")[:50]
        ),
        "section_reviews": [
            {
                **row,
                "school": {"school_name": row["school__school_name"]},
                "display_name": row["author_name"] or "Anonymous",
            }
            for row in (
            Review.objects.select_related("school")
            .values(
                "review_id",
                "school__school_name",
                "rating",
                "status",
                "title",
                "body",
                "author_name",
                "created_at",
            )
            .order_by("-created_at")[:50]
            )
        ],
        "section_users": list(
            User.objects.order_by("-date_joined")[:50]
        ),
    }


CLOSED_LEAD_STATUSES = ("CONVERTED", "CLOSED_LOST", "SPAM")


def _lead_parent_name(lead):
    if lead.parent_profile_id and lead.parent_profile.user_id:
        user = lead.parent_profile.user
        return user.get_full_name().strip() or user.username
    return lead.guest_full_name or "—"


def _lead_phone(lead):
    if lead.parent_profile_id and lead.parent_profile.user_id:
        return lead.parent_profile.user.phone or "—"
    return lead.guest_phone or "—"


def _lead_email(lead):
    if lead.parent_profile_id and lead.parent_profile.user_id:
        return lead.parent_profile.user.email or "—"
    return lead.guest_email or "—"


def school_admin_menu(request):
    """Sidebar for a school administrator: their school and the records they can change."""
    school_id = assigned_school_id(request.user)
    school_url = reverse("admin:schools_school_change", args=[school_id])
    from apps.schools.models import School

    school = (
        School.objects.select_related("country", "state", "city")
        .filter(pk=school_id)
        .first()
    )
    entries = [
        ("School profile", school_url, None),
        ("Leads", reverse("admin:admissions_admissionenquiry_changelist"), None),
        ("Facilities", _school_workspace_section_url("facilities", school, campus="ACADEMIC"), None),
        ("Grades", _school_workspace_section_url("grades", school, grade_group="EARLY"), None),
        ("Fees & admissions", _school_workspace_section_url("fees", school), None),
        ("Photographs", _school_workspace_section_url("photographs", school), None),
        ("Brochure & documents", _school_workspace_section_url("documents", school), None),
        ("Reviews", _school_workspace_section_url("reviews", school), None),
        ("Subscription plans", _school_subscription_section_url(school, "plans"), None),
        ("My plan", _school_subscription_section_url(school, "plan"), None),
        ("Payment history", _school_subscription_section_url(school, "payments"), None),
    ]
    if school and school.status and school.verification_status == "VERIFIED":
        entries.insert(1, ("View in public site", public_school_url(school), None))
    else:
        entries.insert(1, ("Public profile status", school_url, None))
    return [{
        "name": "Your school",
        "app_label": "school_admin",
        "app_url": _school_workspace_section_url("overview", school),
        "has_module_perms": True,
        "models": [
            {
                "name": name,
                "object_name": name,
                "perms": {"add": add_url is not None, "change": True, "delete": False, "view": True},
                "admin_url": admin_url,
                "add_url": add_url,
                "view_only": False,
            }
            for name, admin_url, add_url in entries
        ],
    }]


def _school_workspace_section_url(section, school=None, **params):
    section_slug = slugify(section) or "overview"
    if school is None:
        return reverse(
            "admin:school_workspace_select",
            kwargs={"section_slug": section_slug},
        )
    school_slug = slugify(school.slug or school.school_name)
    subsection = params.get("campus") or params.get("grade_group")
    if subsection:
        return reverse(
            "admin:school_workspace_subsection",
            kwargs={
                "school_slug": school_slug,
                "section_slug": section_slug,
                "subsection_slug": slugify(str(subsection)),
            },
        )
    return reverse(
        "admin:school_workspace_section",
        kwargs={"school_slug": school_slug, "section_slug": section_slug},
    )


def _school_subscription_section_url(school, section):
    if school is None:
        return reverse("admin:school_subscriptions")
    return reverse(
        "admin:school_subscription_section",
        kwargs={
            "school_slug": slugify(school.slug or school.school_name),
            "section_slug": slugify(section),
        },
    )


def _school_workspace_redirect(request, section, **params):
    from apps.schools.models import School

    assigned_id = assigned_school_id(request.user)
    school_slug = getattr(request.resolver_match, "kwargs", {}).get("school_slug")
    school = (
        School.objects.filter(slug=school_slug).first()
        if school_slug
        else School.objects.filter(
            pk=assigned_id
            or request.POST.get("school_id")
            or request.GET.get("school_id")
        ).first()
    )
    if assigned_id is not None:
        school = School.objects.filter(pk=assigned_id).first()
    return redirect(_school_workspace_section_url(section, school, **params))


def _apply_campus_choice(request, school):
    """Same Yes/No campus control as the school admin frontend."""
    from apps.schools.models import Facility, SchoolContentChange, SchoolFacility

    action = request.POST.get("campus_action")
    group = (request.POST.get("campus") or "ACADEMIC").upper()
    allowed = {key for key, _label, _hint in CAMPUS_GROUPS}
    if action not in {"yes", "no"} or group not in allowed:
        messages.error(request, "Choose Yes or No for a campus facility.")
        return _school_workspace_redirect(request, "facilities")
    facility = Facility.objects.filter(pk=request.POST.get("facility") or "", status=True, category__iexact=group).first()
    if facility is None:
        messages.error(request, "That facility is not in this campus group.")
    elif action == "yes":
        existing = SchoolFacility.objects.filter(
            school=school, facility=facility
        ).first()
        submit_school_content_change(
            school,
            request.user,
            SchoolContentChange.TYPE_FACILITY,
            f"FACILITY:{facility.pk}",
            {
                "facility_id": str(facility.pk),
                "available": True,
                "quantity_or_capacity": (
                    existing.quantity_or_capacity if existing else None
                ),
                "description": existing.description if existing else "",
            },
            target_id=facility.pk,
        )
        messages.success(
            request,
            f"{facility.facility_name} was sent for Super Admin approval.",
        )
    else:
        submit_school_content_change(
            school,
            request.user,
            SchoolContentChange.TYPE_FACILITY,
            f"FACILITY:{facility.pk}",
            {"facility_id": str(facility.pk)},
            action=SchoolContentChange.ACTION_DELETE,
            target_id=facility.pk,
        )
        messages.success(
            request,
            f"Removing {facility.facility_name} was sent for Super Admin approval.",
        )
    return _school_workspace_redirect(request, "facilities", campus=group)


def _apply_grade_choice(request, school):
    """Add or remove a grade on the school profile, mirroring the frontend grades panel."""
    from apps.schools.models import Grade, SchoolContentChange, SchoolGrade

    action = request.POST.get("grade_action")
    if action == "add":
        raw_grade_ids = (request.POST.get("grade") or "").split(",")
        try:
            grade_ids = [uuid.UUID(value) for value in raw_grade_ids]
        except (ValueError, TypeError, AttributeError):
            grade_ids = []
        if not grade_ids or len(set(grade_ids)) != len(grade_ids):
            messages.error(request, "Choose a grade from the list.")
        else:
            grades = list(
                Grade.objects.filter(pk__in=grade_ids, status=True).order_by("sort_order")
            )
            if len(grades) != len(grade_ids):
                messages.error(request, "Choose a grade from the list.")
            else:
                seats, invalid = _clean_seats(request.POST.get("seats_available"))
                if invalid:
                    messages.error(request, "Seats must be a whole number.")
                else:
                    with transaction.atomic():
                        for grade in grades:
                            existing = SchoolGrade.objects.filter(
                                school=school, grade=grade
                            ).first()
                            submit_school_content_change(
                                school,
                                request.user,
                                SchoolContentChange.TYPE_GRADE,
                                f"GRADE:{grade.pk}",
                                {
                                    "grade_id": str(grade.pk),
                                    "seats_available": seats,
                                    "entry_age_min": (
                                        existing.entry_age_min if existing else None
                                    ),
                                    "entry_age_max": (
                                        existing.entry_age_max if existing else None
                                    ),
                                    "is_active": True,
                                },
                                target_id=grade.pk,
                            )
                    label = (
                        "Pre-Nursery/Nursery"
                        if all(_is_early_combined_grade(grade) for grade in grades)
                        else ", ".join(grade.grade_name for grade in grades)
                    )
                    messages.success(
                        request,
                        f"{label} was sent for Super Admin approval.",
                    )
    elif action == "seats":
        row = SchoolGrade.objects.filter(
            pk=request.POST.get("school_grade") or "", school=school
        ).first()
        if row is None:
            messages.error(request, "That grade is not on this school.")
        else:
            seats, invalid = _clean_seats(request.POST.get("seats_available"))
            if invalid:
                messages.error(request, "Seats must be a whole number.")
            else:
                submit_school_content_change(
                    school,
                    request.user,
                    SchoolContentChange.TYPE_GRADE,
                    f"GRADE:{row.grade_id}",
                    {
                        "grade_id": str(row.grade_id),
                        "seats_available": seats,
                        "entry_age_min": row.entry_age_min,
                        "entry_age_max": row.entry_age_max,
                        "is_active": row.is_active,
                    },
                    target_id=row.grade_id,
                )
                messages.success(
                    request,
                    f"Seat changes for {row.grade.grade_name} were sent for Super Admin approval.",
                )
    elif action == "remove":
        row = SchoolGrade.objects.filter(
            pk=request.POST.get("school_grade") or "", school=school
        ).select_related("grade").first()
        if row is not None:
            submit_school_content_change(
                school,
                request.user,
                SchoolContentChange.TYPE_GRADE,
                f"GRADE:{row.grade_id}",
                {"grade_id": str(row.grade_id)},
                action=SchoolContentChange.ACTION_DELETE,
                target_id=row.grade_id,
            )
            messages.success(request, "Grade removal was sent for Super Admin approval.")
        else:
            messages.error(request, "That grade is not on this school.")
    else:
        messages.error(request, "Choose an action for the grade.")
    group = (request.POST.get("grade_group") or "PRIMARY").upper()
    if group not in {key for key, _label in GRADE_GROUPS}:
        group = "PRIMARY"
    return _school_workspace_redirect(request, "grades", grade_group=group)


def _apply_admission_resource(request, school):
    from apps.schools.models import SchoolAdmissionResource, SchoolContentChange

    action = request.POST.get("resource_action")
    if action == "remove":
        try:
            resource_id = uuid.UUID(request.POST.get("resource_id") or "")
        except (ValueError, TypeError):
            messages.error(request, "Choose a valid admission document.")
            return _school_workspace_redirect(request, "documents")
        resource = SchoolAdmissionResource.objects.filter(
            resource_id=resource_id,
            school=school,
            status=True,
        ).first()
        if resource:
            submit_school_content_change(
                school,
                request.user,
                SchoolContentChange.TYPE_RESOURCE,
                f"RESOURCE:{resource.resource_id}",
                {},
                action=SchoolContentChange.ACTION_DELETE,
                target_id=resource.resource_id,
            )
            messages.success(request, "Document removal was sent for Super Admin approval.")
        else:
            messages.error(request, "That document is not on this school.")
    elif action == "add":
        resource_type = request.POST.get("resource_type") or ""
        title = (request.POST.get("title") or "").strip()
        document_url = (request.POST.get("document_url") or "").strip()
        if resource_type not in dict(SchoolAdmissionResource.RESOURCE_TYPE_CHOICES):
            messages.error(request, "Choose a valid document type.")
        elif not title:
            messages.error(request, "Add a document title.")
        else:
            upload = request.FILES.get("file")
            if upload is not None and document_url:
                messages.error(request, "Choose a PDF upload or a document URL, not both.")
                return _school_workspace_redirect(request, "documents")
            if upload is not None:
                from apps.dashboards.school_ops import _store_school_document

                document_url, failure = _store_school_document(upload)
                if failure:
                    messages.error(
                        request,
                        str(failure.data.get("detail") or "The PDF could not be uploaded."),
                    )
                    return _school_workspace_redirect(request, "documents")
            elif document_url:
                try:
                    URLValidator(schemes=["http", "https"])(document_url)
                except DjangoValidationError:
                    messages.error(request, "Enter a valid public HTTP or HTTPS document URL.")
                    return _school_workspace_redirect(request, "documents")
            if not document_url:
                messages.error(request, "Add a PDF upload or a public document URL.")
            else:
                resource_id = uuid.uuid4()
                resource = SchoolAdmissionResource(
                    resource_id=resource_id,
                    school=school,
                    resource_type=resource_type,
                    title=title,
                    description=(request.POST.get("description") or "").strip(),
                    document_url=document_url,
                    sort_order=school.admission_resources.filter(
                        resource_type=resource_type
                    ).count(),
                )
                try:
                    resource.full_clean()
                except DjangoValidationError as exc:
                    messages.error(request, " ".join(exc.messages))
                else:
                    submit_school_content_change(
                        school,
                        request.user,
                        SchoolContentChange.TYPE_RESOURCE,
                        f"RESOURCE:{resource_id}",
                        {
                            "resource_type": resource_type,
                            "title": title,
                            "description": resource.description,
                            "document_url": document_url,
                            "sort_order": resource.sort_order,
                        },
                        target_id=resource_id,
                    )
                    messages.success(
                        request,
                        f"{title} was sent for Super Admin approval.",
                    )
    else:
        messages.error(request, "Choose an action for the admission document.")
    return _school_workspace_redirect(request, "documents")


def _fee_workspace_redirect(request):
    return _school_workspace_redirect(request, "fees")


def _fee_amount(raw, frequency):
    if raw in ("", None):
        if frequency in {"DYNAMIC", "BY_DISTANCE"}:
            return None
        raise DjangoValidationError("Enter an amount for this fee.")
    try:
        amount = Decimal(str(raw))
    except (InvalidOperation, ValueError):
        raise DjangoValidationError("Enter a valid fee amount.") from None
    if not amount.is_finite():
        raise DjangoValidationError("Enter a finite fee amount.")
    if amount < 0:
        raise DjangoValidationError("Fee amounts cannot be negative.")
    return amount


def _school_fee_structure(school, academic_year):
    from apps.fees.models import FeeStructure

    base_code = re.sub(
        r"[^A-Za-z0-9]+",
        "-",
        f"{school.school_code}-{academic_year.year_code}",
    ).strip("-").upper()[:40].rstrip("-") or "SCHOOL"
    structure_code = base_code
    suffix = 2
    while FeeStructure.objects.filter(structure_code=structure_code).exclude(
        school=school,
        academic_year=academic_year,
    ).exists():
        suffix_text = f"-{suffix}"
        structure_code = f"{base_code[:40 - len(suffix_text)].rstrip('-')}{suffix_text}"
        suffix += 1
    structure, _ = FeeStructure.objects.get_or_create(
        school=school,
        academic_year=academic_year,
        defaults={
            "structure_code": structure_code,
            "structure_name": f"{school.short_name or school.school_name} fees {academic_year.year_code}"[:200],
            "effective_from": academic_year.start_date,
            "effective_to": academic_year.end_date,
            "status": True,
            "published": False,
        },
    )
    return structure


def _apply_fee_action(request, school):
    from apps.fees.models import AcademicYear, FeeItem, FeeStructure
    from apps.schools.models import SchoolContentChange, SchoolGrade

    action = request.POST.get("fee_action")
    if action == "add":
        name = (request.POST.get("item_name") or "").strip()
        category = request.POST.get("item_category") or ""
        frequency = request.POST.get("payment_frequency") or ""
        stream = request.POST.get("stream") or ""
        if not name or len(name) > 200:
            messages.error(request, "Enter a fee name of 200 characters or fewer.")
            return _fee_workspace_redirect(request)
        if category not in dict(FeeItem.CATEGORY_CHOICES):
            messages.error(request, "Choose a fee category.")
            return _fee_workspace_redirect(request)
        if frequency not in dict(FeeItem.PAYMENT_FREQUENCY_CHOICES):
            messages.error(request, "Choose how often this fee is charged.")
            return _fee_workspace_redirect(request)
        if stream not in dict(FeeItem.STREAM_CHOICES) and stream:
            messages.error(request, "Choose a valid fee stream.")
            return _fee_workspace_redirect(request)
        try:
            amount = _fee_amount(request.POST.get("amount"), frequency)
        except DjangoValidationError as exc:
            messages.error(request, " ".join(exc.messages))
            return _fee_workspace_redirect(request)
        grade_id = request.POST.get("grade") or ""
        grade = None
        if grade_id:
            try:
                grade_id = uuid.UUID(grade_id)
            except (TypeError, ValueError):
                messages.error(request, "Choose a valid grade offered by this school.")
                return _fee_workspace_redirect(request)
            school_grade = SchoolGrade.objects.select_related("grade").filter(
                school=school,
                grade_id=grade_id,
                is_active=True,
                grade__status=True,
            ).first()
            if school_grade is None:
                messages.error(request, "Choose a valid grade offered by this school.")
                return _fee_workspace_redirect(request)
            grade = school_grade.grade
        academic_year_id = request.POST.get("academic_year") or ""
        if academic_year_id:
            try:
                academic_year_id = uuid.UUID(academic_year_id)
            except (TypeError, ValueError):
                messages.error(request, "Choose a valid active academic year.")
                return _fee_workspace_redirect(request)
            academic_year = AcademicYear.objects.filter(
                pk=academic_year_id,
                status=True,
            ).first()
        else:
            academic_year = AcademicYear.objects.filter(status=True).order_by(
                "-is_current",
                "-start_date",
            ).first()
        if academic_year is None:
            messages.error(request, "Choose an active academic year before adding fees.")
            return _fee_workspace_redirect(request)
        structure = _school_fee_structure(school, academic_year)
        item_code = re.sub(r"[^A-Z0-9]+", "-", name.upper()).strip("-")[:24] or "FEE"
        suffix = 2
        while structure.fee_items.filter(
            item_code=item_code,
            grade=grade,
            school_type__isnull=True,
            stream=stream,
        ).exists():
            suffix_text = f"-{suffix}"
            item_code = f"{item_code[:30 - len(suffix_text)].rstrip('-')}{suffix_text}"
            suffix += 1
        pending_items = SchoolContentChange.objects.filter(
            school=school,
            content_type=SchoolContentChange.TYPE_FEE_ITEM,
            status=SchoolContentChange.STATUS_PENDING,
            payload__fee_structure_id=str(structure.pk),
            payload__item_code=item_code,
        )
        if stream:
            pending_items = pending_items.filter(payload__stream=stream)
        else:
            pending_items = pending_items.filter(
                Q(payload__stream="") | Q(payload__stream__isnull=True)
            )
        while pending_items.exists():
            suffix_text = f"-{suffix}"
            item_code = f"{item_code[:30 - len(suffix_text)].rstrip('-')}{suffix_text}"
            pending_items = SchoolContentChange.objects.filter(
                school=school,
                content_type=SchoolContentChange.TYPE_FEE_ITEM,
                status=SchoolContentChange.STATUS_PENDING,
                payload__fee_structure_id=str(structure.pk),
                payload__item_code=item_code,
            )
            if stream:
                pending_items = pending_items.filter(payload__stream=stream)
            else:
                pending_items = pending_items.filter(
                    Q(payload__stream="") | Q(payload__stream__isnull=True)
                )
            suffix += 1
        fee_item_id = uuid.uuid4()
        item = FeeItem(
            fee_item_id=fee_item_id,
            fee_structure=structure,
            item_code=item_code,
            item_name=name,
            item_category=category,
            payment_frequency=frequency,
            grade=grade,
            stream=stream,
            amount=amount,
            sort_order=structure.fee_items.count(),
        )
        try:
            item.full_clean()
        except DjangoValidationError as exc:
            messages.error(request, " ".join(exc.messages))
        else:
            submit_school_content_change(
                school,
                request.user,
                SchoolContentChange.TYPE_FEE_ITEM,
                f"FEE_ITEM:{fee_item_id}",
                {
                    "fee_structure_id": str(structure.pk),
                    "item_code": item.item_code,
                    "item_name": item.item_name,
                    "item_category": item.item_category,
                    "payment_frequency": item.payment_frequency,
                    "stream": item.stream,
                    "grade_id": str(item.grade_id) if item.grade_id else None,
                    "amount": str(item.amount) if item.amount is not None else None,
                    "is_refundable": item.is_refundable,
                    "description": item.description,
                    "sort_order": item.sort_order,
                },
                target_id=fee_item_id,
            )
            messages.success(
                request,
                f"{name} was sent for Super Admin approval.",
            )
    elif action in {"update", "delete"}:
        try:
            fee_item_id = uuid.UUID(request.POST.get("fee_item_id") or "")
        except (TypeError, ValueError):
            messages.error(request, "Choose a valid fee item.")
            return _fee_workspace_redirect(request)
        item = FeeItem.objects.select_related("fee_structure").filter(
            fee_item_id=fee_item_id,
            fee_structure__school=school,
        ).first()
        if item is None:
            messages.error(request, "That fee item is not on this school.")
            return _fee_workspace_redirect(request)
        if action == "delete":
            submit_school_content_change(
                school,
                request.user,
                SchoolContentChange.TYPE_FEE_ITEM,
                f"FEE_ITEM:{item.fee_item_id}",
                {},
                action=SchoolContentChange.ACTION_DELETE,
                target_id=item.fee_item_id,
            )
            messages.success(request, "Fee item removal was sent for Super Admin approval.")
        else:
            name = (request.POST.get("item_name") or "").strip()
            if "stream" in request.POST:
                item.stream = request.POST.get("stream") or ""
            if not name or len(name) > 200:
                messages.error(request, "Enter a fee name of 200 characters or fewer.")
                return _fee_workspace_redirect(request)
            try:
                item.amount = _fee_amount(request.POST.get("amount"), item.payment_frequency)
            except DjangoValidationError as exc:
                messages.error(request, " ".join(exc.messages))
                return _fee_workspace_redirect(request)
            item.item_name = name
            try:
                item.full_clean()
            except DjangoValidationError as exc:
                messages.error(request, " ".join(exc.messages))
            else:
                submit_school_content_change(
                    school,
                    request.user,
                    SchoolContentChange.TYPE_FEE_ITEM,
                    f"FEE_ITEM:{item.fee_item_id}",
                    {
                        "fee_structure_id": str(item.fee_structure_id),
                        "item_code": item.item_code,
                        "item_name": item.item_name,
                        "item_category": item.item_category,
                        "payment_frequency": item.payment_frequency,
                        "stream": item.stream,
                        "grade_id": str(item.grade_id) if item.grade_id else None,
                        "amount": str(item.amount) if item.amount is not None else None,
                        "is_refundable": item.is_refundable,
                        "description": item.description,
                        "sort_order": item.sort_order,
                    },
                    target_id=item.fee_item_id,
                )
                messages.success(
                    request,
                    f"Fee changes for {name} were sent for Super Admin approval.",
                )
    elif action in {"publish", "unpublish"}:
        try:
            structure_id = uuid.UUID(request.POST.get("fee_structure_id") or "")
        except (TypeError, ValueError):
            messages.error(request, "Choose a valid fee structure.")
            return _fee_workspace_redirect(request)
        structure = FeeStructure.objects.filter(
            fee_structure_id=structure_id,
            school=school,
        ).first()
        if structure is None:
            messages.error(request, "That fee structure is not on this school.")
            return _fee_workspace_redirect(request)
        publish = action == "publish"
        pending_fee_items = SchoolContentChange.objects.filter(
            school=school,
            content_type=SchoolContentChange.TYPE_FEE_ITEM,
            status=SchoolContentChange.STATUS_PENDING,
            payload__fee_structure_id=str(structure.pk),
        ).values_list("payload", flat=True)
        has_pending_amount = any(
            item_payload.get("amount") not in (None, "")
            for item_payload in pending_fee_items
        )
        if (
            publish
            and not structure.fee_items.exclude(amount__isnull=True).exists()
            and not has_pending_amount
        ):
            messages.error(request, "Add at least one fee amount before publishing.")
            return _fee_workspace_redirect(request)
        submit_school_content_change(
            school,
            request.user,
            SchoolContentChange.TYPE_FEE_STRUCTURE,
            f"FEE_STRUCTURE:{structure.fee_structure_id}",
            {"published": publish},
            action=SchoolContentChange.ACTION_PUBLISH,
            target_id=structure.fee_structure_id,
        )
        messages.success(
            request,
            "Fee publication request sent for Super Admin approval."
            if publish
            else "Fee unpublishing request sent for Super Admin approval.",
        )
    else:
        messages.error(request, "Choose an action for fees.")
    return _fee_workspace_redirect(request)


def _clean_seats(raw):
    """Returns (seats, invalid). Blank means 'not recorded', which is allowed."""
    if raw in ("", None):
        return None, False
    try:
        value = int(raw)
    except (TypeError, ValueError):
        return None, True
    if value < 0:
        return None, True
    return value, False


def school_workspace(request, school_slug=None, section_slug=None, subsection_slug=None):
    """Workspace for school administrators and platform staff managing a school."""
    from apps.admissions.models import AdmissionEnquiry
    from apps.reviews.models import Review
    from apps.schools.completeness import build_profile_completion
    from apps.schools.models import (
        Facility,
        Grade,
        School,
        SchoolAdmissionResource,
        SchoolContentChange,
        SchoolGrade,
        SchoolProfileChange,
    )

    assigned_id = assigned_school_id(request.user)
    if assigned_id is not None:
        school_id = assigned_id
    elif request.user.is_staff or request.user.is_superuser:
        if school_slug:
            school_id = School.objects.filter(slug=school_slug).values_list("pk", flat=True).first()
        else:
            school_id = request.POST.get("school_id") if request.method == "POST" else request.GET.get("school_id")
    else:
        return redirect("admin:index")

    active_section = slugify(section_slug or request.GET.get("section") or "overview")
    selection_section = (
        active_section if active_section in {"facilities", "grades"} else "facilities"
    )
    if request.method == "POST" and not school_slug and school_id:
        try:
            selected_school = School.objects.filter(
                pk=uuid.UUID(str(school_id))
            ).first()
        except (TypeError, ValueError, AttributeError):
            selected_school = None
        if selected_school is None:
            messages.error(request, "Select a valid school to manage.")
        else:
            return redirect(
                _school_workspace_section_url(selection_section, selected_school)
            )
    if not school_id:
        if not section_slug and request.GET.get("section") in {"facilities", "grades"}:
            return redirect(
                "admin:school_workspace_select",
                section_slug=selection_section,
            )
        if active_section not in {"facilities", "grades"}:
            return redirect("admin:index")
        schools = School.objects.select_related("city", "state").order_by("school_name")
        school_choices = [
            {
                "school": row,
                "facilities_url": _school_workspace_section_url("facilities", row),
                "grades_url": _school_workspace_section_url("grades", row),
            }
            for row in schools
        ]
        return render(
            request,
            "admin/school_workspace_select.html",
            {
                **admin.site.each_context(request),
                "title": "Choose a school",
                "section": selection_section,
                "school_choices": school_choices,
            },
        )

    try:
        school_id = uuid.UUID(str(school_id))
    except (TypeError, ValueError, AttributeError):
        messages.error(request, "Select a valid school to manage.")
        return render(
            request,
            "admin/school_workspace_select.html",
            {
                **admin.site.each_context(request),
                "title": "Choose a school",
                "section": selection_section,
                "school_choices": [
                    {
                        "school": row,
                        "facilities_url": _school_workspace_section_url("facilities", row),
                        "grades_url": _school_workspace_section_url("grades", row),
                    }
                    for row in School.objects.select_related("city", "state").order_by("school_name")
                ],
            },
        )

    school = (
        School.objects.select_related("country", "city", "state")
        .prefetch_related(
            "school_types",
            "boards",
            "school_grades",
            "school_facilities__facility",
            "photos",
            "admission_resources",
            "fee_structures__academic_year",
            "fee_structures__fee_items__grade",
        )
        .filter(pk=school_id)
        .first()
    )
    if school is None:
        messages.error(request, "Select a valid school to manage.")
        return render(
            request,
            "admin/school_workspace_select.html",
            {
                **admin.site.each_context(request),
                "title": "Choose a school",
                "section": selection_section,
                "school_choices": [
                    {
                        "school": row,
                        "facilities_url": _school_workspace_section_url("facilities", row),
                        "grades_url": _school_workspace_section_url("grades", row),
                    }
                    for row in School.objects.select_related("city", "state").order_by("school_name")
                ],
            },
        )
    if assigned_id is not None and school_slug and school.slug != school_slug:
        return redirect(_school_workspace_section_url(active_section, school))
    legacy_query = any(
        key in request.GET
        for key in ("section", "campus", "grade_group", "school_id")
    )
    if request.method == "GET" and not school_slug and legacy_query:
        return redirect(
            _school_workspace_section_url(
                active_section,
                school,
                campus=request.GET.get("campus"),
                grade_group=request.GET.get("grade_group"),
            )
        )
    if request.method == "GET" and assigned_id is not None and not school_slug:
        return redirect(
            _school_workspace_section_url(
                active_section,
                school,
                campus=subsection_slug if active_section == "facilities" else None,
                grade_group=subsection_slug if active_section == "grades" else None,
            )
        )
    if request.method == "POST":
        if request.POST.get("review_reply"):
            review_id = request.POST.get("review_id")
            response_text = (request.POST.get("school_response") or "").strip()
            review = Review.objects.filter(
                pk=review_id,
                school_id=school_id,
            ).first()
            if review is None:
                messages.error(request, "Review not found.")
            elif len(response_text) > 2000:
                messages.error(request, "The reply must be 2,000 characters or fewer.")
            elif not response_text:
                messages.error(request, "Write a reply before saving.")
            else:
                review.school_response = response_text
                review.school_response_at = timezone.now()
                review.school_response_by = request.user
                review.save(update_fields=[
                    "school_response",
                    "school_response_at",
                    "school_response_by",
                    "updated_at",
                ])
                messages.success(request, "School reply saved.")
            return redirect(request.get_full_path())
        if request.POST.get("fee_action"):
            return _apply_fee_action(request, school)
        if request.POST.get("resource_action"):
            return _apply_admission_resource(request, school)
        if request.POST.get("grade_action"):
            return _apply_grade_choice(request, school)
        return _apply_campus_choice(request, school)
    leads = AdmissionEnquiry.objects.filter(school_id=school_id)
    counts = leads.aggregate(
        total=Count("pk"),
        new=Count("pk", filter=Q(status="NEW")),
        open=Count("pk", filter=~Q(status__in=CLOSED_LEAD_STATUSES)),
    )
    status_totals = {
        row["status"]: row["total"]
        for row in leads.values("status").annotate(total=Count("pk"))
    }
    max_lead_status_total = max(status_totals.values(), default=0)
    lead_statuses = [
        {
            "label": label,
            "total": status_totals.get(code, 0),
            "chart_height": (
                round(status_totals.get(code, 0) * 100 / max_lead_status_total)
                if max_lead_status_total
                else 0
            ),
        }
        for code, label in AdmissionEnquiry.STATUS_CHOICES
    ]
    from apps.subscriptions.access import viewer_can_see_contacts

    recent = []
    for lead in leads.select_related(
        "applying_for_grade", "parent_profile__user"
    ).order_by("-created_at")[:8]:
        open_contacts = viewer_can_see_contacts(request.user, lead)
        recent.append({
            "url": reverse("admin:admissions_admissionenquiry_change", args=[lead.pk]),
            "code": lead.enquiry_code,
            "parent": _lead_parent_name(lead) if open_contacts else "Subscription required",
            "phone": _lead_phone(lead) if open_contacts else "Subscription required",
            "email": _lead_email(lead) if open_contacts else "Subscription required",
            "contacts_locked": not open_contacts,
            "grade": lead.applying_for_grade.grade_name if lead.applying_for_grade_id else "—",
            "status": lead.get_status_display(),
        })

    allowed_sections = {
        "overview",
        "facilities",
        "grades",
        "fees",
        "photographs",
        "documents",
        "reviews",
    }
    if active_section not in allowed_sections:
        active_section = "overview"
    campus_group = (
        (subsection_slug or request.GET.get("campus") or "ACADEMIC")
        .replace("-", "_")
        .upper()
    )
    campus_labels = {key: (label, hint) for key, label, hint in CAMPUS_GROUPS}
    if campus_group not in campus_labels:
        campus_group = "ACADEMIC"
    saved = {
        row.facility_id: row.available
        for row in school.school_facilities.all()
    }
    campus_facilities = [
        {
            "id": facility.facility_id,
            "name": facility.facility_name,
            "available": saved.get(facility.facility_id, False),
        }
        for facility in Facility.objects.filter(status=True, category__iexact=campus_group).order_by("facility_name")
    ]
    offered_grades = list(
        SchoolGrade.objects.filter(school=school).select_related("grade").order_by("grade__sort_order")
    )
    grades = [
        {"id": row.school_grade_id, "name": row.grade.grade_name, "seats": row.seats_available}
        for row in offered_grades
    ]
    offered_ids = {row.grade_id for row in offered_grades}
    grade_group = (
        (subsection_slug or request.GET.get("grade_group") or "EARLY")
        .replace("-", "_")
        .upper()
    )
    if grade_group not in {key for key, _label in GRADE_GROUPS}:
        grade_group = "EARLY"
    grade_catalog = _grade_catalog_rows(
        list(Grade.objects.filter(status=True).order_by("sort_order")),
        offered_ids,
        grade_group,
    )
    grades = [
        row for row in grades
        if _grade_group(row["name"]) == grade_group
    ]
    photos = sorted(
        (photo for photo in school.photos.all() if photo.status),
        key=lambda photo: photo.sort_order,
    )
    admission_resources = sorted(
        (resource for resource in school.admission_resources.all() if resource.status),
        key=lambda resource: (resource.sort_order, resource.created_at),
    )
    from apps.fees.models import AcademicYear, FeeItem

    fee_years = list(AcademicYear.objects.filter(status=True).order_by("-is_current", "-start_date"))
    requested_fee_year = request.GET.get("academic_year")
    current_fee_year = next(
        (year for year in fee_years if str(year.pk) == requested_fee_year),
        None,
    )
    if current_fee_year is None and fee_years:
        current_fee_year = fee_years[0]
    fee_structures = list(
        school.fee_structures.select_related("academic_year").prefetch_related(
            "fee_items__grade"
        ).order_by("-academic_year__start_date")
    )
    review_queryset = Review.objects.filter(school=school).select_related("user")
    review_stats = review_queryset.aggregate(
        total=Count("pk"),
        approved=Count("pk", filter=Q(status=Review.STATUS_APPROVED)),
        pending=Count("pk", filter=Q(status=Review.STATUS_PENDING)),
        rejected=Count("pk", filter=Q(status=Review.STATUS_REJECTED)),
    )
    review_status_counts = {
        Review.STATUS_APPROVED: review_stats["approved"],
        Review.STATUS_PENDING: review_stats["pending"],
        Review.STATUS_REJECTED: review_stats["rejected"],
    }
    max_review_status_total = max(review_status_counts.values(), default=0)
    review_statuses = [
        {
            "code": code.lower(),
            "label": label,
            "total": review_status_counts[code],
            "chart_height": (
                round(review_status_counts[code] * 100 / max_review_status_total)
                if max_review_status_total
                else 0
            ),
        }
        for code, label in Review.STATUS_CHOICES
    ]
    reviews = list(review_queryset.order_by("-created_at")[:50])
    completion = build_profile_completion(school)
    school_url = reverse("admin:schools_school_change", args=[school.pk])
    section_urls = {
        "fees": _school_workspace_section_url("fees", school),
        "campus": _school_workspace_section_url("facilities", school),
        "sports": _school_workspace_section_url("facilities", school, campus="SPORTS"),
        "hostel": _school_workspace_section_url("facilities", school, campus="ACCOMMODATION"),
        "dining": _school_workspace_section_url("facilities", school, campus="DINING"),
        "healthcare": _school_workspace_section_url("facilities", school, campus="HEALTH"),
        "safety": _school_workspace_section_url("facilities", school, campus="SAFETY"),
        "transport": _school_workspace_section_url("facilities", school, campus="TRANSPORT"),
        "academics": _school_workspace_section_url("grades", school),
    }
    gaps = [
        {
            "label": section["label"],
            "score": section["score"],
            "url": section_urls.get(section["key"], school_url),
        }
        for section in completion["sections"]
        if section["key"] != "publishing" and section["status"] == "missing"
    ]
    latest_content_change = school.content_changes.order_by(
        "-submitted_at", "-pk"
    ).first()
    context = {
        **admin.site.each_context(request),
        "title": school.school_name,
        "school": school,
        "breadcrumbs": [
            {"label": school.school_name, "url": _school_workspace_section_url("overview", school)},
            {
                "label": {
                    "overview": "Overview",
                    "facilities": "Facilities",
                    "grades": "Grades",
                    "fees": "Fees & admissions",
                    "photographs": "Photographs",
                    "documents": "Documents",
                    "reviews": "Reviews",
                }.get(active_section, active_section.replace("-", " ").title()),
                "url": "",
            },
        ],
        "view_public_url": (
            public_school_url(school)
            if school.status and school.verification_status == "VERIFIED"
            else None
        ),
        "pending_profile_change": SchoolProfileChange.objects.filter(
            school=school,
            status=SchoolProfileChange.STATUS_PENDING,
        ).first(),
        "pending_content_change_count": SchoolContentChange.objects.filter(
            school=school,
            status=SchoolContentChange.STATUS_PENDING,
        ).count(),
        "latest_content_change": latest_content_change,
        "completion_score": completion["score"],
        "gaps": gaps,
        "lead_total": counts["total"],
        "lead_new": counts["new"],
        "lead_open": counts["open"],
        "lead_statuses": lead_statuses,
        "recent_leads": recent,
        "photo_count": len(photos),
        "grade_count": sum(1 for row in school.school_grades.all() if row.is_active),
        "facility_count": sum(1 for row in school.school_facilities.all() if row.available),
        "active_section": active_section,
        "school_url": school_url,
        "leads_url": reverse("admin:admissions_admissionenquiry_changelist"),
        "facilities_url": _school_workspace_section_url(
            "facilities", school, campus=campus_group
        ),
        "grades_url": _school_workspace_section_url(
            "grades", school, grade_group=grade_group
        ),
        "fees_url": _school_workspace_section_url("fees", school),
        "photos_url": _school_workspace_section_url("photographs", school),
        "documents_url": _school_workspace_section_url("documents", school),
        "reviews_url": _school_workspace_section_url("reviews", school),
        "overview_url": _school_workspace_section_url("overview", school),
        "workspace_section_url": _school_workspace_section_url(
            active_section,
            school,
            campus=campus_group if active_section == "facilities" else None,
            grade_group=grade_group if active_section == "grades" else None,
        ),
        "can_select_school": assigned_id is None,
        "subscription_url": _school_subscription_section_url(school, "plans"),
        "grade_group": grade_group,
        "grade_groups": [
            {
                "key": key,
                "label": label,
                "active": key == grade_group,
                "url": _school_workspace_section_url("grades", school, grade_group=key),
            }
            for key, label in GRADE_GROUPS
        ],
        "campus_groups": [
            {
                "key": key,
                "label": label,
                "active": key == campus_group,
                "url": _school_workspace_section_url("facilities", school, campus=key),
            }
            for key, label, _hint in CAMPUS_GROUPS
        ],
        "campus_group": campus_group,
        "campus_label": campus_labels[campus_group][0],
        "campus_hint": campus_labels[campus_group][1],
        "campus_facilities": campus_facilities,
        "grades": grades,
        "grade_catalog": grade_catalog,
        "photos": photos,
        "admission_resources": admission_resources,
        "resource_type_choices": SchoolAdmissionResource.RESOURCE_TYPE_CHOICES,
        "fee_years": fee_years,
        "current_fee_year": current_fee_year,
        "fee_structures": fee_structures,
        "fee_category_choices": FeeItem.CATEGORY_CHOICES,
        "fee_frequency_choices": FeeItem.PAYMENT_FREQUENCY_CHOICES,
        "fee_stream_choices": FeeItem.STREAM_CHOICES,
        "fee_grades": [
            row for row in offered_grades
            if row.is_active and row.grade.status
        ],
        "reviews": reviews,
        "review_stats": review_stats,
        "review_statuses": review_statuses,
    }
    return render(request, "admin/school_workspace.html", context)


def _grade_group(grade_name):
    normalized = grade_name.lower()
    if any(token in normalized for token in ("nursery", "pre-primary", "preschool", "playgroup", "lkg", "ukg", "kindergarten")):
        return "EARLY"
    numbers = re.findall(r"\d+", normalized)
    if not numbers:
        return "OTHER"
    grade_number = int(numbers[0])
    if grade_number <= 0:
        return "OTHER"
    if grade_number <= 5:
        return "PRIMARY"
    if grade_number <= 8:
        return "MIDDLE"
    if grade_number <= 10:
        return "SECONDARY"
    if grade_number <= 12:
        return "SENIOR"
    return "OTHER"


def _is_early_combined_grade(grade):
    code = re.sub(r"[^A-Z0-9]", "", (getattr(grade, "grade_code", "") or "").upper())
    name = re.sub(r"[^A-Z0-9]", "", (getattr(grade, "grade_name", "") or "").upper())
    return (
        code in {"PN", "PRENUR", "PRENURSERY", "NUR", "NURSERY"}
        or "PRENURSERY" in name
        or name in {"NUR", "NURSERY"}
    )


def _grade_catalog_rows(grades, offered_ids, grade_group):
    grouped = [grade for grade in grades if _grade_group(grade.grade_name) == grade_group]
    early_grades = [grade for grade in grouped if _is_early_combined_grade(grade)]
    catalog = []
    missing_early_grades = [
        grade for grade in early_grades if grade.grade_id not in offered_ids
    ]
    if grade_group == "EARLY" and missing_early_grades:
        catalog.append({
            "id": ",".join(str(grade.grade_id) for grade in missing_early_grades),
            "name": "Pre-Nursery/Nursery",
        })
    catalog.extend(
        {"id": grade.grade_id, "name": grade.grade_name}
        for grade in grouped
        if grade not in early_grades and grade.grade_id not in offered_ids
    )
    return catalog


def school_subscription_page(request, school_slug=None, section_slug=None):
    """Read-only plan, subscription, and payment details for one school."""
    from apps.schools.models import School
    from apps.subscriptions.access import current_subscription
    from apps.subscriptions.models import SchoolSubscription, SubscriptionPayment, SubscriptionPlan

    school_id = assigned_school_id(request.user)
    if school_id is not None:
        school = School.objects.filter(pk=school_id).first()
    elif (request.user.is_staff or request.user.is_superuser) and school_slug:
        school = School.objects.filter(slug=school_slug).first()
    else:
        school = None
    if school is None:
        return redirect("admin:index")
    section_slug = section_slug or "plans"
    if request.method == "GET" and school_slug != school.slug:
        return redirect(_school_subscription_section_url(school, section_slug))
    context = {
        **admin.site.each_context(request),
        "title": f"Subscription · {school.school_name}",
        "school": school,
        "workspace_url": _school_workspace_section_url("overview", school),
        "subscription_url": _school_subscription_section_url(school, section_slug),
        "breadcrumbs": [
            {"label": school.school_name, "url": _school_workspace_section_url("overview", school)},
            {
                "label": {
                    "plans": "Subscription plans",
                    "plan": "My plan",
                    "payments": "Payment history",
                }.get(section_slug, "Subscription"),
                "url": "",
            },
        ],
        "plans": SubscriptionPlan.objects.filter(status=True),
        "subscriptions": SchoolSubscription.objects.filter(school=school)
        .select_related("plan")
        .order_by("-created_at"),
        "payments": SubscriptionPayment.objects.filter(school=school)
        .select_related("plan")
        .order_by("-created_at")[:50],
        "current_subscription": current_subscription(school),
        "purchase_url": f"{settings.FRONTEND_URL}/dashboard/school",
    }
    return render(request, "admin/school_subscription.html", context)


def install_admin_dashboard():
    """Set admin branding and inject statistics into the admin index view."""
    admin.site.site_header = SITE_HEADER
    admin.site.site_title = SITE_TITLE
    admin.site.index_title = INDEX_TITLE
    admin.site.login_form = BoardingEduAdminAuthenticationForm

    original_index = admin.site.index
    original_has_permission = admin.site.has_permission
    original_get_urls = admin.site.get_urls
    original_get_app_list = admin.site.get_app_list

    def has_permission(request):
        if request.user.is_superuser:
            return original_has_permission(request)
        if (
            getattr(request.user, "role", None) == "STAFF_ADMIN"
            and request.user.is_active
        ):
            return True
        if getattr(request.user, "role", None) == "SCHOOL_ADMIN":
            return school_admin_is_approved(request.user)
        if original_has_permission(request):
            return True
        return False

    def index(request, extra_context=None):
        if assigned_school_id(request.user) is not None:
            return redirect("admin:school_workspace")
        section = request.GET.get("section")
        if section == "schools":
            return redirect(reverse("admin:schools_school_changelist"))
        if section == "approved":
            return redirect(
                f'{reverse("admin:schools_school_changelist")}?verification_status__exact=VERIFIED'
            )
        if section == "featured":
            return redirect(
                f'{reverse("admin:schools_school_changelist")}?is_featured__exact=1'
            )
        stats = build_stats()
        stats["section"] = request.GET.get("section", "overview")
        if not (
            request.user.is_superuser
            or getattr(request.user, "role", None) == "SUPER_ADMIN"
        ):
            stats["quick_links"] = [
                link
                for link in stats["quick_links"]
                if link["label"] != "Review school changes"
            ]
        context = {"boardingedu_stats": stats}
        if extra_context:
            context.update(extra_context)
        return original_index(request, extra_context=context)

    def records_index(request, extra_context=None):
        school_id = assigned_school_id(request.user)
        if school_id is not None:
            from apps.schools.models import School

            school = (
                School.objects.select_related("country", "state", "city")
                .prefetch_related(
                    "school_types",
                    "boards",
                    "school_grades",
                    "school_facilities",
                    "fee_structures",
                    "photos",
                    "admission_resources",
                )
                .filter(pk=school_id)
                .first()
            )
            if school is None:
                messages.error(request, "No school is assigned to this account.")
                return redirect("admin:school_workspace")

            context = {
                **admin.site.each_context(request),
                "title": "All records",
                "school": school,
                "school_profile_url": reverse("admin:schools_school_change", args=[school.pk]),
                "facilities_url": _school_workspace_section_url("facilities", school, campus="ACADEMIC"),
                "grades_url": _school_workspace_section_url("grades", school, grade_group="EARLY"),
                "fees_url": _school_workspace_section_url("fees", school),
                "photos_url": _school_workspace_section_url("photographs", school),
                "documents_url": _school_workspace_section_url("documents", school),
                "reviews_url": _school_workspace_section_url("reviews", school),
                "leads_url": reverse("admin:admissions_admissionenquiry_changelist"),
                "subscription_url": _school_subscription_section_url(school, "plan"),
                "record_counts": {
                    "grades": school.school_grades.count(),
                    "facilities": school.school_facilities.count(),
                    "fees": school.fee_structures.count(),
                    "photos": school.photos.count(),
                    "documents": school.admission_resources.count(),
                },
            }
            if extra_context:
                context.update(extra_context)
            return render(request, "admin/records_index.html", context)

        context = {
            **admin.site.each_context(request),
            "title": "All records",
            "app_list": admin.site.get_app_list(request),
        }
        if extra_context:
            context.update(extra_context)
        return render(request, "admin/records_index.html", context)

    def institution_selector(request):
        role = getattr(request.user, "role", None)
        if not (
            request.user.is_superuser
            or role in {"STAFF_ADMIN", "SUPER_ADMIN"}
        ):
            from django.http import HttpResponseForbidden

            return HttpResponseForbidden(
                "Institution management requires platform administrator access."
            )
        return render(
            request,
            "admin/institution_selector.html",
            {
                **admin.site.each_context(request),
                "title": "All Institutions",
                "school_url": reverse("admin:schools_school_changelist"),
                "college_url": reverse("admin:colleges_college_changelist"),
            },
        )

    def reports_index(request):
        role = getattr(request.user, "role", None)
        if not (
            getattr(request.user, "is_superuser", False)
            or role in {"STAFF_ADMIN", "SUPER_ADMIN"}
        ):
            from django.http import HttpResponseForbidden
            return HttpResponseForbidden("Reports require platform administrator access.")

        export = request.GET.get("export")
        if export:
            import csv
            from django.http import HttpResponse
            from apps.schools.models import School
            from apps.colleges.models import College, CollegeSourceRecord
            from apps.colleges.models import CollegeProgram

            response = HttpResponse(content_type="text/csv")
            if export == "institutions":
                response["Content-Disposition"] = 'attachment; filename="institution-report.csv"'
                writer = csv.writer(response)
                writer.writerow(["type", "name", "code", "category", "state", "city", "verification_status", "status"])
                for school in School.objects.select_related("state", "city").iterator():
                    writer.writerow(["school", school.school_name, school.school_code, school.institution_category, school.state.state_name, school.city.city_name, school.verification_status, "active" if school.status else "inactive"])
                for college in College.objects.select_related("state", "city").iterator():
                    writer.writerow(["college", college.college_name, college.college_code, "College", college.state.state_name, college.city.city_name, college.verification_status, "active" if college.status else "inactive"])
            elif export == "verification":
                response["Content-Disposition"] = 'attachment; filename="verification-report.csv"'
                writer = csv.writer(response)
                writer.writerow(["type", "name", "verification_status", "public_status"])
                for school in School.objects.iterator():
                    writer.writerow(["school", school.school_name, school.verification_status, "published" if school.status else "not published"])
                for college in College.objects.iterator():
                    writer.writerow(["college", college.college_name, college.verification_status, "published" if college.status else "not published"])
            elif export == "programs":
                response["Content-Disposition"] = 'attachment; filename="program-report.csv"'
                writer = csv.writer(response)
                writer.writerow(["institution", "program", "specialization", "degree_type", "degree_level", "duration", "seats", "annual_fee", "active"])
                for program in CollegeProgram.objects.select_related("institution").iterator():
                    writer.writerow([program.institution.college_name, program.program_name, program.specialization, program.degree_type, program.degree_level, program.duration_years, program.seats_available, program.annual_tuition_fee, program.is_active])
            elif export == "imports":
                response["Content-Disposition"] = 'attachment; filename="import-source-report.csv"'
                writer = csv.writer(response)
                writer.writerow(["institution", "dataset", "source_name", "source_url", "verification_status", "import_key", "collected_on"])
                for record in CollegeSourceRecord.objects.select_related("college").iterator():
                    writer.writerow([record.college.college_name, record.dataset, record.source_name, record.source_url, record.verification_status, record.import_key, record.collected_on])
            else:
                return HttpResponse("Unsupported report.", status=400)
            return response

        from apps.schools.models import School
        from apps.colleges.models import College, CollegeProgram, CollegeSourceRecord
        stats = {
            "schools": School.objects.count(),
            "colleges": College.objects.count(),
            "programs": CollegeProgram.objects.count(),
            "source_records": CollegeSourceRecord.objects.count(),
            "verified": School.objects.filter(verification_status="VERIFIED").count() + College.objects.filter(verification_status="VERIFIED").count(),
            "pending": School.objects.filter(verification_status="PENDING").count() + College.objects.filter(verification_status="PENDING").count(),
            "unverified": School.objects.filter(verification_status="UNVERIFIED").count() + College.objects.filter(verification_status="UNVERIFIED").count(),
        }
        return render(
            request,
            "admin/reports_index.html",
            {**admin.site.each_context(request), "title": "Reports and exports", "report_stats": stats},
        )

    @csrf_protect
    def logout_view(request):
        if request.method != "POST":
            return HttpResponseNotAllowed(["POST"])
        auth_logout(request)
        response = redirect("admin:login")
        response["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
        response["Pragma"] = "no-cache"
        return response

    def get_urls():
        return [
            path(
                "panel-notifications/",
                admin.site.admin_view(panel_notifications),
                name="panel_notifications",
            ),
            path(
                "lead-action/",
                admin.site.admin_view(lead_action),
                name="lead_action",
            ),
            path(
                "school-action/",
                admin.site.admin_view(school_action),
                name="school_action",
            ),
            path(
                "review-action/",
                admin.site.admin_view(review_action),
                name="review_action",
            ),
            path(
                "logout/",
                logout_view,
                name="logout",
            ),
            path(
                "logout-now/",
                logout_view,
                name="boardingedu_logout",
            ),
            path(
                "school-workspace/select/<slug:section_slug>/",
                admin.site.admin_view(school_workspace),
                name="school_workspace_select",
            ),
            path(
                "school-workspace/<slug:school_slug>/<slug:section_slug>/<slug:subsection_slug>/",
                admin.site.admin_view(school_workspace),
                name="school_workspace_subsection",
            ),
            path(
                "school-workspace/<slug:school_slug>/<slug:section_slug>/",
                admin.site.admin_view(school_workspace),
                name="school_workspace_section",
            ),
            path(
                "school-subscriptions/<slug:school_slug>/<slug:section_slug>/",
                admin.site.admin_view(school_subscription_page),
                name="school_subscription_section",
            ),
            path(
                "school-workspace/",
                admin.site.admin_view(school_workspace),
                name="school_workspace",
            ),
            path(
                "school-subscriptions/",
                admin.site.admin_view(school_subscription_page),
                name="school_subscriptions",
            ),
            path(
                "records/",
                admin.site.admin_view(records_index),
                name="records_index",
            ),
            path(
                "institutions/",
                admin.site.admin_view(institution_selector),
                name="institution_selector",
            ),
            path(
                "reports/",
                admin.site.admin_view(reports_index),
                name="reports_index",
            ),
        ] + original_get_urls()

    def get_app_list(request, app_label=None):
        if assigned_school_id(request.user) is not None:
            if app_label and app_label != "school_admin":
                return []
            return school_admin_menu(request)
        return original_get_app_list(request, app_label)

    admin.site.has_permission = has_permission
    admin.site.index = index
    admin.site.get_urls = get_urls
    admin.site.get_app_list = get_app_list
