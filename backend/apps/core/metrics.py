from prometheus_client import Counter, Histogram

AUTH_FAILURES_TOTAL = Counter(
    "municipal_auth_failures_total",
    "Total authentication failures",
    ["reason", "user_category"],
)

KAFKA_EVENTS_PUBLISHED_TOTAL = Counter(
    "municipal_kafka_events_published_total",
    "Total Kafka events published",
    ["topic", "status"],
)

KAFKA_EVENTS_CONSUMED_TOTAL = Counter(
    "municipal_kafka_events_consumed_total",
    "Total Kafka events consumed",
    ["topic", "status"],
)

CELERY_TASK_FAILURES_TOTAL = Counter(
    "municipal_celery_task_failures_total",
    "Total Celery background task failures",
    ["task_name"],
)

CELERY_TASK_DURATION_SECONDS = Histogram(
    "municipal_celery_task_duration_seconds",
    "Celery task execution time in seconds",
    ["task_name"],
    buckets=(0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 15.0),
)

REWARD_POINTS_AWARDED_TOTAL = Counter(
    "municipal_reward_points_awarded_total",
    "Total reward points credited to citizens",
    ["source"],
)

SNAPS_SUBMITTED_TOTAL = Counter(
    "municipal_snaps_submitted_total",
    "Total citizen snaps submitted",
    ["status"],
)

COMPLAINTS_CREATED_TOTAL = Counter(
    "municipal_complaints_created_total",
    "Total municipal complaints created",
    ["priority"],
)
