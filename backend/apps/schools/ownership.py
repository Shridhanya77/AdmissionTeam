import logging

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from apps.notifications.email_provider import EmailDeliveryError
from apps.notifications.models import ParentNotification
from apps.users.models import User

from .claim_notifications import send_claim_notification
from .models import SchoolClaimAuditLog, SchoolOwnership

logger = logging.getLogger(__name__)


def _is_super_admin(user):
    return bool(
        user
        and user.is_authenticated
        and (user.is_superuser or user.role == User.ROLE_SUPER_ADMIN)
    )


def suspend_school_ownership(*, ownership_id, actor, reason):
    if not _is_super_admin(actor):
        raise ValidationError("Only a Super Admin can suspend school administrator access.")
    if not isinstance(reason, str) or not reason.strip() or len(reason.strip()) > 1000:
        raise ValidationError({"reason": "A suspension reason of 1 to 1000 characters is required."})

    with transaction.atomic():
        ownership = (
            SchoolOwnership.objects.select_for_update(of=("self",))
            .select_related("claim", "owner")
            .get(pk=ownership_id)
        )
        if not ownership.is_active or ownership.claim.status != ownership.claim.STATUS_APPROVED:
            raise ValidationError("Only active approved school administrator access can be suspended.")
        if ownership.is_suspended:
            raise ValidationError("This school administrator access is already suspended.")

        owner = User.objects.select_for_update().get(pk=ownership.owner_id)
        ownership.suspended_by = actor
        ownership.suspended_at = timezone.now()
        ownership.suspension_reason = reason.strip()
        ownership.suspended_account_was_active = owner.is_active
        ownership.reinstated_by = None
        ownership.reinstated_at = None
        ownership.save(
            update_fields=[
                "suspended_by",
                "suspended_at",
                "suspension_reason",
                "suspended_account_was_active",
                "reinstated_by",
                "reinstated_at",
            ]
        )
        owner.is_active = False
        owner.save(update_fields=["is_active", "updated_at"])
        SchoolClaimAuditLog.objects.create(
            claim=ownership.claim,
            actor=actor,
            action="OWNERSHIP_SUSPENDED",
            from_status=ownership.claim.status,
            to_status=ownership.claim.status,
            note=reason.strip(),
        )
        ParentNotification.objects.create(
            user=owner,
            title="School administrator access suspended",
            body=f"Your access to manage {ownership.claim.institution_name} has been suspended. Reason: {reason.strip()}",
            kind="school_claim",
        )
        transaction.on_commit(lambda: _send_suspension_email(ownership, owner, reason.strip()))
        return ownership


def reinstate_school_ownership(*, ownership_id, actor, note=""):
    if not _is_super_admin(actor):
        raise ValidationError("Only a Super Admin can reinstate school administrator access.")
    if not isinstance(note, str) or len(note.strip()) > 1000:
        raise ValidationError({"note": "The reactivation note cannot exceed 1000 characters."})

    with transaction.atomic():
        ownership = (
            SchoolOwnership.objects.select_for_update(of=("self",))
            .select_related("claim", "owner")
            .get(pk=ownership_id)
        )
        if not ownership.is_active or ownership.claim.status != ownership.claim.STATUS_APPROVED:
            raise ValidationError("Only active approved ownership can be reinstated.")
        if not ownership.is_suspended:
            raise ValidationError("Only suspended school administrator access can be reinstated.")

        owner = User.objects.select_for_update().get(pk=ownership.owner_id)
        previous_suspension = ownership.suspension_reason
        ownership.reinstated_by = actor
        ownership.reinstated_at = timezone.now()
        ownership.save(update_fields=["reinstated_by", "reinstated_at"])
        if ownership.suspended_account_was_active:
            owner.is_active = True
            owner.save(update_fields=["is_active", "updated_at"])
        audit_note = note.strip() or "School administrator access reinstated."
        SchoolClaimAuditLog.objects.create(
            claim=ownership.claim,
            actor=actor,
            action="OWNERSHIP_REINSTATED",
            from_status=ownership.claim.status,
            to_status=ownership.claim.status,
            note=audit_note,
        )
        ParentNotification.objects.create(
            user=owner,
            title="School administrator access reinstated",
            body=f"Your access to manage {ownership.claim.institution_name} has been reinstated. {audit_note}",
            kind="school_claim",
        )
        transaction.on_commit(
            lambda: _send_reinstatement_email(
                ownership,
                owner,
                audit_note,
                previous_suspension,
            )
        )
        return ownership


def _send_suspension_email(ownership, owner, reason):
    try:
        send_claim_notification(
            ownership.claim,
            recipient=owner.email,
            subject=f"School administrator access suspended: {ownership.claim.institution_name}",
            notification_type="school_admin_access_suspended",
            heading="School administrator access suspended",
            body=(
                f"Your access to manage {ownership.claim.institution_name} has been "
                f"suspended. Reason: {reason}"
            ),
            note=reason,
            action_label="Contact AdmissionTeam",
        )
    except EmailDeliveryError:
        logger.exception("School administrator suspension email could not be delivered.")


def _send_reinstatement_email(ownership, owner, note, suspension_reason):
    try:
        send_claim_notification(
            ownership.claim,
            recipient=owner.email,
            subject=f"School administrator access reinstated: {ownership.claim.institution_name}",
            notification_type="school_admin_access_reinstated",
            heading="School administrator access reinstated",
            body=(
                f"Your access to manage {ownership.claim.institution_name} has been "
                f"reinstated. {note}"
            ),
            note=note,
            action_label="Open School Admin",
            action_path="/dashboard/school/",
        )
    except EmailDeliveryError:
        logger.exception(
            "School administrator reactivation email could not be delivered.",
            extra={"previous_suspension": suspension_reason},
        )
