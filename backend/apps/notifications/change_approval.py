from django.utils import timezone

from .otp import OtpError, issue_otp, verify_otp


PURPOSE = "change_approval"


def _scope(change):
    return f"{change._meta.label_lower}:{change.pk}:{change.submitted_at.isoformat()}"


def request_change_approval_code(change, *, client_ip=""):
    if change.status != change.STATUS_PENDING:
        raise ValueError("Only pending changes can be verified.")
    if change.verification_verified_at:
        raise ValueError("This change has already been verified.")

    recipient = change.submitted_by.email.strip()
    if not recipient:
        raise OtpError("email_missing")

    issue_otp(
        change.submitted_by,
        PURPOSE,
        recipient=recipient,
        client_ip=client_ip,
        scope=_scope(change),
    )
    return recipient


def verify_change_approval_code(change, reviewer, code):
    if change.status != change.STATUS_PENDING:
        raise ValueError("Only pending changes can be verified.")
    if change.verification_verified_at:
        raise ValueError("This change has already been verified.")

    verify_otp(
        change.submitted_by,
        PURPOSE,
        code,
        scope=_scope(change),
    )
    change.verification_verified_by = reviewer
    change.verification_verified_at = timezone.now()
    change.save(update_fields=["verification_verified_by", "verification_verified_at"])
    return change
