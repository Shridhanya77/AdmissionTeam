from django.core.exceptions import ObjectDoesNotExist
from rest_framework import serializers
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.admissions.models import AdmissionEnquiry
from apps.colleges.profile_changes import submit_college_profile_changes
from apps.reviews.models import Review
from apps.subscriptions.access import subscription_summary, viewer_can_see_contacts
from apps.users.models import User

from .views import _enquiry_row, _month_start


class CollegeProfileChangeSerializer(serializers.Serializer):
    college_name = serializers.CharField(required=False, max_length=255)
    address = serializers.CharField(required=False, allow_blank=True, max_length=500)
    locality = serializers.CharField(required=False, allow_blank=True, max_length=255)
    pincode = serializers.CharField(required=False, allow_blank=True, max_length=20)
    phone = serializers.CharField(required=False, allow_blank=True, max_length=50)
    email = serializers.EmailField(required=False, allow_blank=True)
    website = serializers.URLField(required=False, allow_blank=True, max_length=500)
    about = serializers.CharField(required=False, allow_blank=True)
    established_year = serializers.IntegerField(
        required=False,
        allow_null=True,
        min_value=1000,
        max_value=9999,
    )
    logo_url = serializers.URLField(required=False, allow_blank=True, max_length=500)
    cover_image_url = serializers.URLField(required=False, allow_blank=True, max_length=500)


class CollegeDashboardView(APIView):
    """College administrators see their own leads and subscription access."""

    permission_classes = [IsAuthenticated]

    def _college_for_user(self, user):
        if getattr(user, "role", None) != User.ROLE_SCHOOL_ADMIN:
            return None
        try:
            return user.school_admin_profile.college
        except ObjectDoesNotExist:
            return None

    def get(self, request):
        college = self._college_for_user(request.user)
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
                    "address": college.address,
                    "locality": college.locality,
                    "pincode": college.pincode,
                    "phone": college.phone,
                    "email": college.email,
                    "website": college.website,
                    "about": college.about,
                    "established_year": college.established_year,
                    "logo_url": college.logo_url,
                    "cover_image_url": college.cover_image_url,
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

    def post(self, request):
        college = self._college_for_user(request.user)
        if college is None:
            return Response(
                {"detail": "This dashboard is for college administrator accounts."},
                status=403,
            )
        serializer = CollegeProfileChangeSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=400)
        if not serializer.validated_data:
            return Response(
                {"detail": "Submit at least one profile field."},
                status=400,
            )
        try:
            change = submit_college_profile_changes(
                college,
                request.user,
                serializer.validated_data,
            )
        except ValueError as error:
            return Response({"detail": str(error)}, status=400)
        if change is None:
            return Response({"detail": "There are no profile changes awaiting review."})
        return Response(
            {
                "detail": "College profile changes were sent for Super Admin approval.",
                "change_id": str(change.pk),
                "status": change.status,
            },
            status=201,
        )
