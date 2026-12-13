import json
import logging
import signal
import sys

from django.conf import settings
from django.core.management.base import BaseCommand
from kafka import KafkaConsumer
from kafka.errors import CommitFailedError, KafkaError

from apps.core.kafka import TOPICS, consume_event_idempotently
from apps.core.logging import entry_point_var
from apps.notifications.event_handlers import handle_domain_event

logger = logging.getLogger(__name__)


class Command(BaseCommand):
    help = "Run the idempotent Kafka consumer for municipal domain events."

    def handle(self, *args, **options):
        entry_point_var.set("kafka_consumer")
        consume_topics = [
            topic for topic in TOPICS if topic not in {"notification.created", "municipal.staff.registration_submitted"}
        ]
        consumer = KafkaConsumer(
            *consume_topics,
            bootstrap_servers=settings.KAFKA_BOOTSTRAP_SERVERS.split(","),
            group_id="municipal-notification-consumers",
            auto_offset_reset="earliest",
            enable_auto_commit=False,
            api_version=(2, 6, 0),
            api_version_auto_timeout_ms=10000,
            request_timeout_ms=40000,
            session_timeout_ms=30000,
            max_poll_interval_ms=300000,
            max_poll_records=20,
            value_deserializer=lambda m: json.loads(m.decode("utf-8")),
        )

        running = True

        def _stop(signum, frame):
            nonlocal running
            running = False

        signal.signal(signal.SIGINT, _stop)
        signal.signal(signal.SIGTERM, _stop)

        self.stdout.write(self.style.SUCCESS(f"Listening on Kafka topics: {', '.join(consume_topics)}"))
        try:
            while running:
                records = consumer.poll(timeout_ms=1000)
                for tp, messages in records.items():
                    for msg in messages:
                        try:
                            consume_event_idempotently(
                                tp.topic,
                                msg.value,
                                lambda evt, topic=tp.topic: handle_domain_event(topic, evt),
                            )
                        except Exception:
                            logger.exception("Error handling Kafka message", extra={"extra_data": {"topic": tp.topic}})
                if records:
                    try:
                        consumer.commit()
                    except (CommitFailedError, KafkaError) as exc:
                        logger.warning("Kafka commit skipped due to rebalance: %s", exc)
        finally:
            consumer.close()
            sys.stdout.write("Kafka consumer stopped cleanly.\n")
