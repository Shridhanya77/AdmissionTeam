import logging
import mimetypes

from django.db import transaction
from django.utils import timezone
from rest_framework import serializers, status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404

from apps.notifications.models import AdminPanelNotification
from apps.notifications.services import send_email_now
from apps.users.models import SchoolAdminProfile, User
from apps.users.permissions import IsStaffAdmin, IsSuperAdmin
from .models import (
    School,
    SchoolClaimAuditLog,
    SchoolClaimDocument,
    SchoolClaimRequest,
    SchoolOwnership,
)

logger = logging.getLogger(__name__)

ALLOWED_DOCUMENT_TYPES = {
    "application/pdf",
    "image/jpeg",
    "image/png",
}
MAX_DOCUMENT_SIZE = 10 * 1024 * 1024


class SchoolClaimDocumentSerializer(serializers.ModelSerializer):
    download_url = serializers.SerializerMethodField()

    class Meta:
        model = SchoolClaimDocument
        fields = ["document_id", "document_type", "original_name", "mime_type", "uploaded_at", "download_url"]

    def get_download_url(self, obj):
        request = self.context.get("request")
        if not request:
            return None
        return request.build_absolute_uri(f"/api/schools/claims/documents/{obj.document_id}/")


class SchoolClaimSerializer(serializers.ModelSerializer):
    documents = SchoolClaimDocumentSerializer(many=True, read_only=True)
    school_name_detail = serializers.CharField(source="school.school_name", read_only=True)
    institution_category = serializers.CharField(source="school.institution_category", read_only=True)

    class Meta:
        model = SchoolClaimRequest
        fields = [
            "claim_id", "school", "school_name_detail", "institution_category",
            "applicant_full_name", "designation", "official_email", "mobile_number",
            "school_name", "relationship", "reason", "status", "email_verified",
            "mobile_verified", "domain_verified", "admin_notes", "submitted_at",
            "updated_at", "reviewed_at", "documents",
        ]
        read_only_fields = [
            "claim_id", "status", "email_verified", "mobile_verified", "domain_verified",
            "admin_notes", "submitted_at", "updated_at", "reviewed_at", "documents",
        ]


