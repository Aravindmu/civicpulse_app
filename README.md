# CivicPulse — Smart Municipal Management, Citizen Engagement, Rewards & Monitoring Platform

A cross-platform **Micro-Frontend (MFE)** + **Backend-for-Frontend (BFF)** municipal operations and civic gamification platform built with React 19, Tailwind CSS, Django 5, DRF, SimpleJWT, Django Channels, Celery, MySQL 8, MongoDB 7, Redis 7, Apache Kafka 3.8, Prometheus, Grafana, and Alertmanager.

## Architecture Overview

- **Micro-Frontend Shell (`frontend/src/App.jsx`) & Remotes (`frontend/src/mfes/`)**
  - `mfe-citizen`: Citizen Dashboard, Snap & Contribute (mobile camera + consent-gated GPS), Complaint Filing & Tracking, Live Notifications, Privacy Profile.
  - `mfe-rewards`: Interactive Scratch Card Vault (**pure SVG mask + DOM confetti, zero `<canvas>`**), Rewards Marketplace, Points Ledger, Privacy-safe Leaderboards.
  - `mfe-admin`: Municipal Administration & Officer Portal (role/department/ward-scoped), Snap Verification Queue, Complaint Assignment/Resolution, Reward Policy & Gift Inventory, Employee/Citizen Management, MongoDB Audit Logs, Alertmanager Operational Alerts. Administrators can issue email-bound, single-use municipal staff invitations and approve registrations after email verification.
- **Backend-for-Frontend (`backend/apps/bff/`)**
  - Issues `httpOnly`, `SameSite=Lax` JWT cookies (`civicpulse_access`, `civicpulse_refresh`) so JWTs are never stored in `localStorage`/`sessionStorage`.
  - Municipal staff registrations require an administrator-issued invitation, verify an email OTP, and remain unable to sign in until an administrator approves them.
  - Issues single-use 30-second Redis WebSocket tickets (`/api/v1/bff/auth/ws-ticket/`) for Django Channels authentication.
  - Provides aggregated single-round-trip bootstrap endpoints (`/api/v1/bff/citizen/bootstrap/`, `/api/v1/bff/rewards/hub/`, `/api/v1/bff/admin/bootstrap/`).
- **Storage & Event Responsibilities**
  - **MySQL (`appdb`)**: Authoritative relational store (accounts, 6 municipal roles, wards, departments, complaints, snaps, transaction-safe `PointLedgerEntry`, CSPRNG `ScratchCard`, locked `GiftItem`/`GiftRedemption`, notifications).
  - **MongoDB (`municipal_logs`)**: Activity logs, audit logs, Kafka event archives, contribution image metadata, dead-letter events.
  - **Redis**: Caching, OTP TTL/cooldown/lockout, DRF throttling, Celery broker/results, Channels layer, WS tickets.
  - **Apache Kafka (`3.8.0`)**: Dual-listener KRaft (`kafka:29092` internal, `localhost:9092` external) handling domain events (`citizen.registered`, `municipal.staff.registration_submitted`, `complaint.*`, `snap.*`, `reward.*`, `scratchcard.generated`, `notification.created`) with idempotent `ProcessedEvent` deduplication.
- **Monitoring & Alerting (`monitoring/` + `D:\docker_files\docker-compose.yml`)**
  - Prometheus (`:9090`), Alertmanager (`:9093`), Grafana (`:3001`) with 8 provisioned dashboards, plus `mysqld-exporter`, `mongodb-exporter`, `redis-exporter`, `kafka-exporter`, `node-exporter`, and `cadvisor`.

## Setup & Run Commands

### 1. Start Infrastructure & Monitoring Stack
```powershell
docker compose -f D:\docker_files\docker-compose.yml --env-file D:\docker_files\.env up -d
```

### 2. Backend (Django + Daphne + Celery + Kafka Consumer)
```powershell
backend\.venv\Scripts\python.exe backend\manage.py migrate
backend\.venv\Scripts\python.exe backend\manage.py seed_platform --with-demo-users --demo-password "<your-dev-password>"

# Terminal 1: ASGI / HTTP + WebSockets
cd backend; .\.venv\Scripts\daphne.exe -b 0.0.0.0 -p 8000 config.asgi:application

# Terminal 2: Celery Worker
cd backend; .\.venv\Scripts\celery.exe -A config worker -l info --pool=solo

# Terminal 3: Idempotent Kafka Consumer
backend\.venv\Scripts\python.exe backend\manage.py run_kafka_consumer
```

### 3. Frontend MFE + BFF Proxy
```powershell
cd frontend
npm run dev
```
- App Shell: `http://localhost:5173`
- Prometheus: `http://127.0.0.1:9090`
- Grafana: `http://127.0.0.1:3001` (credentials in `.env` / `D:\docker_files\.env`)
- Alertmanager: `http://127.0.0.1:9093`

### 4. Tests & Linting
```powershell
backend\.venv\Scripts\ruff.exe check backend
backend\.venv\Scripts\python.exe backend\manage.py test apps.accounts apps.complaints apps.contributions apps.rewards apps.notifications apps.bff
cd frontend && npm test && npm run build
```
