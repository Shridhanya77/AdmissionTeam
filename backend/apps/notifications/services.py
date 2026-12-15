import logging

from django.conf import settings
from django.db.models import Q
from django.template.loader import render_to_string
from django.urls import reverse
from kombu.exceptions import OperationalError
from redis.exceptions import RedisError

from .email_provider import DjangoSmtpEmailProvider, EmailDeliveryError, get_email_provider
from .models import AdminPanelNotification, EmailDelivery

logger = logging.getLogger(__name__)


def _create_admin_panel_notifications(
    *,
    title,
    body,
    url,
    school_id=None,
    college_id=None,
    school_url="",
    college_url="",
    include_institution_admins=True,
):
    from apps.users.models import User

    platform_admins = User.objects.filter(is_active=True).filter(
        Q(is_superuser=True)
        | Q(role__in=(User.ROLE_STAFF_ADMIN, User.ROLE_SUPER_ADMIN))
    )
    recipients = {user.pk: user for user in platform_admins}
    if include_institution_admins and school_id is not None:
        school_admins = User.objects.filter(
            is_active=True,
            role=User.ROLE_SCHOOL_ADMIN,
            school_admin_profile__school_id=school_id,
        )
        recipients.update({user.pk: user for user in school_admins})
    if include_institution_admins and college_id is not None:
        college_admins = User.objects.filter(
            is_active=True,
            role=User.ROLE_SCHOOL_ADMIN,
            school_admin_profile__college_id=college_id,
        )
        recipients.update({user.pk: user for user in college_admins})

    notices = []
    for user in recipients.values():
        is_platform_admin = user.is_superuser or user.role in {
            User.ROLE_STAFF_ADMIN,
            User.ROLE_SUPER_ADMIN,
        }
        notices.append(
            AdminPanelNotification(
                recipient=user,
                school_id=(
                    school_id
                    if user.role == User.ROLE_SCHOOL_ADMIN and not is_platform_admin
                    else None
                ),
                college_id=(
                    college_id
                    if user.role == User.ROLE_SCHOOL_ADMIN and not is_platform_admin
                    else None
                ),
                title=title,
                body=body,
                url=(
                    url
                    if is_platform_admin
                    else college_url if college_id is not None else school_url
                ),
            )
        )
    return AdminPanelNotification.objects.bulk_create(notices)


def notify_admin_panel_of_enquiry(enquiry):
    from apps.subscriptions.access import institution_has_enquiry_access
    institution = enquiry.school if enquiry.school_id else enquiry.college
    enquiry_access = institution_has_enquiry_access(institution)
    detail_url = reverse(
        "admin:admissions_admissionenquiry_change",
        args=[enquiry.pk],
    )
    institution_name = (
        enquiry.school.school_name
        if enquiry.school_id
        else enquiry.college.college_name
    )
    return _create_admin_panel_notifications(
        school_id=enquiry.school_id,
        college_id=enquiry.college_id,
        title="New admission enquiry",
        body=f"{institution_name} received enquiry {enquiry.enquiry_code}.",
        url=detail_url,
        school_url=detail_url,
        college_url=detail_url,
        include_institution_admins=enquiry_access,
    )


def notify_admin_panel_of_counselling_request(counselling_request):
    school = counselling_request.preferred_school
    school_name = school.school_name if school else ""
    body = "A new counselling request was submitted."
    if school_name:
        body = f"A new counselling request was submitted for {school_name}."

    return _create_admin_panel_notifications(
        school_id=counselling_request.preferred_school_id,
        title="New counselling request",
        body=f"{body} Reference: {counselling_request.reference}.",
        url=reverse(
            "admin:admissions_counsellingrequest_change",
            args=[counselling_request.pk],
        ),
    )


