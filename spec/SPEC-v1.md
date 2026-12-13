# Spec: Smart Municipal Management, Citizen Engagement, Rewards & Monitoring Platform — V1

## Objective
Connect municipal authorities and citizens through a secure, cross-platform municipal operations and civic gamification platform backed by MySQL, MongoDB, Redis, Apache Kafka, Prometheus, Grafana, and Alertmanager.

## Tech Stack
- **Frontend**: React 19 + Vite + React Router + Tailwind CSS + Axios + PWA manifest (responsive 320px–1440px, WCAG 2.1 AA, zero HTML5 `<canvas>`).
- **Backend**: Python 3.13, Django 5, Django REST Framework, SimpleJWT, Django Channels (Daphne + `channels-redis`), Celery, `django-prometheus`, `mysqlclient` / `PyMySQL`, `pymongo`, `redis`, `confluent-kafka` / `kafka-python-ng`, `Pillow`, `imagehash`.
- **Infrastructure**: Existing `D:\docker_files\docker-compose.yml` (`mysql:8`, `mongo:7`, `redis:7`, `apache/kafka:3.8.0`) extended with `prometheus`, `grafana`, `alertmanager`, `mysqld-exporter`, `redis-exporter`, `mongodb-exporter`, `kafka-exporter`, `node-exporter`, `cadvisor`.

## Commands
- **Docker Stack**: `docker compose -f D:\docker_files\docker-compose.yml --env-file D:\docker_files\.env up -d`
- **Backend Tests**: `backend\.venv\Scripts\python.exe backend\manage.py test`
- **Backend Lint**: `ruff check backend`
- **Frontend Build**: `cmd /c "cd frontend && npm run build"`
- **Frontend Lint/Test**: `cmd /c "cd frontend && npm run lint && npm test"`

## Project Structure
- `backend/` — Modular Django project (`config/`, `apps/core/`, `apps/accounts/`, `apps/municipal/`, `apps/complaints/`, `apps/contributions/`, `apps/rewards/`, `apps/notifications/`)
- `frontend/` — React + Tailwind PWA (`src/api/`, `src/components/`, `src/features/`, `src/layouts/`, `src/hooks/`, `public/`)
- `monitoring/` — Prometheus config & rules, Alertmanager config, Grafana provisioning & 8 dashboards
- `docs/runbooks/` — Operational alert runbooks
- `D:\docker_files\docker-compose.yml` — Extended Docker infrastructure (preserving existing volumes)

## Boundaries
- **Always**: Validate all API inputs on server, enforce RBAC + ward/dept scoping, execute reward point/inventory/scratch mutations inside `transaction.atomic()` with unique references/row locks, keep PII out of logs/metrics/public leaderboards, never use `<canvas>`.
- **Ask First**: Recreating existing Docker volumes (never done), changing auth token structure after release.
- **Never**: Commit secrets, hardcode credentials, trust frontend point/reward calculations, grant municipal roles via public registration, issue rewards for unverified snaps, use `<canvas>`.

## Success Criteria
1. All existing Docker services (`mysql`, `mongo`, `redis`, `kafka`) and volumes (`mysql_data`, `mongo_data`, `kafka_data`) remain intact while Prometheus, Grafana, Alertmanager, and 6 exporters scrape live metrics cleanly.
2. Citizens can register, verify OTP (Redis), log in via JWT, submit complaints, upload compressed snaps with consent-gated GPS, earn points only after officer approval, scratch backend-determined cards (DOM/SVG), redeem locked-inventory gifts, view leaderboards, and receive real-time WebSocket notifications.
3. Municipal employees (6 roles) authenticate and see strictly role/department/ward-scoped complaints, snap verification queues, reward configurations, gift inventory, and analytics.
4. Kafka events publish and consume idempotently via `ProcessedEvent` and MongoDB audit logs record events without duplicating MySQL authoritative records.
5. Backend tests, frontend build/tests, Ruff, and Prometheus/Grafana/Alertmanager verification pass cleanly.
