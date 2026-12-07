from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):

    dependencies = [
        ("subscriptions", "0003_schoolsubscription_ck_subscription_one_institution_and_more"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.AddField(
            model_name="subscriptionpayment",
            name="refund_reference",
            field=models.CharField(blank=True, max_length=100),
        ),
        migrations.AddField(
            model_name="subscriptionpayment",
            name="refund_notes",
            field=models.TextField(blank=True),
        ),
        migrations.AddField(
            model_name="subscriptionpayment",
            name="refunded_at",
            field=models.DateTimeField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name="subscriptionpayment",
            name="refunded_by",
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name="recorded_subscription_refunds",
                to=settings.AUTH_USER_MODEL,
            ),
        ),
        migrations.AddField(
            model_name="subscriptionpayment",
            name="receipt_number",
            field=models.CharField(blank=True, max_length=80),
        ),
        migrations.AddField(
            model_name="subscriptionpayment",
            name="receipt_notes",
            field=models.TextField(blank=True),
        ),
        migrations.AddField(
            model_name="subscriptionpayment",
            name="receipt_issued_at",
            field=models.DateTimeField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name="subscriptionpayment",
            name="receipt_issued_by",
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name="issued_subscription_receipts",
                to=settings.AUTH_USER_MODEL,
            ),
        ),
    ]
