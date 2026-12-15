import logging
import mimetypes
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError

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
from apps.notifications.email_provider import EmailDeliveryError
from apps.schools.claim_notifications import send_claim_notification
from apps.contact_validation import normalize_phone_number
from apps.turnstile import verify_turnstile
from apps.users.models import SchoolAdminProfile, User
from apps.users.permissions import IsSuperAdmin
from apps.colleges.models import College
from .models import (
    School,
    SchoolClaimAuditLog,
    SchoolClaimDocument,
    SchoolClaimRequest,
    SchoolOwnership,
    SchoolClaimVerification,
)

logger = logging.getLogger(__name__)

ALLOWED_DOCUMENT_TYPES = {
    "application/pdf",
    "image/jpeg",
    "image/png",
}
MAX_DOCUMENT_SIZE = 10 * 1024 * 1024
ACTIVE_CLAIM_STATUSES = [
    SchoolClaimRequest.STATUS_PENDING,
    SchoolClaimRequest.STATUS_UNDER_REVIEW,
    SchoolClaimRequest.STATUS_INFO_REQUESTED,
]


def _institution_query(institution_type, institution):
    return {"college" if institution_type == "COLLEGE" else "school": institution}


def _get_institution(institution_type, institution_id, *, lock=False, active_only=False):
    if institution_type == "COLLEGE":
        queryset = College.objects.all()
        if active_only:
            queryset = queryset.filter(status=True)
    else:
        queryset = School.objects.all()
        if active_only:
            queryset = queryset.filter(status=True)
    if lock:
        queryset = queryset.select_for_update()
    return queryset.get(pk=institution_id)


def _parse_institution_data(data):
    institution_type = str(data.get("institution_type", "")).strip().upper()
    if not institution_type:
        institution_type = "COLLEGE" if data.get("college_id") or data.get("college") else "SCHOOL"
    if institution_type not in {"SCHOOL", "COLLEGE"}:
        raise ValueError("Choose a school or college.")
    institution_id = (
        data.get("institution_id")
        or data.get("college_id" if institution_type == "COLLEGE" else "school_id")
        or data.get("college" if institution_type == "COLLEGE" else "school")
    )
    if not institution_id:
        raise ValueError("Choose an existing school or college.")
    return institution_type, institution_id


def can_review_claims(user):
    if not getattr(user, "is_authenticated", False):
        return False
    if getattr(user, "is_superuser", False) or user.role == User.ROLE_SUPER_ADMIN:
        return True
    return bool(
        user.role == User.ROLE_STAFF_ADMIN
        and user.has_perm("schools.view_schoolclaimrequest")
    )


class IsClaimReviewer(IsAuthenticated):
    def has_permission(self, request, view):
        return super().has_permission(request, view) and can_review_claims(request.user)


class IsClaimProcessor(IsAuthenticated):
    def has_permission(self, request, view):
        user = request.user
        return super().has_permission(request, view) and bool(
            user.is_superuser
            or user.role == User.ROLE_SUPER_ADMIN
            or (
                user.role == User.ROLE_STAFF_ADMIN
                and user.has_perm("schools.change_schoolclaimrequest")
            )
        )


class IsClaimSuperAdmin(IsAuthenticated):
    def has_permission(self, request, view):
        user = request.user
        return super().has_permission(request, view) and bool(
            user.is_superuser or user.role == User.ROLE_SUPER_ADMIN
        )


