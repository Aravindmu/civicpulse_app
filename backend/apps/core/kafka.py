import json
import logging
import threading
import uuid
from datetime import datetime, timezone

from django.conf import settings
from django.db import IntegrityError, transaction
from kafka import KafkaProducer

from .logging import request_id_var
from .metrics import KAFKA_EVENTS_CONSUMED_TOTAL, KAFKA_EVENTS_PUBLISHED_TOTAL
from .mongo import archive_kafka_event, log_dead_letter_event

logger = logging.getLogger(__name__)

TOPICS = (
    "citizen.registered",
    "municipal.staff.registration_submitted",
    "complaint.created",
    "complaint.assigned",
    "complaint.updated",
    "snap.submitted",
    "snap.verified",
    "reward.earned",
    "scratchcard.generated",
    "reward.redeemed",
    "notification.created",
)

_producer_lock = threading.Lock()
_producer: KafkaProducer | None = None


def get_kafka_producer() -> KafkaProducer | None:
    global _producer
    if not getattr(settings, "KAFKA_ENABLED", True):
        return None
    if _producer is not None:
        return _producer
    with _producer_lock:
        if _producer is None:
            _producer = KafkaProducer(
                bootstrap_servers=settings.KAFKA_BOOTSTRAP_SERVERS.split(","),
                value_serializer=lambda v: json.dumps(v, default=str).encode("utf-8"),
                key_serializer=lambda k: k.encode("utf-8") if k else None,
                retries=3,
                acks="all",
                api_version=(2, 6, 0),
                request_timeout_ms=10000,
                max_block_ms=10000,
            )
    return _producer


def build_event(event_type: str, payload: dict, event_id: str | None = None) -> dict:
    return {
        "event_id": event_id or str(uuid.uuid4()),
        "event_type": event_type,
        "occurred_at": datetime.now(timezone.utc).isoformat(),
        "correlation_id": request_id_var.get(),
        "payload": payload,
    }


def validate_event(event: dict) -> bool:
    required = ("event_id", "event_type", "occurred_at", "payload")
    return isinstance(event, dict) and all(k in event for k in required) and isinstance(event["payload"], dict)


def publish_event(topic: str, payload: dict, key: str | None = None, event_id: str | None = None) -> str:
    """Publish a validated event to Kafka with MongoDB event archive & DLQ fallback."""
    if topic not in TOPICS:
        raise ValueError(f"Unsupported Kafka topic: {topic}")

    event = build_event(topic, payload, event_id=event_id)
    archive_kafka_event(event["event_id"], topic, event)

    if not getattr(settings, "KAFKA_ENABLED", True):
        KAFKA_EVENTS_PUBLISHED_TOTAL.labels(topic=topic, status="disabled").inc()
        return event["event_id"]

    try:
        producer = get_kafka_producer()
        if producer is None:
            return event["event_id"]
        future = producer.send(topic, key=key, value=event)

        def _on_success(_meta):
            KAFKA_EVENTS_PUBLISHED_TOTAL.labels(topic=topic, status="success").inc()

        def _on_error(exc):
            KAFKA_EVENTS_PUBLISHED_TOTAL.labels(topic=topic, status="failed").inc()
            logger.warning(
                "Kafka async publish failed; recorded to dead-letter log",
                extra={"extra_data": {"topic": topic, "event_id": event["event_id"], "error": str(exc)}},
            )
            log_dead_letter_event(topic, event, str(exc))

        future.add_callback(_on_success)
        future.add_errback(_on_error)
    except Exception as exc:
        KAFKA_EVENTS_PUBLISHED_TOTAL.labels(topic=topic, status="failed").inc()
        logger.warning(
            "Kafka publish failed; recorded to dead-letter log",
            extra={"extra_data": {"topic": topic, "event_id": event["event_id"], "error": str(exc)}},
        )
        log_dead_letter_event(topic, event, str(exc))
    return event["event_id"]


def consume_event_idempotently(topic: str, event: dict, handler) -> bool:
    """Process a Kafka event at most once per event_id using MySQL ProcessedEvent."""
    from .models import ProcessedEvent

    if not validate_event(event):
        KAFKA_EVENTS_CONSUMED_TOTAL.labels(topic=topic, status="invalid").inc()
        log_dead_letter_event(topic, event if isinstance(event, dict) else {"raw": str(event)}, "Invalid event schema")
        return False

    event_id = event["event_id"]
    try:
        with transaction.atomic():
            ProcessedEvent.objects.create(event_id=event_id, topic=topic)
            handler(event)
        KAFKA_EVENTS_CONSUMED_TOTAL.labels(topic=topic, status="processed").inc()
        return True
    except IntegrityError:
        KAFKA_EVENTS_CONSUMED_TOTAL.labels(topic=topic, status="duplicate").inc()
        return False
    except Exception as exc:
        KAFKA_EVENTS_CONSUMED_TOTAL.labels(topic=topic, status="failed").inc()
        log_dead_letter_event(topic, event, str(exc))
        raise