def _render_and_send(
    delivery,
    *,
    heading,
    body,
    action_label="",
    action_url="",
    unsubscribe_url="",
    template_key="",
    template_context=None,
):
    context = {
        "heading": heading,
        "body": body,
        "action_label": action_label,
        "action_url": action_url,
        "unsubscribe_url": unsubscribe_url,
        "logo_url": (
            f"{getattr(settings, 'PUBLIC_FRONTEND_URL', settings.FRONTEND_URL)}"
            "/branding/admissionteam-logo.png"
        ),
        "frontend_url": settings.FRONTEND_URL,
    }
    try:
        rendered = None
        if template_key:
            from apps.cms.emailing import render_email
            from apps.cms.models import EmailTemplate

            template = EmailTemplate.objects.filter(
                key=template_key,
                enabled=True,
            ).first()
            if template:
                rendered = render_email(
                    template,
                    {
                        "site_name": getattr(settings, "FRONTEND_NAME", "AdmissionTeam"),
                        "site_url": settings.FRONTEND_URL,
                        **(template_context or {}),
                    },
                )
                delivery.subject = rendered["subject"][:300]
                delivery.save(update_fields=["subject", "updated_at"])
        provider = get_email_provider()
        email_kwargs = {
            "recipient": delivery.recipient,
            "subject": delivery.subject,
            "text": (
                rendered["text"]
                if rendered
                else render_to_string("emails/notification.txt", context)
            ),
            "html": (
                rendered["html"]
                if rendered
                else render_to_string("emails/notification.html", context)
            ),
            "idempotency_key": str(delivery.delivery_id),
        }
        if isinstance(provider, DjangoSmtpEmailProvider) and rendered:
            email_kwargs.update(
                sender_email=rendered["sender_email"],
                sender_name=rendered["sender_name"],
                reply_to=rendered["reply_to"],
            )
        message_id = provider.send(**email_kwargs)
    except EmailDeliveryError as exc:
        delivery.status = EmailDelivery.Status.FAILED
        delivery.error_code = exc.error_code
        delivery.save(update_fields=["status", "error_code", "updated_at"])
        exc.delivery_id = delivery.delivery_id
        logger.warning(
            "Transactional email delivery failed",
            extra={"delivery_id": str(delivery.delivery_id), "error_code": exc.error_code},
        )
        raise

    delivery.status = EmailDelivery.Status.ACCEPTED
    delivery.provider_message_id = message_id
    delivery.error_code = ""
    delivery.save(update_fields=["status", "provider_message_id", "error_code", "updated_at"])
    return delivery


def send_email_now(
    *,
    recipient,
    subject,
    notification_type,
    heading,
    body,
    action_label="",
    action_url="",
    unsubscribe_url="",
    template_key="",
    template_context=None,
):
    delivery = EmailDelivery.objects.create(
        recipient=recipient,
        subject=subject,
        notification_type=notification_type,
    )
    return _render_and_send(
        delivery,
        heading=heading,
        body=body,
        action_label=action_label,
        action_url=action_url,
        unsubscribe_url=unsubscribe_url,
        template_key=template_key,
        template_context=template_context,
    )


def queue_email(
    *,
    recipient,
    subject,
    notification_type,
    heading,
    body,
    action_label="",
    action_url="",
    unsubscribe_url="",
    template_key="",
    template_context=None,
):
    delivery = EmailDelivery.objects.create(
        recipient=recipient,
        subject=subject,
        notification_type=notification_type,
    )
    from .tasks import deliver_email

    if settings.REDIS_IS_AVAILABLE:
        try:
            deliver_email.delay(
                str(delivery.delivery_id),
                heading,
                body,
                action_label,
                action_url,
                unsubscribe_url,
                template_key,
                template_context or {},
            )
        except (OperationalError, RedisError) as exc:
            delivery.status = EmailDelivery.Status.FAILED
            delivery.error_code = "queue_unavailable"
            delivery.save(update_fields=["status", "error_code", "updated_at"])
            logger.error(
                "Could not queue transactional email",
                extra={"delivery_id": str(delivery.delivery_id)},
                exc_info=exc,
            )
    else:
        try:
            _render_and_send(
                delivery,
                heading=heading,
                body=body,
                action_label=action_label,
                action_url=action_url,
                unsubscribe_url=unsubscribe_url,
                template_key=template_key,
                template_context=template_context,
            )
        except EmailDeliveryError as exc:
            logger.info(
                "Non-critical notification was not delivered",
                extra={
                    "delivery_id": str(delivery.delivery_id),
                    "error_code": exc.error_code,
                },
            )
    return delivery


def _template_values(key, **values):
    from apps.cms.models import EmailTemplate
    template = EmailTemplate.objects.filter(key=key, enabled=True).first()
    if template is None:
        return None
    context = dict(values)
    context.setdefault("site_name", getattr(settings, "FRONTEND_NAME", "AdmissionTeam"))
    context.setdefault("site_url", settings.FRONTEND_URL)
    subject = template.subject.format_map(_SafeFormat(context))
    content = (template.text_body or template.content).format_map(_SafeFormat(context))
    return subject, content


class _SafeFormat(dict):
    def __missing__(self, key):
        return "{" + key + "}"