def _is_supported_document(uploaded, mime):
    content = uploaded.read(8)
    uploaded.seek(0)
    return (
        (content.startswith(b"%PDF-") and mime == "application/pdf")
        or (content.startswith(b"\xff\xd8\xff") and mime == "image/jpeg")
        or (content.startswith(b"\x89PNG\r\n\x1a\n") and mime == "image/png")
    )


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
    school_name_detail = serializers.SerializerMethodField()
    institution_category = serializers.SerializerMethodField()
    institution_type = serializers.SerializerMethodField()
    audit_history = serializers.SerializerMethodField()

    class Meta:
        model = SchoolClaimRequest
        fields = [
            "claim_id", "school", "college", "school_name_detail", "institution_category",
            "institution_type",
            "applicant_full_name", "designation", "official_email", "mobile_number",
            "school_name", "relationship", "reason", "status", "email_verified",
            "mobile_verified", "domain_verified", "admin_notes",
            "requested_information", "applicant_message", "submitted_at", "updated_at", "reviewed_at",
            "documents", "audit_history",
            "ownership_suspended", "suspension_reason",
        ]
        read_only_fields = [
            "claim_id", "status", "email_verified", "mobile_verified", "domain_verified",
            "admin_notes", "submitted_at", "updated_at", "reviewed_at", "documents",
            "requested_information", "audit_history",
            "applicant_message",
        ]

    def get_audit_history(self, obj):
        return [
            {
                "action": event.action,
                "from_status": event.from_status,
                "to_status": event.to_status,
                "note": event.note,
                "actor": event.actor.get_username(),
                "created_at": event.created_at,
            }
            for event in obj.audit_logs.select_related("actor").all()
        ]

    def get_school_name_detail(self, obj):
        institution = obj.school or obj.college
        return institution.school_name if obj.school_id else institution.college_name

    def get_institution_category(self, obj):
        if obj.school_id:
            return obj.school.institution_category
        return "COLLEGE"

    def get_institution_type(self, obj):
        return "SCHOOL" if obj.school_id else "COLLEGE"

    def get_ownership_suspended(self, obj):
        ownership = obj.ownership_assignments.filter(is_active=True).first()
        return bool(ownership and ownership.is_suspended)

    def get_suspension_reason(self, obj):
        ownership = obj.ownership_assignments.filter(is_active=True).first()
        if not ownership or not ownership.is_suspended:
            return ""
        return ownership.suspension_reason

    ownership_suspended = serializers.SerializerMethodField()
    suspension_reason = serializers.SerializerMethodField()

    def to_representation(self, instance):
        result = super().to_representation(instance)
        request = self.context.get("request")
        if request and not can_review_claims(request.user):
            result.pop("admin_notes", None)
            result["audit_history"] = [
                {key: value for key, value in item.items() if key != "note"}
                for item in result["audit_history"]
            ]
        return result


