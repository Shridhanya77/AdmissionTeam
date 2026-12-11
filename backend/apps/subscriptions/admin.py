from django.contrib import admin
from django.contrib import messages
from unfold.admin import ModelAdmin

from .models import SchoolSubscription, SubscriptionPayment, SubscriptionPlan
from .payments import PaymentRecordError, record_full_refund, record_payment_receipt


@admin.register(SubscriptionPlan)
class SubscriptionPlanAdmin(ModelAdmin):
    list_display = ("name", "price", "currency", "duration_days", "lead_access", "enquiry_access", "featured_placement", "promoted_placement", "lead_quota", "status", "sort_order")
    list_filter = ("status", "lead_access", "enquiry_access", "featured_placement", "promoted_placement")
    search_fields = ("name", "description")
    ordering = ("sort_order", "price")


@admin.register(SchoolSubscription)
class SchoolSubscriptionAdmin(ModelAdmin):
    list_display = ("institution_name", "plan", "status", "starts_at", "expires_at")
    list_filter = ("status", "plan")
    search_fields = (
        "school__school_name",
        "school__school_code",
        "college__college_name",
        "college__college_code",
        "plan__name",
    )
    autocomplete_fields = ("school", "college", "plan")
    readonly_fields = ("subscription_id", "created_at", "updated_at")

    @admin.display(description="Institution")
    def institution_name(self, obj):
        return obj.school or obj.college


@admin.action(description="Record full refund for selected payments")
def record_selected_refunds(modeladmin, request, queryset):
    completed = 0
    for payment in queryset:
        try:
            record_full_refund(
                payment,
                reference=payment.refund_reference,
                notes=payment.refund_notes,
                recorded_by=request.user,
            )
        except PaymentRecordError as error:
            messages.error(request, f"{payment.provider_order_id}: {error}")
        else:
            completed += 1
    if completed:
        messages.success(request, f"Recorded {completed} full refund(s).")


@admin.action(description="Issue receipt for selected paid payments")
def issue_selected_receipts(modeladmin, request, queryset):
    completed = 0
    for payment in queryset:
        try:
            record_payment_receipt(
                payment,
                receipt_number=payment.receipt_number,
                notes=payment.receipt_notes,
                issued_by=request.user,
            )
        except PaymentRecordError as error:
            messages.error(request, f"{payment.provider_order_id}: {error}")
        else:
            completed += 1
    if completed:
        messages.success(request, f"Issued {completed} receipt(s).")


@admin.register(SubscriptionPayment)
class SubscriptionPaymentAdmin(ModelAdmin):
    list_display = (
        "provider_order_id",
        "institution_name",
        "plan",
        "amount",
        "status",
        "receipt_number",
        "refunded_at",
        "created_at",
    )
    list_filter = ("status", "provider")
    search_fields = (
        "provider_order_id",
        "provider_payment_id",
        "school__school_name",
        "college__college_name",
        "receipt_number",
        "refund_reference",
    )
    autocomplete_fields = ("school", "college", "plan", "subscription")
    readonly_fields = (
        "payment_id",
        "school",
        "college",
        "plan",
        "subscription",
        "amount",
        "currency",
        "status",
        "provider",
        "provider_order_id",
        "provider_payment_id",
        "created_at",
        "verified_at",
        "refunded_at",
        "refunded_by",
        "receipt_issued_at",
        "receipt_issued_by",
    )
    actions = (record_selected_refunds, issue_selected_receipts)

    @admin.display(description="Institution")
    def institution_name(self, obj):
        return obj.school or obj.college

    def get_readonly_fields(self, request, obj=None):
        fields = list(super().get_readonly_fields(request, obj))
        if obj and obj.status == SubscriptionPayment.STATUS_REFUNDED:
            fields.extend(("refund_reference", "refund_notes"))
        if obj and obj.receipt_issued_at:
            fields.extend(("receipt_number", "receipt_notes"))
        return fields
