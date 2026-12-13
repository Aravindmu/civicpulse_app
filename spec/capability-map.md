# Capability Map: Smart Municipal Management, Citizen Engagement, Rewards & Monitoring Platform

| Module ID | Responsibility | Depends On |
|---|---|---|
| `infra-observability` | Extended Docker Compose (`prometheus`, `grafana`, `alertmanager`, 6 exporters, dual-listener Kafka) preserving existing `mysql`, `mongo`, `redis`, `kafka` and volumes | — |
| `core-platform` | Django 5 + DRF + Channels + Celery + `django-prometheus`, MySQL/Mongo/Redis/Kafka clients, structured JSON logging, idempotency primitives | `infra-observability` |
| `identity-rbac` | Citizen & Municipal Employee auth (SimpleJWT), 6 municipal roles, department/ward scoping, Redis OTP + rate limiting, MongoDB audit logs | `core-platform` |
| `municipal-ops` | Departments, Wards, Citizen/Employee CRUD, Complaints submission/assignment/tracking + Kafka events | `identity-rbac` |
| `citizen-rewards` | Snap & Contribute uploads, compression, duplicate detection, verification workflow, MySQL points ledger, backend-CSPRNG scratch cards (no Canvas), gift inventory locking, badges/levels, privacy-safe leaderboards | `municipal-ops` |
| `notifications-realtime` | Kafka consumers → Celery workers → MySQL notification history + Channels WebSocket push + email notifications; technical alerts via Alertmanager | `citizen-rewards` |
| `monitoring-dashboards` | 8 Grafana dashboards, Prometheus alert rules, Alertmanager routing/grouping/inhibition, runbooks | `core-platform`, `notifications-realtime` |
| `cross-platform-ui` | Responsive React + Vite + React Router + Tailwind CSS + Axios PWA (Citizen & Municipal Admin portals, zero `<canvas>`) | `identity-rbac`, `municipal-ops`, `citizen-rewards`, `notifications-realtime` |

Build order:
`infra-observability` → `core-platform` → `identity-rbac` → `municipal-ops` → `citizen-rewards` → `notifications-realtime` → `monitoring-dashboards` + `cross-platform-ui`
