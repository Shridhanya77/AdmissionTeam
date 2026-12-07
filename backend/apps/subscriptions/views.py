import uuid

from django.core.exceptions import ObjectDoesNotExist
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_exempt
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.colleges.models import College
from apps.users.models import User
from apps.users.permissions import IsStaffAdmin

from .access import subscription_summary
from .models import SubscriptionPayment, SubscriptionPlan
from .payments import (
    PaymentRecordError,
    PaymentNotConfigured,
    PaymentVerificationFailed,
    activate_from_provider_payment,
    create_razorpay_order,
    provider_event_payment_id,
    record_full_refund,
    record_payment_receipt,
    signature_is_valid,
    webhook_is_valid,
)


def _institution_for(user):
    if getattr(user, "role", None) != User.ROLE_SCHOOL_ADMIN:
        return None
    try:
        profile = user.school_admin_profile
    except ObjectDoesNotExist:
        return None
    return profile.school or profile.college


def _institution_filter(institution):
    return {"college": institution} if isinstance(institution, College) else {"school": institution}


def _plan_row(plan):
    return {
        "plan_id": str(plan.plan_id),
        "name": plan.name,
        "description": plan.description,
        "price": str(plan.price),
        "currency": plan.currency,
        "duration_days": plan.duration_days,
        "lead_access": plan.lead_access,
        "lead_quota": plan.lead_quota,
    }


def _payment_row(payment):
    return {
        "payment_id": str(payment.payment_id),
        "plan_name": payment.plan.name,
        "amount": str(payment.amount),
        "currency": payment.currency,
        "status": payment.status,
        "created_at": payment.created_at,
        "verified_at": payment.verified_at,
        "receipt_number": payment.receipt_number,
        "receipt_issued_at": payment.receipt_issued_at,
        "refund_reference": payment.refund_reference,
        "refunded_at": payment.refunded_at,
    }


class PlanListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        if _institution_for(request.user) is None:
            return Response({"detail": "Subscription plans are for institution administrators."}, status=403)
        plans = SubscriptionPlan.objects.filter(status=True)
        return Response([_plan_row(plan) for plan in plans])


class MySubscriptionView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        institution = _institution_for(request.user)
        if institution is None:
            return Response({"detail": "Subscriptions are for institution administrators."}, status=403)
        payments = SubscriptionPayment.objects.filter(
            **_institution_filter(institution)
        ).select_related("plan")[:20]
        return Response({
            "subscription": subscription_summary(institution),
            "institution_type": "college" if isinstance(institution, College) else "school",
            "institution_name": (
                institution.college_name
                if isinstance(institution, College)
                else institution.school_name
            ),
            "payments": [_payment_row(payment) for payment in payments],
        })


class CreateOrderView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        institution = _institution_for(request.user)
        if institution is None:
            return Response({"detail": "Only an institution administrator can purchase a plan."}, status=403)
        plan = SubscriptionPlan.objects.filter(plan_id=request.data.get("plan_id"), status=True).first()
        if plan is None:
            return Response({"detail": "Choose an available plan."}, status=400)
        payment = SubscriptionPayment.objects.create(
            **_institution_filter(institution),
            plan=plan,
            amount=plan.price,
            currency=plan.currency,
            provider_order_id=f"local-{uuid.uuid4()}",
        )
        try:
            key_id, amount_paise = create_razorpay_order(payment)
        except PaymentNotConfigured:
            return Response({"detail": "Online payment is not configured yet."}, status=503)
        except Exception:
            return Response({"detail": "The payment provider did not create an order."}, status=502)
        return Response({
            "payment_id": str(payment.payment_id),
            "key_id": key_id,
            "provider_order_id": payment.provider_order_id,
            "amount_paise": amount_paise,
            "currency": payment.currency,
            "plan": _plan_row(plan),
        })


class VerifyPaymentView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        institution = _institution_for(request.user)
        if institution is None:
            return Response({"detail": "Only an institution administrator can confirm a payment."}, status=403)
        order_id = request.data.get("razorpay_order_id") or ""
        provider_payment_id = request.data.get("razorpay_payment_id") or ""
        signature = request.data.get("razorpay_signature") or ""
        payment = SubscriptionPayment.objects.select_related("plan", "school", "college").filter(
            provider_order_id=order_id,
            **_institution_filter(institution),
        ).first()
        if payment is None:
            return Response({"detail": "That payment order was not found for this institution."}, status=404)
        try:
            valid = signature_is_valid(order_id, provider_payment_id, signature)
        except PaymentNotConfigured:
            return Response({"detail": "Online payment is not configured yet."}, status=503)
        if not valid or not provider_payment_id:
            payment.status = SubscriptionPayment.STATUS_FAILED
            payment.save(update_fields=["status"])
            return Response({"detail": "The payment could not be verified."}, status=400)
        try:
            subscription = activate_from_provider_payment(payment, provider_payment_id)
        except PaymentVerificationFailed as error:
            return Response({"detail": str(error)}, status=400)
        return Response({
            "subscription": subscription_summary(institution),
            "subscription_id": str(subscription.subscription_id),
        })


class RecordRefundView(APIView):
    permission_classes = [IsStaffAdmin]

    def post(self, request, payment_id):
        payment = SubscriptionPayment.objects.filter(payment_id=payment_id).first()
        if payment is None:
            return Response({"detail": "Payment record not found."}, status=404)
        try:
            payment = record_full_refund(
                payment,
                reference=request.data.get("reference", ""),
                notes=request.data.get("notes", ""),
                recorded_by=request.user,
            )
        except PaymentRecordError as error:
            return Response({"detail": str(error)}, status=400)
        return Response(_payment_row(payment))


class RecordReceiptView(APIView):
    permission_classes = [IsStaffAdmin]

    def post(self, request, payment_id):
        payment = SubscriptionPayment.objects.filter(payment_id=payment_id).first()
        if payment is None:
            return Response({"detail": "Payment record not found."}, status=404)
        try:
            payment = record_payment_receipt(
                payment,
                receipt_number=request.data.get("receipt_number", ""),
                notes=request.data.get("notes", ""),
                issued_by=request.user,
            )
        except PaymentRecordError as error:
            return Response({"detail": str(error)}, status=400)
        return Response(_payment_row(payment))


@method_decorator(csrf_exempt, name="dispatch")
class RazorpayWebhookView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]

    def post(self, request):
        body = request.body
        if not webhook_is_valid(body, request.headers.get("X-Razorpay-Signature", "")):
            return Response({"detail": "Invalid webhook signature."}, status=400)
        order_id, provider_payment_id = provider_event_payment_id(body)
        if not order_id or not provider_payment_id:
            return Response({"received": True})
        payment = SubscriptionPayment.objects.select_related("plan", "school", "college").filter(
            provider_order_id=order_id
        ).first()
        if payment is None:
            return Response({"received": True})
        try:
            activate_from_provider_payment(payment, provider_payment_id)
        except PaymentVerificationFailed:
            return Response({"received": True})
        return Response({"received": True})
