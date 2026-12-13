# Runbook: Kafka Consumer Lag / Broker Down

**Alert:** `KafkaBrokerDown`, `KafkaConsumerLagHigh`, `CeleryTaskFailuresHigh`

## First Check
1. Inspect Kafka container: `docker compose -f D:\docker_files\docker-compose.yml logs --tail=50 kafka kafka-exporter`
2. Check consumer group lag and Celery worker logs.
3. Verify `ProcessedEvent` and dead-letter logs in MongoDB (`municipal_logs.dead_letter_events`).

## Escalation
Distributed Systems / Backend On-Call.
