"""Safe email-template rendering. Administrator text is never executed."""

import html
import re

from django.conf import settings
from django.core.exceptions import ValidationError

TOKEN = re.compile(r"\{([a-z][a-z0-9_]*)\}")
FORBIDDEN = ("{%", "{{", "${", "<script", "javascript:")

TEMPLATE_VARIABLES = {
    "email_verification_otp": ["user_name", "user_email", "otp_code", "site_name", "site_url", "support_email", "expiry_minutes"],
    "login_otp": ["user_name", "user_email", "otp_code", "site_name", "expiry_minutes"],
    "forgot_password_otp": ["user_name", "user_email", "otp_code", "site_name", "expiry_minutes"],
    "email_change_verification": ["user_name", "user_email", "otp_code", "site_name", "expiry_minutes"],
    "change_approval_verification": ["user_name", "user_email", "otp_code", "site_name", "expiry_minutes"],
    "registration_confirmation": ["user_name", "user_email", "site_name", "site_url"],
    "password_reset_confirmation": ["user_name", "site_name"],
    "enquiry_confirmation": ["user_name", "institution_name", "institution_category", "site_name", "support_email"],
    "institution_enquiry_notification": ["institution_name", "institution_category", "site_name"],
    "payment_successful": ["user_name", "payment_amount", "transaction_id", "site_name"],
    "payment_failed": ["user_name", "payment_amount", "transaction_id", "site_name", "support_email"],
    "school_claim_submitted": ["user_name", "institution_name", "claim_status", "dashboard_url", "site_name", "site_url", "support_email"],
    "school_claim_under_review": ["user_name", "institution_name", "claim_status", "dashboard_url", "site_name", "site_url", "support_email"],
    "school_claim_info_requested": ["user_name", "institution_name", "claim_status", "review_note", "dashboard_url", "site_name", "site_url", "support_email"],
    "school_claim_approved": ["user_name", "institution_name", "claim_status", "review_note", "dashboard_url", "site_name", "site_url", "support_email"],
    "school_claim_rejected": ["user_name", "institution_name", "claim_status", "rejection_reason", "dashboard_url", "site_name", "site_url", "support_email"],
    "school_ownership_revoked": ["user_name", "institution_name", "claim_status", "review_note", "dashboard_url", "site_name", "site_url", "support_email"],
    "school_admin_suspended": ["user_name", "institution_name", "claim_status", "suspension_reason", "dashboard_url", "site_name", "site_url", "support_email"],
    "school_admin_reinstated": ["user_name", "institution_name", "claim_status", "review_note", "dashboard_url", "site_name", "site_url", "support_email"],
}

OTP_TEMPLATE_KEYS = {
    "register": "email_verification_otp",
    "login": "login_otp",
    "password_reset": "forgot_password_otp",
    "email_change": "email_change_verification",
    "change_approval": "change_approval_verification",
}

DEFAULT_VARIABLES = [
    "user_name", "user_email", "otp_code", "site_name", "site_url",
    "support_email", "support_phone", "institution_name", "institution_category",
    "payment_amount", "transaction_id", "verification_link", "expiry_minutes",
]


def allowed_variables(key, stored=None):
    if stored:
        return list(stored)
    return TEMPLATE_VARIABLES.get(key, DEFAULT_VARIABLES)


def validate_template_text(key, *parts, stored_variables=None):
    allowed = set(allowed_variables(key, stored_variables))
    used = set()
    for part in parts:
        lowered = (part or "").lower()
        if any(token in lowered for token in FORBIDDEN):
            raise ValidationError("Templates cannot contain executable code.")
        found = set(TOKEN.findall(part or ""))
        unknown = found - allowed
        if unknown:
            names = ", ".join(sorted(unknown))
            raise ValidationError(f"Unknown template variables: {names}.")
        used |= found
    if key in OTP_TEMPLATE_KEYS.values() and "otp_code" not in used:
        raise ValidationError("Verification emails must include {otp_code}.")
    return sorted(used)


def render_text(template, values, *, escape=False):
    def replace(match):
        value = str(values.get(match.group(1), ""))
        return html.escape(value) if escape else value

    rendered = TOKEN.sub(replace, template or "")
    if escape:
        return rendered
    return rendered


def ensure_expiry(text, minutes):
    if "expir" in (text or "").lower():
        return text
    return f"{text}\n\nThis code expires in {minutes} minutes.".strip()


def render_email(template, values):
    minutes = max(int(getattr(settings, "OTP_EXPIRY_SECONDS", 300) // 60), 1)
    context = {"expiry_minutes": minutes, "site_name": "AdmissionTeam", **values}
    html_source = template.html_body or template.content
    text_source = template.text_body or template.content
    html_body = render_text(html_source, context, escape=True)
    text_body = render_text(text_source, context, escape=False)
    subject = render_text(template.subject, context, escape=False)
    if template.key in OTP_TEMPLATE_KEYS.values():
        if "expir" not in html_body.lower():
            html_body = f"{html_body}<p>This code expires in {minutes} minutes.</p>"
        text_body = ensure_expiry(text_body, minutes)
    return {"subject": subject, "html": html_body, "text": text_body}
