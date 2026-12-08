"""URL templates that match routes the Next.js app already serves.

Templates outside this allowlist are rejected. Saving a template never rewrites
institution slugs. Explicit redirects are stored separately.
"""

from django.core.exceptions import ValidationError

from .models import UrlTemplate, _normalise_path

SUPPORTED_PATTERNS = {
    "homepage": ["/",],
    "school_listing": ["/schools/"],
    "boarding_listing": ["/schools/boarding/"],
    "day_listing": ["/schools/day/"],
    "engineering_listing": ["/colleges/engineering/"],
    "management_listing": ["/colleges/management/"],
    "state_page": ["/{state}/"],
    "city_page": ["/{state}/{city}/"],
    "school_detail": ["/{state}/{city}/school/{slug}/"],
    "college_detail": ["/{state}/{city}/college/{slug}/", "/colleges/{slug}/"],
    "blog": ["/blogs/{slug}/"],
    "static_page": ["/{slug}/"],
}

SAMPLE_VALUES = {
    "state": "maharashtra",
    "city": "pune",
    "slug": "sample-institution",
}


def normalise_pattern(pattern):
    text = (pattern or "").strip()
    if not text.startswith("/"):
        text = f"/{text}"
    if text != "/" and not text.endswith("/"):
        text = f"{text}/"
    return text


def validate_template(key, pattern):
    allowed = SUPPORTED_PATTERNS.get(key)
    normalised = normalise_pattern(pattern)
    if allowed is None or normalised not in allowed:
        raise ValidationError(
            {"pattern": "This pattern is not served by the current website routes. Choose one of the supported patterns."}
        )
    return normalised


def render_pattern(pattern, values=None):
    rendered = normalise_pattern(pattern)
    for token, sample in {**SAMPLE_VALUES, **(values or {})}.items():
        rendered = rendered.replace("{" + token + "}", sample)
    return _normalise_path(rendered)


def dry_run(template, proposed_pattern):
    """Show the public path change without writing slugs or redirects."""
    current = render_pattern(template.pattern)
    proposed = render_pattern(validate_template(template.key, proposed_pattern))
    return {
        "key": template.key,
        "current_example": current,
        "proposed_example": proposed,
        "slugs_modified": False,
        "institution_records_modified": 0,
        "redirects_created": 0,
        "changed": current != proposed,
        "message": (
            "Existing institution slugs stay unchanged. "
            "Confirming only updates the generation rule. "
            "Create a redirect if an old public path must keep working."
        ),
    }


def active_templates():
    return UrlTemplate.objects.filter(is_active=True)