class SchoolClaimViewSet(viewsets.ModelViewSet):
    queryset = SchoolClaimRequest.objects.select_related(
        "school",
        "college",
        "applicant",
        "reviewed_by",
    ).prefetch_related("documents")
    serializer_class = SchoolClaimSerializer
    http_method_names = ["get", "post", "patch", "head", "options"]

    def get_permissions(self):
        if self.action == "register":
            return [AllowAny()]
        if self.action == "status":
            return [AllowAny()]
        if self.action in {
            "approve", "reject", "revoke", "verify_contact", "add_internal_note",
            "suspend_ownership", "reinstate_ownership",
        }:
            return [IsClaimSuperAdmin()]
        if self.action in {"request_information", "mark_under_review"}:
            return [IsClaimProcessor()]
        if self.action == "list":
            return [IsClaimReviewer()]
        return [IsAuthenticated()]

    def get_throttles(self):
        if self.action == "register":
            from apps.notifications.throttles import RegistrationEmailThrottle

            return [RegistrationEmailThrottle()]
        return super().get_throttles()

    def get_queryset(self):
        user = self.request.user
        qs = super().get_queryset()
        if can_review_claims(user):
            return qs
        return qs.filter(applicant=user)

    def create(self, request):
        if request.user.role not in {User.ROLE_PARENT, User.ROLE_SCHOOL_CLAIMANT}:
            return Response({"detail": "Sign in with a school representative account to submit an ownership claim."}, status=403)
        if not request.user.is_email_verified:
            return Response({"detail": "Verify your account email before submitting a claim."}, status=403)
        try:
            institution_type, institution_id = _parse_institution_data(request.data)
        except ValueError as exc:
            return Response({"detail": str(exc)}, status=400)

        required = ["applicant_full_name", "designation", "official_email", "mobile_number",
                    "relationship", "reason"]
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
            if mime not in ALLOWED_DOCUMENT_TYPES or not _is_supported_document(uploaded, mime):
                return Response({"documents": "Only PDF, JPG, and PNG documents are accepted."}, status=400)

        try:
            with transaction.atomic():
                try:
                    institution = _get_institution(
                        institution_type,
                        institution_id,
                        lock=True,
                        active_only=True,
                    )
                except (School.DoesNotExist, College.DoesNotExist, ValueError, TypeError):
                    return Response({"detail": "Choose an active existing school or college listing."}, status=400)
                if institution_type == "SCHOOL" and institution.institution_category in {
                    School.CATEGORY_MANAGEMENT_COLLEGE,
                    School.CATEGORY_ENGINEERING_COLLEGE,
                }:
                    return Response({"detail": "Choose the existing college listing to submit a college claim."}, status=400)
                institution_filter = _institution_query(institution_type, institution)
                if SchoolOwnership.objects.filter(**institution_filter, is_active=True).exists():
                    return Response({"detail": "This institution has already been claimed."}, status=409)
                active_exists = SchoolClaimRequest.objects.filter(
                    **institution_filter,
                    status__in=ACTIVE_CLAIM_STATUSES,
                ).exists()
                if active_exists:
                    return Response(
                        {"detail": "This institution's claim application is currently under review. Please contact AdmissionTeam for assistance."},
                        status=409,
                    )

                if str(request.data.get("official_email", "")).strip().lower() != request.user.email.lower():
                    raise serializers.ValidationError({"official_email": "Use the verified email address on your account."})

                claim = SchoolClaimRequest.objects.create(
                    **institution_filter,
                    applicant=request.user,
                    applicant_full_name=request.data["applicant_full_name"].strip(),
                    designation=request.data["designation"].strip(),
                    official_email=request.data["official_email"].strip(),
                    mobile_number=request.data["mobile_number"].strip(),
                    school_name=(
                        institution.school_name
                        if institution_type == "SCHOOL"
                        else institution.college_name
                    ),
                    relationship=request.data["relationship"].strip(),
                    reason=request.data["reason"].strip(),
                    email_verified=request.user.is_email_verified,
                    mobile_verified=False,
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
            send_claim_notification(
                claim,
                subject=f"Claim submitted for {claim.institution_name}",
                notification_type="school_claim_submitted",
                heading="Institution claim submitted",
                body=f"AdmissionTeam received your ownership claim for {claim.institution_name}.",
            )
        except EmailDeliveryError as exc:
            logger.warning("School claim submission email failed: %s", exc)

        for user in User.objects.filter(is_active=True).filter(role__in=[User.ROLE_SUPER_ADMIN, User.ROLE_STAFF_ADMIN]):
            AdminPanelNotification.objects.create(
                recipient=user,
                **institution_filter,
                title="New institution claim request",
                body=f"{claim.applicant_full_name} submitted a claim for {claim.institution_name}.",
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
        try:
            institution_type, institution_id = _parse_institution_data(request.query_params)
        except ValueError as exc:
            return Response({"detail": str(exc)}, status=400)
        try:
            institution = _get_institution(institution_type, institution_id)
        except (ValueError, TypeError):
            institution = None
        except (School.DoesNotExist, College.DoesNotExist):
            institution = None
        if not institution:
            return Response({"eligible": False, "claimed": False, "status": "NOT_ELIGIBLE"})
        if institution_type == "SCHOOL" and institution.institution_category in {
            School.CATEGORY_MANAGEMENT_COLLEGE,
            School.CATEGORY_ENGINEERING_COLLEGE,
        }:
            return Response({"eligible": False, "claimed": False, "status": "NOT_ELIGIBLE"})
        institution_filter = _institution_query(institution_type, institution)
        claimed = SchoolOwnership.objects.filter(**institution_filter, is_active=True).first()
        if claimed and claimed.is_active:
            return Response({"eligible": False, "claimed": True, "status": "VERIFIED"})
        previous_claim = SchoolClaimRequest.objects.filter(
            **institution_filter,
            status=SchoolClaimRequest.STATUS_REVOKED,
        ).order_by("-submitted_at").first()
        if previous_claim:
            return Response({"eligible": True, "claimed": False, "status": "REVOKED"})
        active_claim = SchoolClaimRequest.objects.filter(
            **institution_filter,
            status__in=ACTIVE_CLAIM_STATUSES,
        ).order_by("-submitted_at").first()
        if active_claim:
            return Response({"eligible": False, "claimed": False, "status": "PENDING"})
        if request.user.is_authenticated:
            claim = SchoolClaimRequest.objects.filter(
                **institution_filter,
                applicant=request.user,
            ).order_by("-submitted_at").first()
            if claim:
                return Response({"eligible": True, "claimed": False, "status": claim.status, "claim_id": str(claim.claim_id)})
        return Response({"eligible": True, "claimed": False, "status": "UNCLAIMED"})

    @action(detail=False, methods=["post"], url_path="register")
    def register(self, request):
        verify_turnstile(request)
        try:
            institution_type, institution_id = _parse_institution_data(request.data)
        except ValueError as exc:
            return Response({"detail": str(exc)}, status=400)
        try:
            institution = _get_institution(
                institution_type,
                institution_id,
                active_only=True,
            )
        except (School.DoesNotExist, College.DoesNotExist, ValueError, TypeError):
            return Response({"detail": "Choose a valid active school or college listing."}, status=400)
        if institution_type == "SCHOOL" and institution.institution_category in {
            School.CATEGORY_MANAGEMENT_COLLEGE,
            School.CATEGORY_ENGINEERING_COLLEGE,
        }:
            return Response({"detail": "Choose the existing college listing to register a college claim."}, status=400)

        full_name = str(request.data.get("full_name", "")).strip()
        designation = str(request.data.get("designation", "")).strip()
        email = str(request.data.get("email", "")).strip().lower()
        username = str(request.data.get("username", "")).strip()
        phone = str(request.data.get("phone", "")).strip()
        password = str(request.data.get("password", ""))
        password_confirm = str(request.data.get("password_confirm", ""))
        if not full_name or not designation or not email or not username or not phone:
            return Response({"detail": "Complete your name, designation, email, username, and mobile number."}, status=400)
        if password != password_confirm:
            return Response({"password_confirm": "Passwords do not match."}, status=400)
        try:
            normalized_phone = normalize_phone_number(phone)
        except DjangoValidationError as exc:
            return Response({"phone": exc.messages}, status=400)
        if User.objects.filter(email__iexact=email).exists():
            return Response({"detail": "An account already uses this email. Sign in to continue the claim."}, status=409)
        if User.objects.filter(username__iexact=username).exists():
            return Response({"username": "This username is already taken."}, status=400)

        user_candidate = User(username=username, email=email, first_name=full_name.split()[0], phone=normalized_phone)
        try:
            validate_password(password, user_candidate)
        except DjangoValidationError as exc:
            return Response({"password": exc.messages}, status=400)

        from apps.notifications.otp import OtpError, issue_otp

        try:
            with transaction.atomic():
                institution = _get_institution(
                    institution_type,
                    institution.pk,
                    lock=True,
                    active_only=True,
                )
                if institution_type == "SCHOOL" and institution.institution_category in {
                    School.CATEGORY_MANAGEMENT_COLLEGE,
                    School.CATEGORY_ENGINEERING_COLLEGE,
                }:
                    return Response({"detail": "Choose the existing college listing to register a college claim."}, status=400)
                institution_filter = _institution_query(institution_type, institution)
                if SchoolOwnership.objects.filter(**institution_filter, is_active=True).exists():
                    return Response({"detail": "This institution has already been claimed."}, status=409)
                if SchoolClaimRequest.objects.filter(
                    **institution_filter,
                    status__in=ACTIVE_CLAIM_STATUSES,
                ).exists():
                    return Response(
                        {"detail": "This institution's claim application is currently under review. Please contact AdmissionTeam for assistance."},
                        status=409,
                    )
                if User.objects.filter(email__iexact=email).exists():
                    return Response({"detail": "An account already uses this email. Sign in to continue the claim."}, status=409)
                if User.objects.filter(username__iexact=username).exists():
                    return Response({"username": "This username is already taken."}, status=400)
                user = User.objects.create_user(
                    username=username,
                    email=email,
                    password=password,
                    first_name=full_name.split()[0],
                    last_name=" ".join(full_name.split()[1:]),
                    phone=normalized_phone,
                    role=User.ROLE_SCHOOL_CLAIMANT,
                    is_active=True,
                    is_email_verified=False,
                )
                code = issue_otp(
                    user,
                    "register",
                    client_ip=request.META.get("REMOTE_ADDR", ""),
                )
        except OtpError as exc:
            logger.warning("Claim registration OTP delivery failed: %s", exc.code)
            return Response(
                {"detail": "Verification email could not be sent, so the account was not created. Try again shortly."},
                status=503,
            )
        except Exception:
            raise

        from django.conf import settings as django_settings

        response = {
            "detail": f"Check your email for a verification code. Your {institution_type.lower()} claim is not submitted until you complete the application.",
            "otp_required": True,
            "purpose": "register",
            "email": email,
        }
        if django_settings.OTP_DEV_DELIVERY and code:
            response["debug_code"] = code
        return Response(response, status=201)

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
        with transaction.atomic():
            _get_institution(
                claim.institution_type,
                claim.college_id or claim.school_id,
                lock=True,
            )
            claim = SchoolClaimRequest.objects.select_for_update().get(pk=claim.pk)
            if claim.status not in {
                SchoolClaimRequest.STATUS_PENDING,
                SchoolClaimRequest.STATUS_UNDER_REVIEW,
                SchoolClaimRequest.STATUS_INFO_REQUESTED,
            }:
                return Response({"detail": "Only active claim requests can be reviewed."}, status=409)
            claim = self._set_status(
                claim,
                request,
                SchoolClaimRequest.STATUS_UNDER_REVIEW,
                request.data.get("note", ""),
            )
        try:
            send_claim_notification(
                claim,
                subject=f"Your claim for {claim.institution_name} is under review",
                notification_type="school_claim_under_review",
                heading="Institution claim under review",
                body=f"AdmissionTeam is reviewing your ownership documents for {claim.institution_name} and will update you on the decision.",
            )
        except EmailDeliveryError as exc:
            logger.warning("School claim under-review email failed: %s", exc)
        return Response(SchoolClaimSerializer(claim, context={"request": request}).data)

    @action(detail=True, methods=["post"], url_path="request-information")
    def request_information(self, request, pk=None):
        claim = self.get_object()
        note = str(request.data.get("note", "")).strip()
        if not note:
            return Response({"detail": "A request for additional information is required."}, status=400)
        with transaction.atomic():
            _get_institution(
                claim.institution_type,
                claim.college_id or claim.school_id,
                lock=True,
            )
            claim = SchoolClaimRequest.objects.select_for_update().get(pk=claim.pk)
            if claim.status not in {
                SchoolClaimRequest.STATUS_PENDING,
                SchoolClaimRequest.STATUS_UNDER_REVIEW,
                SchoolClaimRequest.STATUS_INFO_REQUESTED,
            }:
                return Response({"detail": "Only active claim requests can be updated."}, status=409)
            from_status = claim.status
            claim.status = SchoolClaimRequest.STATUS_INFO_REQUESTED
            claim.requested_information = note
            claim.applicant_message = note
            claim.reviewed_by = request.user
            claim.reviewed_at = timezone.now()
            claim.save(update_fields=[
                "status", "requested_information", "applicant_message",
                "reviewed_by", "reviewed_at", "updated_at",
            ])
            SchoolClaimAuditLog.objects.create(
                claim=claim,
                actor=request.user,
                action="INFO_REQUESTED",
                from_status=from_status,
                to_status=claim.status,
                note=note,
            )
        try:
            send_claim_notification(
                claim,
                subject=f"Additional information requested for {claim.institution_name}",
                notification_type="school_claim_info_requested",
                heading="Additional information requested",
                body=note,
                note=note,
            )
        except EmailDeliveryError as exc:
            logger.warning("School claim information-request email failed: %s", exc)
        return Response(SchoolClaimSerializer(claim, context={"request": request}).data)

    @action(detail=True, methods=["post"], url_path="verify-contact")
    def verify_contact(self, request, pk=None):
        claim = self.get_object()
        contact = str(request.data.get("contact", "")).strip().lower()
        note = str(request.data.get("note", "")).strip()
        if contact not in {"email", "mobile"}:
            return Response({"contact": "Choose email or mobile."}, status=400)
        if not note:
            return Response({"note": "Record how this contact was verified."}, status=400)
        if contact == "email" and not claim.applicant.is_email_verified:
            return Response({"detail": "The applicant's email must be verified through OTP first."}, status=409)

        with transaction.atomic():
            if contact == "email":
                claim.email_verified = True
            else:
                claim.mobile_verified = True
            claim.save(update_fields=["email_verified", "mobile_verified", "updated_at"])
            SchoolClaimVerification.objects.create(
                claim=claim,
                method=SchoolClaimVerification.METHOD_MANUAL,
                verified=True,
                reference=f"{contact}: {note}",
                verified_at=timezone.now(),
            )
            SchoolClaimAuditLog.objects.create(
                claim=claim,
                actor=request.user,
                action=f"{contact.upper()}_VERIFIED",
                note=note,
            )
        return Response(SchoolClaimSerializer(claim, context={"request": request}).data)

    @action(detail=True, methods=["post"], url_path="internal-note")
    def add_internal_note(self, request, pk=None):
        claim = self.get_object()
        note = str(request.data.get("note", "")).strip()
        if not note:
            return Response({"note": "Enter an internal note."}, status=400)
        claim.admin_notes = f"{claim.admin_notes}\n{note}".strip()
        claim.save(update_fields=["admin_notes", "updated_at"])
        SchoolClaimAuditLog.objects.create(
            claim=claim,
            actor=request.user,
            action="INTERNAL_NOTE",
            note=note,
        )
        return Response(SchoolClaimSerializer(claim, context={"request": request}).data)

    @action(detail=True, methods=["post"], url_path="additional-documents")
    def additional_documents(self, request, pk=None):
        claim = self.get_object()
        uploads = request.FILES.getlist("supporting_documents")
        if not uploads:
            return Response({"supporting_documents": "Upload at least one requested document."}, status=400)
        for uploaded in uploads:
            mime = getattr(uploaded, "content_type", "") or mimetypes.guess_type(uploaded.name)[0] or ""
            if uploaded.size > MAX_DOCUMENT_SIZE:
                return Response({"supporting_documents": "Each document must be 10 MB or smaller."}, status=400)
            if mime not in ALLOWED_DOCUMENT_TYPES or not _is_supported_document(uploaded, mime):
                return Response({"supporting_documents": "Only PDF, JPG, and PNG documents are accepted."}, status=400)
        with transaction.atomic():
            _get_institution(
                claim.institution_type,
                claim.college_id or claim.school_id,
                lock=True,
            )
            claim = SchoolClaimRequest.objects.select_for_update().get(pk=claim.pk)
            if claim.status != SchoolClaimRequest.STATUS_INFO_REQUESTED:
                return Response({"detail": "Additional documents can only be submitted when requested."}, status=409)
            for uploaded in uploads:
                mime = getattr(uploaded, "content_type", "") or mimetypes.guess_type(uploaded.name)[0] or ""
                SchoolClaimDocument.objects.create(
                    claim=claim,
                    document_type=SchoolClaimDocument.TYPE_SUPPORTING,
                    file=uploaded,
                    original_name=uploaded.name[:255],
                    mime_type=mime,
                )
            previous = claim.status
            claim.status = SchoolClaimRequest.STATUS_UNDER_REVIEW
            claim.save(update_fields=["status", "updated_at"])
            SchoolClaimAuditLog.objects.create(
                claim=claim,
                actor=request.user,
                action="ADDITIONAL_DOCUMENTS_SUBMITTED",
                from_status=previous,
                to_status=claim.status,
            )
        return Response(SchoolClaimSerializer(claim, context={"request": request}).data)

    @action(detail=True, methods=["post"])
    def approve(self, request, pk=None):
        claim = self.get_object()
        note = str(request.data.get("note", "")).strip()
        with transaction.atomic():
            institution = _get_institution(
                claim.institution_type,
                claim.college_id or claim.school_id,
                lock=True,
            )
            claim = SchoolClaimRequest.objects.select_for_update().get(pk=claim.pk)
            if claim.status not in {
                SchoolClaimRequest.STATUS_PENDING,
                SchoolClaimRequest.STATUS_UNDER_REVIEW,
                SchoolClaimRequest.STATUS_INFO_REQUESTED,
            }:
                return Response({"detail": "Only an active claim request can be approved."}, status=409)
            if SchoolClaimRequest.objects.filter(
                **_institution_query(claim.institution_type, institution),
                status__in=ACTIVE_CLAIM_STATUSES,
            ).exclude(pk=claim.pk).exists():
                return Response({"detail": "Another claim request is active for this institution."}, status=409)
            institution_filter = _institution_query(claim.institution_type, institution)
            existing_ownership = SchoolOwnership.objects.filter(
                **institution_filter,
                is_active=True,
            ).first()
            if existing_ownership and (
                existing_ownership.owner_id != claim.applicant_id
                or existing_ownership.claim_id != claim.pk
            ):
                return Response({"detail": "Another representative already owns this institution."}, status=409)
            from_status = claim.status
            ownership, _ = SchoolOwnership.objects.select_for_update().get_or_create(
                **institution_filter,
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
                ownership.suspended_by = None
                ownership.suspended_at = None
                ownership.suspension_reason = ""
                ownership.suspended_account_was_active = True
                ownership.reinstated_by = None
                ownership.reinstated_at = None
                ownership.save()

            profile, _ = SchoolAdminProfile.objects.get_or_create(
                user=claim.applicant,
                defaults={
                    "school": claim.school,
                    "college": claim.college,
                    "designation": claim.designation,
                },
            )
            profile.school = claim.school
            profile.college = claim.college
            profile.designation = claim.designation
            profile.save(update_fields=["school", "college", "designation"])

            claim.applicant.role = User.ROLE_SCHOOL_ADMIN
            claim.applicant.save(update_fields=["role"])

            claim.status = SchoolClaimRequest.STATUS_APPROVED
            claim.admin_notes = note or claim.admin_notes
            claim.reviewed_by = request.user
            claim.reviewed_at = timezone.now()
            claim.save(update_fields=["status", "admin_notes", "reviewed_by", "reviewed_at", "updated_at"])
            institution.verification_status = "VERIFIED"
            institution.save(update_fields=["verification_status"])
            SchoolClaimAuditLog.objects.create(
                claim=claim, actor=request.user, action="APPROVED",
                from_status=from_status, to_status=claim.status, note=note,
            )

        try:
            send_claim_notification(
                claim,
                subject=f"Your claim for {claim.institution_name} was approved",
                notification_type="school_claim_approved",
                heading="Institution claim approved",
                body=f"You now have School Admin access for {claim.institution_name}.",
                action_label="Open School Admin",
                action_path="/dashboard/school/",
                note=note or "",
            )
        except EmailDeliveryError as exc:
            logger.warning("School claim approval email failed: %s", exc)
        return Response(SchoolClaimSerializer(claim, context={"request": request}).data)

    @action(detail=True, methods=["post"])
    def reject(self, request, pk=None):
        claim = self.get_object()
        note = str(request.data.get("note", "")).strip()
        if not note:
            return Response({"note": "A reason is required to reject a school claim."}, status=400)
        with transaction.atomic():
            _get_institution(
                claim.institution_type,
                claim.college_id or claim.school_id,
                lock=True,
            )
            claim = SchoolClaimRequest.objects.select_for_update().get(pk=claim.pk)
            if claim.status not in {
                SchoolClaimRequest.STATUS_PENDING,
                SchoolClaimRequest.STATUS_UNDER_REVIEW,
                SchoolClaimRequest.STATUS_INFO_REQUESTED,
            }:
                return Response({"detail": "Only an active claim request can be rejected."}, status=409)
            claim = self._set_status(claim, request, SchoolClaimRequest.STATUS_REJECTED, note)
            claim.applicant_message = note
            claim.save(update_fields=["applicant_message", "updated_at"])
        try:
            send_claim_notification(
                claim,
                subject=f"Your claim for {claim.institution_name} was rejected",
                notification_type="school_claim_rejected",
                heading="School claim rejected",
                body=note or "The ownership claim was not approved after verification.",
                note=note,
            )
        except EmailDeliveryError as exc:
            logger.warning("School claim rejection email failed: %s", exc)
        return Response(SchoolClaimSerializer(claim, context={"request": request}).data)

    @action(detail=True, methods=["post"])
    def revoke(self, request, pk=None):
        claim = self.get_object()
        note = str(request.data.get("note", "")).strip()
        with transaction.atomic():
            institution = _get_institution(
                claim.institution_type,
                claim.college_id or claim.school_id,
                lock=True,
            )
            claim = SchoolClaimRequest.objects.select_for_update().get(pk=claim.pk)
            if claim.status != SchoolClaimRequest.STATUS_APPROVED:
                return Response({"detail": "Only an approved claim can be revoked."}, status=409)
            institution_filter = _institution_query(claim.institution_type, institution)
            ownership = SchoolOwnership.objects.select_for_update().filter(
                **institution_filter,
                is_active=True,
            ).first()
            if not ownership or ownership.owner_id != claim.applicant_id or ownership.claim_id != claim.pk:
                return Response({"detail": "This claim does not own the active school record."}, status=409)
            ownership.is_active = False
            ownership.revoked_at = timezone.now()
            ownership.revoked_by = request.user
            ownership.save(update_fields=["is_active", "revoked_at", "revoked_by"])
            if claim.applicant.role == User.ROLE_SCHOOL_ADMIN:
                claim.applicant.role = User.ROLE_PARENT
                update_fields = ["role", "updated_at"]
                if ownership.is_suspended and ownership.suspended_account_was_active:
                    claim.applicant.is_active = True
                    update_fields.append("is_active")
                claim.applicant.save(update_fields=update_fields)
            elif ownership.is_suspended and ownership.suspended_account_was_active:
                claim.applicant.is_active = True
                claim.applicant.save(update_fields=["is_active", "updated_at"])
            profile = SchoolAdminProfile.objects.filter(
                user=claim.applicant,
                school=claim.school,
                college=claim.college,
            ).first()
            if profile:
                profile.delete()
            institution.verification_status = "UNVERIFIED"
            institution.save(update_fields=["verification_status"])
            claim.status = SchoolClaimRequest.STATUS_REVOKED
            claim.applicant_message = note or "Ownership and School Admin access were revoked."
            claim.save(update_fields=["status", "applicant_message", "updated_at"])
            SchoolClaimAuditLog.objects.create(
                claim=claim, actor=request.user, action="OWNERSHIP_REVOKED",
                from_status=SchoolClaimRequest.STATUS_APPROVED, to_status=claim.status, note=note,
            )
        try:
            send_claim_notification(
                claim,
                subject=f"Ownership revoked for {claim.institution_name}",
                notification_type="school_ownership_revoked",
                heading="School ownership revoked",
                body=note or "Your School Admin access for this institution was revoked.",
                action_label="View account",
                note=note,
            )
        except EmailDeliveryError as exc:
            logger.warning("School ownership revocation email failed: %s", exc)
        return Response(SchoolClaimSerializer(claim, context={"request": request}).data)

    @action(detail=True, methods=["post"], url_path="suspend-ownership")
    def suspend_ownership(self, request, pk=None):
        reason = str(request.data.get("reason") or "").strip()
        if not reason or len(reason) > 1000:
            return Response(
                {"reason": "A suspension reason of 1 to 1000 characters is required."},
                status=400,
            )
        claim = self.get_object()
        ownership = SchoolOwnership.objects.filter(claim=claim, is_active=True).first()
        if ownership is None:
            return Response({"detail": "No active ownership is assigned to this claim."}, status=409)
        from .ownership import suspend_school_ownership

        try:
            suspend_school_ownership(
                ownership_id=ownership.pk,
                actor=request.user,
                reason=reason,
            )
        except DjangoValidationError as exc:
            detail = exc.message_dict if hasattr(exc, "message_dict") else exc.messages
            raise serializers.ValidationError(detail) from exc
        claim.refresh_from_db()
        return Response(SchoolClaimSerializer(claim, context={"request": request}).data)

    @action(detail=True, methods=["post"], url_path="reinstate-ownership")
    def reinstate_ownership(self, request, pk=None):
        note = str(request.data.get("note") or "").strip()
        if len(note) > 1000:
            return Response({"note": "The reactivation note cannot exceed 1000 characters."}, status=400)
        claim = self.get_object()
        ownership = SchoolOwnership.objects.filter(claim=claim, is_active=True).first()
        if ownership is None:
            return Response({"detail": "No active ownership is assigned to this claim."}, status=409)
        from .ownership import reinstate_school_ownership

        try:
            reinstate_school_ownership(
                ownership_id=ownership.pk,
                actor=request.user,
                note=note,
            )
        except DjangoValidationError as exc:
            detail = exc.message_dict if hasattr(exc, "message_dict") else exc.messages
            raise serializers.ValidationError(detail) from exc
        claim.refresh_from_db()
        return Response(SchoolClaimSerializer(claim, context={"request": request}).data)


class ClaimDocumentDownloadView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, document_id):
        document = get_object_or_404(SchoolClaimDocument.objects.select_related("claim", "claim__applicant"), pk=document_id)
        if not can_review_claims(request.user):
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
