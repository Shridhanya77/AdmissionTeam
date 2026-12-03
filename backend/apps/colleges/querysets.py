from .models import College


def public_college_queryset(queryset=None):
    base_queryset = queryset if queryset is not None else College.objects.all()
    return base_queryset.filter(
        status=True,
        verification_status="VERIFIED",
    )
