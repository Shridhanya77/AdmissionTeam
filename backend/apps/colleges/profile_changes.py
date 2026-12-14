from django.db import transaction
from django.utils import timezone

from .models import College, CollegeProfileChange


PROFILE_CHANGE_FIELDS = frozenset(
    {
        "college_name",
        "address",
        "locality",
        "pincode",
        "phone",
        "email",
        "website",
        "about",
        "established_year",
        "logo_url",
        "cover_image_url",
    }
)


def college_profile_change_rows(change):
    college = change.college
    return [
        {
            "label": College._meta.get_field(field_name).verbose_name.title(),
            "current": getattr(college, field_name) or "—",
            "proposed": value or "—",
        }
        for field_name, value in change.changes.items()
    ]


@transaction.atomic
def submit_college_profile_changes(college, submitted_by, values):
    unsupported = set(values) - PROFILE_CHANGE_FIELDS
    if unsupported:
        raise ValueError("This college profile submission contains an unsupported field.")

    college = College.objects.select_for_update().get(pk=college.pk)
    pending = (
        CollegeProfileChange.objects.select_for_update()
        .filter(college=college, status=CollegeProfileChange.STATUS_PENDING)
        .order_by("-submitted_at", "-pk")
        .first()
    )
    changes = dict(pending.changes) if pending else {}
    for field_name, value in values.items():
        if value == getattr(college, field_name):
            changes.pop(field_name, None)
        else:
            changes[field_name] = value

    if not changes:
        if pending:
            pending.status = CollegeProfileChange.STATUS_WITHDRAWN
            pending.submitted_by = submitted_by
            pending.submitted_at = timezone.now()
            pending.save(update_fields=["status", "submitted_by", "submitted_at"])
        return None

    if pending:
        pending.status = CollegeProfileChange.STATUS_SUPERSEDED
        pending.save(update_fields=["status"])

    return CollegeProfileChange.objects.create(
        college=college,
        changes=changes,
        submitted_by=submitted_by,
    )


@transaction.atomic
def review_college_profile_change(change_id, reviewer, approve, note=""):
    change = (
        CollegeProfileChange.objects.select_for_update()
        .select_related("college")
        .get(pk=change_id)
    )
    if change.status != CollegeProfileChange.STATUS_PENDING:
        raise ValueError("This college profile submission has already been reviewed.")

    if approve:
        allowed = PROFILE_CHANGE_FIELDS
        if set(change.changes) - allowed:
            raise ValueError("This college profile submission contains an unsupported field.")
        for field_name, value in change.changes.items():
            setattr(change.college, field_name, value)
        change.college.save(update_fields=[*change.changes, "updated_at"])
        change.status = CollegeProfileChange.STATUS_APPROVED
    else:
        change.status = CollegeProfileChange.STATUS_REJECTED

    change.reviewed_by = reviewer
    change.reviewed_at = timezone.now()
    change.review_note = note.strip()
    change.save(update_fields=["status", "reviewed_by", "reviewed_at", "review_note"])
    return change