class SchoolClaimViewSet(viewsets.ModelViewSet):
    queryset = SchoolClaimRequest.objects.select_related("school", "applicant", "reviewed_by").prefetch_related("documents")
    serializer_class = SchoolClaimSerializer
    http_method_names = ["get", "post", "patch", "head", "options"]

    def get_permissions(self):
        if self.action == "status":
            return [AllowAny()]
        if self.action in {"approve", "reject", "revoke"}:
            return [IsAuthenticated(), IsSuperAdmin()]
        if self.action in {"request_information", "mark_under_review"}:
            return [IsAuthenticated(), IsStaffAdmin()]
        if self.action in {"documents", "retrieve", "list", "create", "mine"}:
            return [IsAuthenticated()]
        return [IsAuthenticated()]

    def get_queryset(self):
        user = self.request.user
        qs = super().get_queryset()
        if user.role in {User.ROLE_SUPER_ADMIN, User.ROLE_STAFF_ADMIN}:
            return qs
        return qs.filter(applicant=user)

    def create(self, request):
        school_id = request.data.get("school")
        try:
            school = School.objects.get(
                pk=school_id,
                institution_category=School.CATEGORY_BOARDING_SCHOOL,
                status=True,
            )
        except School.DoesNotExist:
            return Response({"detail": "Only active school listings can be claimed."}, status=400)

        if hasattr(school, "ownership") and school.ownership.is_active:
            return Response({"detail": "This school already has verified ownership."}, status=409)
        if SchoolClaimRequest.objects.filter(
            school=school,
            status__in=[
                SchoolClaimRequest.STATUS_PENDING,
                SchoolClaimRequest.STATUS_UNDER_REVIEW,
                SchoolClaimRequest.STATUS_INFO_REQUESTED,
            ],
        ).exclude(applicant=request.user).exists():
            return Response(
                {"detail": "Another ownership claim is already active for this school."},
                status=409,
            )

        required = ["applicant_full_name", "designation", "official_email", "mobile_number",
                    "school_name", "relationship", "reason"]
        missing = [field for field in required if not str(request.data.get(field, "")).strip()]
        if missing:
            return Response({field: "This field is required." for field in missing}, status=400)

        authorization = request.FILES.get("authorization")
        if not authorization:
            return Response({"authorization": "An authorization letter is required."}, status=400)

        uploads = [authorization] + [value for value in request.FILES.getlist("supporting_documents")]
        for uploaded in uploads:
            mime = getattr(uploaded, "content_type", "") or mimetypes.guess_type(uploaded.name)[0] or ""
            if uploaded.size > MAX_DOCUMENT_SIZE:
                return Response({"documents": "Each document must be 10 MB or smaller."}, status=400)
            if mime not in ALLOWED_DOCUMENT_TYPES:
                return Response({"documents": "Only PDF, JPG, and PNG documents are accepted."}, status=400)

        try:
            with transaction.atomic():
                active_exists = SchoolClaimRequest.objects.filter(
                    school=school,
                    applicant=request.user,
                    status__in=[
                        SchoolClaimRequest.STATUS_PENDING,
                        SchoolClaimRequest.STATUS_UNDER_REVIEW,
                        SchoolClaimRequest.STATUS_INFO_REQUESTED,
                    ],
                ).exists()
                if active_exists:
                    raise serializers.ValidationError({"detail": "You already have an active claim request for this school."})

                claim = SchoolClaimRequest.objects.create(
                    school=school,
                    applicant=request.user,
                    applicant_full_name=request.data["applicant_full_name"].strip(),
                    designation=request.data["designation"].strip(),
                    official_email=request.data["official_email"].strip(),
                    mobile_number=request.data["mobile_number"].strip(),
                    school_name=request.data["school_name"].strip(),
                    relationship=request.data["relationship"].strip(),
                    reason=request.data["reason"].strip(),
                )
                for index, uploaded in enumerate(uploads):
                    mime = getattr(uploaded, "content_type", "") or mimetypes.guess_type(uploaded.name)[0] or ""
                    SchoolClaimDocument.objects.create(
                        claim=claim,
                        document_type=(
                            SchoolClaimDocument.TYPE_AUTHORIZATION
                            if index == 0
                            else SchoolClaimDocument.TYPE_SUPPORTING
                        ),
                        file=uploaded,
                        original_name=uploaded.name[:255],
                        mime_type=mime,
                    )
                SchoolClaimAuditLog.objects.create(
                    claim=claim,
                    actor=request.user,
                    action="SUBMITTED",
                    to_status=claim.status,
                )
        except serializers.ValidationError:
            raise

        try:
            send_email_now(
                recipient=claim.official_email,
                subject=f"Claim submitted for {school.school_name}",
                notification_type="school_claim_submitted",
                heading="School claim submitted",
                body=f"AdmissionTeam received your ownership claim for {school.school_name}.",
                action_label="View claim status",
                action_url="/dashboard/parent/",
            )
        except Exception as exc:
            logger.warning("School claim submission email failed: %s", exc)

        for user in User.objects.filter(is_active=True).filter(role__in=[User.ROLE_SUPER_ADMIN, User.ROLE_STAFF_ADMIN]):
            AdminPanelNotification.objects.create(
                recipient=user,
                school=school,
                title="New school claim request",
                body=f"{claim.applicant_full_name} submitted a claim for {school.school_name}.",
                url="/dashboard/admin/",
            )

        return Response(SchoolClaimSerializer(claim, context={"request": request}).data, status=201)

    @action(detail=False, methods=["get"], url_path="mine")
    def mine(self, request):
        qs = self.get_queryset()
        page = self.paginate_queryset(qs)
        if page is not None:
            return self.get_paginated_response(SchoolClaimSerializer(page, many=True, context={"request": request}).data)
        return Response(SchoolClaimSerializer(qs, many=True, context={"request": request}).data)

    @action(detail=False, methods=["get"], url_path="status")
    def status(self, request):
        school_id = request.query_params.get("school")
        if not school_id:
            return Response({"detail": "A school id is required."}, status=400)
        school = School.objects.filter(pk=school_id).first()
        if not school or school.institution_category != School.CATEGORY_BOARDING_SCHOOL:
            return Response({"eligible": False, "claimed": False, "status": "NOT_ELIGIBLE"})
        claimed = getattr(school, "ownership", None)
        if claimed and claimed.is_active:
            return Response({"eligible": False, "claimed": True, "status": "VERIFIED"})
        if request.user.is_authenticated:
            claim = SchoolClaimRequest.objects.filter(school=school, applicant=request.user).order_by("-submitted_at").first()
            if claim:
                return Response({"eligible": True, "claimed": False, "status": claim.status, "claim_id": str(claim.claim_id)})
        return Response({"eligible": True, "claimed": False, "status": "UNCLAIMED"})

    def perform_update(self, serializer):
        raise serializers.ValidationError({"detail": "Claim status and ownership fields cannot be changed by an applicant."})

    def _set_status(self, claim, request, status_value, note=""):
        from_status = claim.status
        claim.status = status_value
        claim.admin_notes = note or claim.admin_notes
        claim.reviewed_by = request.user
        claim.reviewed_at = timezone.now()
        claim.save(update_fields=["status", "admin_notes", "reviewed_by", "reviewed_at", "updated_at"])
        SchoolClaimAuditLog.objects.create(
            claim=claim,
            actor=request.user,
            action=status_value,
            from_status=from_status,
            to_status=status_value,
            note=note,
        )
        return claim

    @action(detail=True, methods=["post"])
    def mark_under_review(self, request, pk=None):
        claim = self.get_object()
        claim = self._set_status(claim, request, SchoolClaimRequest.STATUS_UNDER_REVIEW, request.data.get("note", ""))
        return Response(SchoolClaimSerializer(claim, context={"request": request}).data)

    @action(detail=True, methods=["post"], url_path="request-information")
    def request_information(self, request, pk=None):
        claim = self.get_object()
        note = str(request.data.get("note", "")).strip()
        if not note:
            return Response({"detail": "A request for additional information is required."}, status=400)
        claim = self._set_status(claim, request, SchoolClaimRequest.STATUS_INFO_REQUESTED, note)
        try:
            send_email_now(
                recipient=claim.official_email,
                subject=f"Additional information requested for {claim.school.school_name}",
                notification_type="school_claim_info_requested",
                heading="Additional information requested",
                body=note,
                action_label="View claim",
                action_url="/dashboard/parent/",
            )
        except Exception as exc:
            logger.warning("School claim information-request email failed: %s", exc)
        return Response(SchoolClaimSerializer(claim, context={"request": request}).data)

    @action(detail=True, methods=["post"])
    def approve(self, request, pk=None):
        claim = self.get_object()
        if claim.status == SchoolClaimRequest.STATUS_APPROVED:
            return Response({"detail": "This claim is already approved."}, status=409)
        note = str(request.data.get("note", "")).strip()
        with transaction.atomic():
            ownership, _ = SchoolOwnership.objects.select_for_update().get_or_create(
                school=claim.school,
                defaults={
                    "owner": claim.applicant,
                    "claim": claim,
                    "approved_by": request.user,
                },
            )
            if not ownership.is_active:
                ownership.owner = claim.applicant
                ownership.claim = claim
                ownership.approved_by = request.user
                ownership.approved_at = timezone.now()
                ownership.revoked_at = None
                ownership.revoked_by = None
                ownership.is_active = True
                ownership.save()

            profile, _ = SchoolAdminProfile.objects.get_or_create(
                user=claim.applicant,
                defaults={
                    "school": claim.school,
                    "college": None,
                    "designation": claim.designation,
                },
            )
            profile.school = claim.school
            profile.college = None
            profile.designation = claim.designation
            profile.save(update_fields=["school", "college", "designation"])

            claim.applicant.role = User.ROLE_SCHOOL_ADMIN
            claim.applicant.save(update_fields=["role"])

            claim.status = SchoolClaimRequest.STATUS_APPROVED
            claim.admin_notes = note or claim.admin_notes
            claim.reviewed_by = request.user
            claim.reviewed_at = timezone.now()
            claim.save(update_fields=["status", "admin_notes", "reviewed_by", "reviewed_at", "updated_at"])
            claim.school.verification_status = "VERIFIED"
            claim.school.save(update_fields=["verification_status"])
            SchoolClaimAuditLog.objects.create(
                claim=claim, actor=request.user, action="APPROVED",
                from_status=SchoolClaimRequest.STATUS_PENDING, to_status=claim.status, note=note,
            )

        try:
            send_email_now(
                recipient=claim.official_email,
                subject=f"Your claim for {claim.school.school_name} was approved",
                notification_type="school_claim_approved",
                heading="School claim approved",
                body=f"You now have School Admin access for {claim.school.school_name}.",
                action_label="Open School Admin",
                action_url="/dashboard/school/",
            )
        except Exception as exc:
            logger.warning("School claim approval email failed: %s", exc)
        return Response(SchoolClaimSerializer(claim, context={"request": request}).data)

    @action(detail=True, methods=["post"])
    def reject(self, request, pk=None):
        claim = self.get_object()
        note = str(request.data.get("note", "")).strip()
        claim = self._set_status(claim, request, SchoolClaimRequest.STATUS_REJECTED, note)
        try:
            send_email_now(
                recipient=claim.official_email,
                subject=f"Your claim for {claim.school.school_name} was rejected",
                notification_type="school_claim_rejected",
                heading="School claim rejected",
                body=note or "The ownership claim was not approved after verification.",
                action_label="View claim",
                action_url="/dashboard/parent/",
            )
        except Exception as exc:
            logger.warning("School claim rejection email failed: %s", exc)
        return Response(SchoolClaimSerializer(claim, context={"request": request}).data)

    @action(detail=True, methods=["post"])
    def revoke(self, request, pk=None):
        claim = self.get_object()
        note = str(request.data.get("note", "")).strip()
        with transaction.atomic():
            ownership = SchoolOwnership.objects.select_for_update().filter(school=claim.school, is_active=True).first()
            if ownership:
                ownership.is_active = False
                ownership.revoked_at = timezone.now()
                ownership.revoked_by = request.user
                ownership.save(update_fields=["is_active", "revoked_at", "revoked_by"])
            if claim.applicant.role == User.ROLE_SCHOOL_ADMIN:
                claim.applicant.role = User.ROLE_PARENT
                claim.applicant.save(update_fields=["role"])
            profile = SchoolAdminProfile.objects.filter(user=claim.applicant, school=claim.school).first()
            if profile:
                profile.school = None
                profile.save(update_fields=["school"])
            claim.school.verification_status = "UNVERIFIED"
            claim.school.save(update_fields=["verification_status"])
            claim.status = SchoolClaimRequest.STATUS_REJECTED
            claim.save(update_fields=["status", "updated_at"])
            SchoolClaimAuditLog.objects.create(
                claim=claim, actor=request.user, action="OWNERSHIP_REVOKED",
                from_status=SchoolClaimRequest.STATUS_APPROVED, to_status=claim.status, note=note,
            )
        try:
            send_email_now(
                recipient=claim.official_email,
                subject=f"Ownership revoked for {claim.school.school_name}",
                notification_type="school_ownership_revoked",
                heading="School ownership revoked",
                body=note or "Your School Admin access for this institution was revoked.",
                action_label="View account",
                action_url="/dashboard/parent/",
            )
        except Exception as exc:
            logger.warning("School ownership revocation email failed: %s", exc)
        return Response(SchoolClaimSerializer(claim, context={"request": request}).data)


class ClaimDocumentDownloadView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, document_id):
        document = get_object_or_404(SchoolClaimDocument.objects.select_related("claim", "claim__applicant"), pk=document_id)
        if request.user.role not in {User.ROLE_SUPER_ADMIN, User.ROLE_STAFF_ADMIN}:
            if document.claim.applicant_id != request.user.id:
                raise Http404
        try:
            file_obj = document.file.open("rb")
        except Exception:
            raise Http404
        return FileResponse(
            file_obj,
            as_attachment=True,
            filename=document.original_name,
            content_type=document.mime_type or "application/octet-stream",
        )
