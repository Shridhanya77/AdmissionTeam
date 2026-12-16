"""Decide whether a viewer may receive lead contact details.

The check uses the school's subscription rows. A school administrator cannot
turn it on by sending a flag from the browser.
"""
from django.core.exceptions import ObjectDoesNotExist
from django.utils import timezone

from apps.colleges.models import College
from apps.schools.models import School
from apps.users.models import User

from .models import SchoolSubscription


def _own_institution(user):
    if getattr(user, "role", None) != User.ROLE_SCHOOL_ADMIN:
        return None
    try:
        profile = user.school_admin_profile
    except ObjectDoesNotExist:
        return None
    return profile.school or profile.college


def _institution_field(institution):
    if isinstance(institution, School):
        return "school"
    if isinstance(institution, College):
        return "college"
    return None


def refresh_expired(institution):
    field = _institution_field(institution)
    if field is None:
        return
    SchoolSubscription.objects.filter(
        **{f"{field}_id": institution.pk},
        status=SchoolSubscription.STATUS_ACTIVE,
        expires_at__lte=timezone.now(),
    ).update(status=SchoolSubscription.STATUS_EXPIRED)


def current_subscription(institution):
    field = _institution_field(institution)
    if field is None:
        return None
    refresh_expired(institution)
    now = timezone.now()
    return (
        SchoolSubscription.objects.select_related("plan")
        .filter(
            **{field: institution},
            status=SchoolSubscription.STATUS_ACTIVE,
            starts_at__lte=now,
            expires_at__gt=now,
            plan__status=True,
        )
        .order_by("-expires_at")
        .first()
    )


def institution_contact_details_visible(institution):
    if isinstance(institution, School):
        try:
            promotion = institution.featured_promotion
        except ObjectDoesNotExist:
            is_featured = institution.is_featured
        else:
            is_featured = promotion.is_publicly_active()
    else:
        is_featured = bool(getattr(institution, "is_featured", False))
    return bool(is_featured or current_subscription(institution))


def viewer_can_see_institution_contacts(user, institution):
    if institution_contact_details_visible(institution):
        return True
    if not getattr(user, "is_authenticated", False):
        return False
    if getattr(user, "is_superuser", False) or getattr(user, "role", None) in {
        User.ROLE_SUPER_ADMIN,
        User.ROLE_STAFF_ADMIN,
    }:
        return True
    if getattr(user, "role", None) != User.ROLE_SCHOOL_ADMIN:
        return False
    owned = _own_institution(user)
    return bool(
        owned
        and type(owned) is type(institution)
        and owned.pk == institution.pk
    )


def latest_subscription(institution):
    field = _institution_field(institution)
    if field is None:
        return None
    refresh_expired(institution)
    return (
        SchoolSubscription.objects.select_related("plan")
        .filter(**{field: institution})
        .order_by("-created_at")
        .first()
    )


def institution_has_enquiry_access(institution):
    subscription = current_subscription(institution)
    return bool(subscription and subscription.plan.enquiry_access)


def _within_quota(subscription, enquiry):
    quota = subscription.plan.lead_quota
    if not quota:
        return True
    from apps.admissions.models import AdmissionEnquiry

    institution_field = "college" if enquiry.college_id else "school"
    allowed = AdmissionEnquiry.objects.filter(
        **{f"{institution_field}_id": getattr(enquiry, f"{institution_field}_id")}
    ).order_by("-created_at").values_list("pk", flat=True)[:quota]
    return enquiry.pk in set(allowed)


def viewer_can_see_contacts(user, enquiry):
    if not getattr(user, "is_authenticated", False):
        return False
    if getattr(user, "is_superuser", False):
        return True
    role = getattr(user, "role", None)
    if role in (User.ROLE_SUPER_ADMIN, User.ROLE_STAFF_ADMIN):
        return True
    if role != User.ROLE_SCHOOL_ADMIN:
        return False
    institution = _own_institution(user)
    field = _institution_field(institution)
    if field is None or getattr(enquiry, f"{field}_id") != institution.pk:
        return False
    subscription = current_subscription(institution)
    if subscription is None or not subscription.plan.lead_access:
        return False
    return _within_quota(subscription, enquiry)


def _iso(value):
    return value.isoformat() if value else None


def subscription_summary(institution):
    current = current_subscription(institution)
    latest = latest_subscription(institution)
    chosen = current or latest
    if chosen is None:
        return {
            "active": False,
            "status": "NONE",
            "plan_name": "",
            "plan_id": None,
            "starts_at": None,
            "expires_at": None,
            "lead_access": False,
            "lead_quota": None,
            "enquiry_access": False,
            "featured_placement": False,
            "promoted_placement": False,
        }
    return {
        "active": current is not None,
        "status": chosen.status,
        "plan_name": chosen.plan.name,
        "plan_id": str(chosen.plan_id),
        "starts_at": _iso(chosen.starts_at),
        "expires_at": _iso(chosen.expires_at),
        "lead_access": bool(current and chosen.plan.lead_access),
        "lead_quota": chosen.plan.lead_quota,
        "enquiry_access": bool(current and chosen.plan.enquiry_access),
        "featured_placement": bool(current and chosen.plan.featured_placement),
        "promoted_placement": bool(current and chosen.plan.promoted_placement),
    }
