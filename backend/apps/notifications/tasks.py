import logging
import time

from asgiref.sync import async_to_sync
from celery import shared_task
from channels.layers import get_channel_layer
from django.conf import settings
from django.core.mail import send_mail
from django.db import IntegrityError

from apps.accounts.models import User
from apps.core.kafka import publish_event
from apps.core.metrics import CELERY_TASK_DURATION_SECONDS, CELERY_TASK_FAILURES_TOTAL

from .models import Notification


def create_and_push_notification(
    recipient_id: int,
    category: str,
    title: str,
    message: str,
    payload: dict | None = None,
    idempotency_key: str | None = None,
    send_email: bool = False,
) -> Notification | None:
    try:
        notif = Notification.objects.create(
            recipient_id=recipient_id,
            category=category,
            title=title[:160],
            message=message,
            payload=payload or {},
            idempotency_key=idempotency_key,
        )
    except IntegrityError:
        return None

    ws_payload = {
        "type": "notification",
        "id": notif.id,
        "category": notif.category,
        "title": notif.title,
        "message": notif.message,
        "payload": notif.payload,
        "is_read": notif.is_read,
        "created_at": notif.created_at.isoformat(),
    }

    try:
        channel_layer = get_channel_layer()
        if channel_layer is not None:
            async_to_sync(channel_layer.group_send)(
                f"user_{recipient_id}",
                {"type": "notification_message", "data": ws_payload},
            )
    except Exception as exc:
        logging.getLogger(__name__).debug("WebSocket channel send skipped: %s", exc)

    if send_email:
        recipient = User.objects.filter(pk=recipient_id).only("email").first()
        if recipient and recipient.email:
            send_mail(
                subject=title,
                message=message,
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=[recipient.email],
                fail_silently=True,
            )

    publish_event(
        "notification.created",
        {
            "notification_id": notif.id,
            "recipient_id": recipient_id,
            "category": category,
            "title": title,
        },
        key=str(recipient_id),
    )
    return notif


@shared_task(bind=True, max_retries=3, default_retry_delay=10)
def dispatch_notification_task(
    self,
    recipient_id: int,
    category: str,
    title: str,
    message: str,
    payload: dict | None = None,
    idempotency_key: str | None = None,
    send_email: bool = False,
):
    start = time.monotonic()
    try:
        create_and_push_notification(
            recipient_id=recipient_id,
            category=category,
            title=title,
            message=message,
            payload=payload,
            idempotency_key=idempotency_key,
            send_email=send_email,
        )
    except Exception as exc:
        CELERY_TASK_FAILURES_TOTAL.labels(task_name="dispatch_notification_task").inc()
        raise self.retry(exc=exc) from exc
    finally:
        CELERY_TASK_DURATION_SECONDS.labels(task_name="dispatch_notification_task").observe(time.monotonic() - start)


@shared_task(bind=True, max_retries=2, default_retry_delay=15)
def broadcast_announcement_task(self, title: str, message: str, ward_id: int | None = None, announcement_ref: str = ""):
    start = time.monotonic()
    try:
        qs = User.objects.filter(user_category=User.CATEGORY_CITIZEN, is_suspended=False)
        if ward_id:
            qs = qs.filter(ward_id=ward_id)
        for uid in qs.values_list("id", flat=True):
            key = f"announce:{announcement_ref}:{uid}" if announcement_ref else None
            create_and_push_notification(
                recipient_id=uid,
                category=Notification.CAT_ANNOUNCEMENT,
                title=title,
                message=message,
                payload={"ward_id": ward_id},
                idempotency_key=key,
            )
    except Exception as exc:
        CELERY_TASK_FAILURES_TOTAL.labels(task_name="broadcast_announcement_task").inc()
        raise self.retry(exc=exc) from exc
    finally:
        CELERY_TASK_DURATION_SECONDS.labels(task_name="broadcast_announcement_task").observe(time.monotonic() - start)
