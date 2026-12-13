# Runbook: Django Backend Down / High Errors

**Alert:** `DjangoBackendDown`, `HighDjango5xxErrorRate`, `HighDjangoLatencyP95`

## First Check
1. Verify Django / Daphne server health: `curl http://127.0.0.1:8000/api/v1/health/`
2. Check structured logs in `backend/logs/` or stdout for `level=ERROR` and `requestId`.
3. Confirm MySQL, MongoDB, Redis, and Kafka connectivity via `/api/v1/health/`.

## Escalation
Notify platform on-call or Super Administrator via Ops channel.
