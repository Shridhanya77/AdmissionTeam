from django.db import migrations


TEMPLATES = [
    (
        "login_otp",
        "Login verification code",
        "Your {site_name} sign-in code",
        "Your sign-in code is {otp_code}. It expires in {expiry_minutes} minutes.",
        ["user_name", "user_email", "otp_code", "site_name", "expiry_minutes"],
    ),
    (
        "forgot_password_otp",
        "Password reset verification code",
        "Your {site_name} password reset code",
        "Your password reset code is {otp_code}. It expires in {expiry_minutes} minutes.",
        ["user_name", "user_email", "otp_code", "site_name", "expiry_minutes"],
    ),
    (
        "email_change_verification",
        "Email change verification code",
        "Confirm your new {site_name} email",
        "Your email change code is {otp_code}. It expires in {expiry_minutes} minutes.",
        ["user_name", "user_email", "otp_code", "site_name", "expiry_minutes"],
    ),
    (
        "change_approval_verification",
        "Institution change verification code",
        "Verify institution profile changes",
        "Your change approval code is {otp_code}. It expires in {expiry_minutes} minutes.",
        ["user_name", "user_email", "otp_code", "site_name", "expiry_minutes"],
    ),
    (
        "school_claim_submitted",
        "School claim received",
        "We received your claim for {institution_name}",
        "Hello {user_name}, your claim for {institution_name} has been received. Track its status at {dashboard_url}.",
        ["user_name", "institution_name", "claim_status", "dashboard_url", "site_name", "site_url", "support_email"],
    ),
    (
        "school_claim_under_review",
        "School claim under review",
        "Your claim for {institution_name} is under review",
        "Hello {user_name}, your claim for {institution_name} is being reviewed. Track its status at {dashboard_url}.",
        ["user_name", "institution_name", "claim_status", "dashboard_url", "site_name", "site_url", "support_email"],
    ),
    (
        "school_claim_info_requested",
        "Additional claim information requested",
        "More information is needed for {institution_name}",
        "Hello {user_name}, please provide the requested information for {institution_name}: {review_note}.",
        ["user_name", "institution_name", "claim_status", "review_note", "dashboard_url", "site_name", "site_url", "support_email"],
    ),
    (
        "school_claim_approved",
        "School claim approved",
        "Your claim for {institution_name} was approved",
        "Hello {user_name}, your claim for {institution_name} was approved. Open your School Admin dashboard: {dashboard_url}.",
        ["user_name", "institution_name", "claim_status", "review_note", "dashboard_url", "site_name", "site_url", "support_email"],
    ),
    (
        "school_claim_rejected",
        "School claim not approved",
        "Your claim for {institution_name} was not approved",
        "Hello {user_name}, your claim for {institution_name} was not approved. Reason: {rejection_reason}.",
        ["user_name", "institution_name", "claim_status", "rejection_reason", "dashboard_url", "site_name", "site_url", "support_email"],
    ),
    (
        "school_ownership_revoked",
        "School ownership revoked",
        "Your access to {institution_name} was revoked",
        "Hello {user_name}, your access to {institution_name} was revoked. Details: {review_note}.",
        ["user_name", "institution_name", "claim_status", "review_note", "dashboard_url", "site_name", "site_url", "support_email"],
    ),
    (
        "school_admin_suspended",
        "School administrator access suspended",
        "School administrator access for {institution_name} is suspended",
        "Hello {user_name}, your administrator access for {institution_name} is suspended. Reason: {suspension_reason}.",
        ["user_name", "institution_name", "claim_status", "suspension_reason", "dashboard_url", "site_name", "site_url", "support_email"],
    ),
    (
        "school_admin_reinstated",
        "School administrator access reactivated",
        "School administrator access for {institution_name} is active again",
        "Hello {user_name}, your administrator access for {institution_name} has been reactivated. {review_note}",
        ["user_name", "institution_name", "claim_status", "review_note", "dashboard_url", "site_name", "site_url", "support_email"],
    ),
]


def seed_templates(apps, schema_editor):
    EmailTemplate = apps.get_model("cms", "EmailTemplate")
    for key, name, subject, text, variables in TEMPLATES:
        html_body = (
            "<p>" + text.replace("{user_name}", "<strong>{user_name}</strong>")
            .replace("{institution_name}", "<strong>{institution_name}</strong>")
            .replace("{otp_code}", "<strong>{otp_code}</strong>")
            .replace("{dashboard_url}", '<a href="{dashboard_url}">View your dashboard</a>')
            + "</p>"
        )
        EmailTemplate.objects.get_or_create(
            key=key,
            defaults={
                "name": name,
                "subject": subject,
                "content": text,
                "text_body": text,
                "html_body": html_body,
                "allowed_variables": variables,
                "enabled": True,
            },
        )


class Migration(migrations.Migration):
    dependencies = [("cms", "0008_seosettings_academic_year_seosettings_affiliation_and_more")]

    operations = [migrations.RunPython(seed_templates, migrations.RunPython.noop)]
