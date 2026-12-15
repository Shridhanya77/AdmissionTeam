from django.conf import settings
from urllib.parse import urljoin

from apps.notifications.services import send_email_now


TEMPLATE_KEYS = {
    "school_claim_submitted": "school_claim_submitted",
    "school_claim_under_review": "school_claim_under_review",
    "school_claim_info_requested": "school_claim_info_requested",
    "school_claim_approved": "school_claim_approved",
    "school_claim_rejected": "school_claim_rejected",
    "school_ownership_revoked": "school_ownership_revoked",
    "school_admin_access_suspended": "school_admin_suspended",
    "school_admin_access_reinstated": "school_admin_reinstated",
}


def send_claim_notification(
    claim,
    *,
    recipient=None,
    subject,
    notification_type,
    heading,
    body,
    note="",
    action_label="View claim status",
    action_path="/dashboard/school-claims/",
):
    frontend_url = settings.FRONTEND_URL.rstrip("/") + "/"
    values = {
        "user_name": claim.applicant_full_name,
        "user_email": recipient or claim.applicant.email or claim.official_email,
        "institution_name": claim.institution_name,
        "claim_status": claim.get_status_display(),
        "review_note": note,
        "rejection_reason": note,
        "suspension_reason": note,
        "dashboard_url": urljoin(frontend_url, action_path.lstrip("/")),
        "support_email": getattr(settings, "DEFAULT_FROM_EMAIL", ""),
    }
    return send_email_now(
        recipient=recipient or claim.applicant.email or claim.official_email,
        subject=subject,
        notification_type=notification_type,
        heading=heading,
        body=body,
        action_label=action_label,
        action_url=values["dashboard_url"],
        template_key=TEMPLATE_KEYS.get(notification_type, ""),
        template_context=values,
    )
