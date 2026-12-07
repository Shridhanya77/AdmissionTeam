from rest_framework import serializers
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.schools.throttles import (
    SchoolEngagementIPThrottle,
    SchoolEngagementVisitorThrottle,
)

from .engagement import attach_visitor_cookie, record_college_engagement
from .models import CollegeEngagement
from .querysets import public_college_queryset


PUBLIC_ENGAGEMENT_EVENTS = (
    CollegeEngagement.EVENT_PROFILE_VIEW,
    CollegeEngagement.EVENT_LISTING_CLICK,
    CollegeEngagement.EVENT_SEARCH_RESULT_CLICK,
)


class CollegeEngagementInputSerializer(serializers.Serializer):
    college_id = serializers.UUIDField()
    event_type = serializers.ChoiceField(choices=PUBLIC_ENGAGEMENT_EVENTS)


class CollegeEngagementView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [SchoolEngagementVisitorThrottle, SchoolEngagementIPThrottle]

    def post(self, request):
        serializer = CollegeEngagementInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        college = public_college_queryset().filter(
            pk=serializer.validated_data["college_id"],
        ).first()
        if college is None:
            return Response({"detail": "College not found."}, status=404)

        result = record_college_engagement(
            college,
            serializer.validated_data["event_type"],
            request,
        )
        response = Response({"recorded": result.created})
        return attach_visitor_cookie(response, result.visitor_cookie)
