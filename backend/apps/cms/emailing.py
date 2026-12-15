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


def brand_html(content, site_name):
    base_url = (
        getattr(settings, "PUBLIC_FRONTEND_URL", "")
        or getattr(settings, "PUBLIC_SITE_URL", "")
        or getattr(settings, "FRONTEND_URL", "")
    ).rstrip("/")
    logo_url = html.escape(f"{base_url}/branding/admissionteam-logo.png", quote=True)
    safe_site_name = html.escape(str(site_name), quote=True)
    return (
        '<!doctype html><html><body style="margin:0;background:#f5f4ef;'
        'font-family:Arial,sans-serif;color:#24342d">'
        '<table role="presentation" width="100%" cellspacing="0" cellpadding="0" '
        'style="background:#f5f4ef;padding:28px 12px"><tr><td align="center">'
        '<table role="presentation" width="600" cellspacing="0" cellpadding="0" '
        'style="max-width:600px;background:#ffffff;border-radius:8px">'
        '<tr><td align="center" style="padding:24px 24px 12px">'
        f'<a href="{html.escape(base_url, quote=True)}" style="text-decoration:none">'
        f'<img src="{logo_url}" alt="{safe_site_name}" width="190" '
        'style="display:block;width:190px;height:auto;border:0"></a>'
        '</td></tr><tr><td style="padding:16px 28px 28px;line-height:1.6">'
        f'{content}'
        '</td></tr><tr><td align="center" style="padding:16px 24px;'
        'border-top:1px solid #e8e7e1;color:#66736c;font-size:12px">'
        f'{safe_site_name} | <a href="{html.escape(base_url, quote=True)}" '
        f'style="color:#315d4a">{html.escape(base_url, quote=True)}</a>'
        '</td></tr></table></td></tr></table></body></html>'
    )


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
    return {
        "subject": subject,
        "html": brand_html(html_body, context["site_name"]),
        "text": text_body,
        "sender_name": template.sender_name,
        "sender_email": template.sender_email,
        "reply_to": template.reply_to,
    }