def send_password_reset_notification(recipient):
    templated = _template_values(
        "password_reset",
        reset_url=f"{settings.FRONTEND_URL}/reset-password/",
    )
    if templated:
        subject, body = templated
    else:
        subject = "Password reset requested for AdmissionTeam"
        body = "A password reset was requested for your AdmissionTeam account. If this was not you, secure your account and contact support."
    return queue_email(
        recipient=recipient,
        subject=subject,
        notification_type="password_reset_notification",
        heading="Password reset requested",
        body=body,
        action_label="Visit AdmissionTeam",
        action_url=settings.FRONTEND_URL,
        template_key="password_reset",
        template_context={
            "reset_url": f"{settings.FRONTEND_URL}/reset-password/",
            "site_name": getattr(settings, "FRONTEND_NAME", "AdmissionTeam"),
            "site_url": settings.FRONTEND_URL,
            "support_email": getattr(settings, "DEFAULT_FROM_EMAIL", ""),
        },
    )


def send_admission_enquiry_confirmation(recipient, school_name, enquiry_code):
    templated = _template_values(
        "admission_enquiry_confirmation",
        institution_name=school_name,
        enquiry_code=enquiry_code,
    )
    if templated:
        subject, body = templated
    else:
        subject = f"Your admission enquiry for {school_name}"
        body = f"Your enquiry for {school_name} has been received. Reference: {enquiry_code}."
    return queue_email(
        recipient=recipient,
        subject=subject,
        notification_type="admission_enquiry_confirmation",
        heading="Your enquiry has been received",
        body=body,
        action_label="Explore AdmissionTeam",
        action_url=settings.FRONTEND_URL,
        template_key="admission_enquiry_confirmation",
        template_context={
            "user_name": "",
            "institution_name": school_name,
            "enquiry_code": enquiry_code,
            "site_name": getattr(settings, "FRONTEND_NAME", "AdmissionTeam"),
            "site_url": settings.FRONTEND_URL,
        },
    )


def send_school_enquiry_notification(recipient, school_name, enquiry_code):
    templated = _template_values(
        "school_admission_enquiry",
        institution_name=school_name,
        enquiry_code=enquiry_code,
    )
    if templated:
        subject, body = templated
    else:
        subject = f"New admission enquiry for {school_name}"
        body = f"A family has submitted an admission enquiry for {school_name}. Reference: {enquiry_code}."
    return queue_email(
        recipient=recipient,
        subject=subject,
        notification_type="school_admission_enquiry",
        heading="A new admission enquiry was received",
        body=body,
        action_label="Open dashboard",
        action_url=f"{settings.FRONTEND_URL}/dashboard/school/",
        template_key="school_admission_enquiry",
        template_context={
            "institution_name": school_name,
            "enquiry_code": enquiry_code,
            "site_name": getattr(settings, "FRONTEND_NAME", "AdmissionTeam"),
            "site_url": settings.FRONTEND_URL,
        },
    )


def send_platform_enquiry_notification(recipient, school_name, enquiry_code):
    templated = _template_values(
        "platform_admission_enquiry",
        institution_name=school_name,
        enquiry_code=enquiry_code,
    )
    if templated:
        subject, body = templated
    else:
        subject = f"New admission enquiry requires review: {school_name}"
        body = f"A family has submitted an enquiry for {school_name}. Reference: {enquiry_code}. Review the lead and coordinate follow-up."
    return queue_email(
        recipient=recipient,
        subject=subject,
        notification_type="platform_admission_enquiry",
        heading="A new admission enquiry was received",
        body=body,
        action_label="Review enquiries",
        action_url=f"{settings.FRONTEND_URL}/dashboard/staff-admin/",
        template_key="platform_admission_enquiry",
        template_context={
            "institution_name": school_name,
            "enquiry_code": enquiry_code,
            "site_name": getattr(settings, "FRONTEND_NAME", "AdmissionTeam"),
            "site_url": settings.FRONTEND_URL,
        },
    )


def send_school_admin_notification(recipient, subject, body):
    return queue_email(
        recipient=recipient,
        subject=subject,
        notification_type="school_admin_notification",
        heading="School account notification",
        body=body,
        action_label="Open your school account",
        action_url=f"{settings.FRONTEND_URL}/dashboard/school/",
    )


def send_school_staff_notification(recipient, subject, body):
    return queue_email(
        recipient=recipient,
        subject=subject,
        notification_type="school_staff_notification",
        heading="School staff account notification",
        body=body,
        action_label="Visit AdmissionTeam",
        action_url=settings.FRONTEND_URL,
    )


def send_parent_account_notification(recipient, subject, body):
    return queue_email(
        recipient=recipient,
        subject=subject,
        notification_type="parent_account_notification",
        heading="Parent account notification",
        body=body,
        action_label="Open your account",
        action_url=f"{settings.FRONTEND_URL}/dashboard/parent/",
    )
