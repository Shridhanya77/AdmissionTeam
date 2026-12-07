from dataclasses import dataclass

from django.utils import timezone
from django.utils.crypto import salted_hmac

from apps.schools.engagement import _visitor_uuid, attach_visitor_cookie

from .models import College, CollegeEngagement


@dataclass(frozen=True)
class CollegeEngagementResult:
    created: bool
    visitor_cookie: str | None = None


def record_college_engagement(
    college: College,
    event_type: str,
    request,
    *,
    occurred_at=None,
) -> CollegeEngagementResult:
    occurred_at = occurred_at or timezone.now()
    user = request.user if getattr(request.user, "is_authenticated", False) else None
    visitor_cookie = None
    if user:
        identity = f"user:{user.pk}"
    else:
        visitor_id, visitor_cookie = _visitor_uuid(request)
        identity = f"visitor:{visitor_id}"
    identity_hash = salted_hmac(
        "admissionteam.college-engagement.identity.v1",
        identity,
        algorithm="sha256",
    ).hexdigest()

    _, created = CollegeEngagement.objects.get_or_create(
        college=college,
        event_type=event_type,
        identity_hash=identity_hash,
        dedupe_bucket=occurred_at.date(),
        defaults={"user": user},
    )
    return CollegeEngagementResult(created=created, visitor_cookie=visitor_cookie)


__all__ = ["CollegeEngagementResult", "attach_visitor_cookie", "record_college_engagement"]
