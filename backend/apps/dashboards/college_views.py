from django.core.exceptions import ObjectDoesNotExist
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.admissions.models import AdmissionEnquiry
from apps.reviews.models import Review
from apps.subscriptions.access import subscription_summary, viewer_can_see_contacts
from apps.users.models import User

from .views import _enquiry_row, _month_start


class CollegeDashboardView(APIView):
    """College administrators see their own leads and subscription access."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        if getattr(request.user, "role", None) != User.ROLE_SCHOOL_ADMIN:
            return Response(
                {"detail": "This dashboard is for college administrator accounts."},
                status=403,
            )
        try:
            college = request.user.school_admin_profile.college
        except ObjectDoesNotExist:
            college = None
        if college is None:
            return Response(
                {"detail": "This dashboard is for college administrator accounts."},
                status=403,
            )

        enquiries = AdmissionEnquiry.objects.filter(college=college)
        reviews = Review.objects.filter(college=college)
        rows = enquiries.select_related(
            "college",
            "parent_profile__user",
            "child",
            "applying_for_grade",
            "academic_year",
        ).order_by("-created_at")[:100]
        return Response(
            {
                "college": {
                    "college_id": str(college.college_id),
                    "college_name": college.college_name,
                    "verification_status": college.verification_status,
                    "city_name": college.city.city_name if college.city_id else "",
                    "state_name": college.state.state_name if college.state_id else "",
                },
                "stats": {
                    "enquiries_total": enquiries.count(),
                    "enquiries_new": enquiries.filter(status="NEW").count(),
                    "enquiries_this_month": enquiries.filter(
                        created_at__gte=_month_start()
                    ).count(),
                    "reviews_published": reviews.filter(
                        status=Review.STATUS_PUBLISHED
                    ).count(),
                    "reviews_pending": reviews.filter(
                        status=Review.STATUS_PENDING
                    ).count(),
                },
                "subscription": subscription_summary(college),
                "recent_enquiries": [
                    _enquiry_row(
                        row,
                        include_contacts=viewer_can_see_contacts(request.user, row),
                    )
                    for row in rows
                ],
            }
        )
