from django.db import migrations


def seed_admission_email_templates(apps, schema_editor):
    EmailTemplate = apps.get_model("cms", "EmailTemplate")
    templates = [
        (
            "admission_enquiry_confirmation",
            "Admission enquiry confirmation",
            "Your admission enquiry for {institution_name}",
            "Your enquiry for {institution_name} has been received. Reference: {enquiry_code}.",
            ["institution_name", "enquiry_code", "site_name", "site_url"],
        ),
        (
            "school_admission_enquiry",
            "Institution enquiry notification",
            "New admission enquiry for {institution_name}",
            "A family submitted an admission enquiry for {institution_name}. Reference: {enquiry_code}.",
            ["institution_name", "enquiry_code", "site_name", "site_url"],
        ),
        (
            "platform_admission_enquiry",
            "Platform enquiry notification",
            "New admission enquiry requires review: {institution_name}",
            "A family submitted an enquiry for {institution_name}. Reference: {enquiry_code}. Review the lead and coordinate follow-up.",
            ["institution_name", "enquiry_code", "site_name", "site_url"],
        ),
        (
            "password_reset",
            "Password reset",
            "Password reset requested for {site_name}",
            "A password reset was requested for your {site_name} account. Use this link: {reset_url}",
            ["reset_url", "site_name", "site_url", "support_email"],
        ),
    ]
    for key, name, subject, content, variables in templates:
        EmailTemplate.objects.get_or_create(
            key=key,
            defaults={
                "name": name,
                "subject": subject,
                "content": content,
                "text_body": content,
                "html_body": "<p>" + content.replace("{institution_name}", "<strong>{institution_name}</strong>").replace("{enquiry_code}", "<strong>{enquiry_code}</strong>").replace("{site_name}", "<strong>{site_name}</strong>").replace("{reset_url}", "<a href=\"{reset_url}\">Reset password</a>") + "</p>",
                "allowed_variables": variables,
                "enabled": True,
            },
        )


class Migration(migrations.Migration):
    dependencies = [
        ("cms", "0006_navigation_keys_and_section_visibility"),
    ]

    operations = [
        migrations.RunPython(seed_admission_email_templates, migrations.RunPython.noop),
    ]
