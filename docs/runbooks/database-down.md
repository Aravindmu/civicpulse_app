# Runbook: Database Unavailable

**Alert:** `MySQLDown`, `MongoDBDown`, `RedisDown`

## First Check
1. Run `docker compose -f D:\docker_files\docker-compose.yml ps`
2. Check container logs: `docker compose -f D:\docker_files\docker-compose.yml logs --tail=50 mysql mongo redis`
3. Verify disk space and exporter metrics on Prometheus targets (`http://127.0.0.1:9090/targets`).

## Escalation
Database / Infrastructure Admin.
