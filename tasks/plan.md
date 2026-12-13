# Implementation Plan: Smart Municipal Platform

Source spec: [SPEC-v1.md](../spec/SPEC-v1.md)

## Overview
Build the platform incrementally in vertical slices: extend the Docker monitoring stack without disturbing existing volumes, establish the Django core with MySQL/MongoDB/Redis/Kafka/Prometheus, implement RBAC and municipal operations, build verified snap contributions and atomic rewards/scratch cards/marketplace, wire Kafka + Celery + Channels real-time notifications, build the responsive React PWA (without `<canvas>`), and provision Grafana dashboards and Alertmanager rules.

## Architecture Decisions
- **Dual Kafka Listeners**: `INTERNAL://kafka:29092` for Docker containers (`kafka-exporter`, optional containerized workers) and `EXTERNAL://localhost:9092` for host Django/Celery processes, preserving `kafka_data`.
- **MySQL Authoritative + MongoDB Event/Audit Store**: Authoritative transactional state lives in MySQL (`appdb`); flexible activity logs, audit metadata, and contribution metadata archives live in MongoDB (`municipal_logs`).
- **Atomic & Idempotent Rewards**: `PointLedgerEntry` enforces unique `idempotency_key`; `GiftItem` uses `select_for_update()` during redemption; `ScratchCard` determines reward outcome on backend creation using `secrets.SystemRandom` (`CSPRNG`) before the user ever scratches.
- **No-Canvas UI**: Scratch cards use pointer/touch-scrubbed SVG/DOM mask layers + CSS confetti; charts use Recharts / SVG components.

## Task List
- [ ] Task 1: Extend Docker Compose & monitoring configs (Prometheus, Alertmanager, 6 exporters, Grafana)
- [ ] Task 2: Initialize Django backend, virtualenv, MySQL/Mongo/Redis/Kafka/Prometheus core
- [ ] Task 3: Implement Identity, 6 Municipal Roles, Citizen Auth, Redis OTP & Audit Logs
- [ ] Task 4: Implement Departments, Wards, Employee/Citizen Management & Complaints
- [ ] Task 5: Implement Snap & Contribute, Duplicate Detection & Officer Verification Workflow
- [ ] Task 6: Implement Points Ledger, CSPRNG Scratch Cards, Gift Marketplace, Badges & Leaderboards
- [ ] Task 7: Implement Kafka Event Pipeline, Celery Workers & Channels WebSocket Notifications
- [ ] Task 8: Build Cross-Platform React + Tailwind PWA Frontend (Citizen & Admin Dashboards)
- [ ] Task 9: Provision 8 Grafana Dashboards, Alert Rules & Runbooks
- [ ] Task 10: End-to-End Integration, Security & Observability Verification
