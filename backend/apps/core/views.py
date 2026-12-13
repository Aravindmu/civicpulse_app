import hmac
import logging
import socket

from django.conf import settings
from django.core.cache import cache
from django.db import connections
from rest_framework import permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import OperationalAlert, SystemConfig
from .mongo import get_mongo_client, log_audit

logger = logging.getLogger(__name__)


class IsMunicipalAdmin(permissions.BasePermission):
    def has_permission(self, request, view):
        user = request.user
        return bool(
            user
            and user.is_authenticated
            and user.user_category == "MUNICIPAL"
            and user.municipal_role in {"SUPER_ADMIN", "MUNICIPAL_ADMIN"}
        )


class HealthCheckView(APIView):
    """Live infrastructure health probe checking MySQL, MongoDB, Redis, and Kafka."""

    permission_classes = [permissions.AllowAny]
    authentication_classes = []
    throttle_classes = []

    def get(self, request):
        checks = {}
        overall_ok = True

        # MySQL
        try:
            with connections["default"].cursor() as cursor:
                cursor.execute("SELECT 1")
            checks["mysql"] = {"status": "up"}
        except Exception as exc:
            overall_ok = False
            checks["mysql"] = {"status": "down", "detail": str(exc)}

        # MongoDB (cached 15s so transient container swap pauses do not stall /health/)
        cached_mongo = cache.get("healthcheck_mongo_result")
        if cached_mongo is not None:
            checks["mongodb"] = cached_mongo
            if cached_mongo.get("status") != "up":
                overall_ok = False
        else:
            try:
                client = get_mongo_client()
                client.admin.command("ping")
                mongo_status = {"status": "up"}
                cache.set("healthcheck_mongo_result", mongo_status, timeout=15)
                checks["mongodb"] = mongo_status
            except Exception as exc:
                overall_ok = False
                mongo_status = {"status": "down", "detail": str(exc)}
                cache.set("healthcheck_mongo_result", mongo_status, timeout=5)
                checks["mongodb"] = mongo_status

        # Redis
        try:
            cache.set("healthcheck_ping", "pong", timeout=10)
            val = cache.get("healthcheck_ping")
            checks["redis"] = {"status": "up" if val == "pong" else "degraded"}
        except Exception as exc:
            overall_ok = False
            checks["redis"] = {"status": "down", "detail": str(exc)}

        # Kafka (fast bounded broker TCP check, cached 15s so health checks never block worker threads)
        if getattr(settings, "KAFKA_ENABLED", True):
            cached_kafka = cache.get("healthcheck_kafka_result")
            if cached_kafka is not None:
                checks["kafka"] = cached_kafka
                if cached_kafka.get("status") != "up":
                    overall_ok = False
            else:
                try:
                    bootstrap = settings.KAFKA_BOOTSTRAP_SERVERS.split(",")[0].strip()
                    host, _, port_str = bootstrap.partition(":")
                    port = int(port_str or "9092")
                    with socket.create_connection((host, port), timeout=1.5):
                        pass
                    kafka_status = {"status": "up", "broker": bootstrap}
                    cache.set("healthcheck_kafka_result", kafka_status, timeout=15)
                    checks["kafka"] = kafka_status
                except Exception as exc:
                    overall_ok = False
                    kafka_status = {"status": "down", "detail": str(exc)}
                    cache.set("healthcheck_kafka_result", kafka_status, timeout=5)
                    checks["kafka"] = kafka_status
        else:
            checks["kafka"] = {"status": "disabled"}

        http_code = status.HTTP_200_OK if overall_ok else status.HTTP_503_SERVICE_UNAVAILABLE
        return Response({"status": "healthy" if overall_ok else "degraded", "services": checks}, status=http_code)


class AlertmanagerWebhookView(APIView):
    """Ingests Alertmanager webhook payloads into OperationalAlert (technical ops only)."""

    permission_classes = [permissions.AllowAny]
    authentication_classes = []
    throttle_classes = []

    def post(self, request):
        expected_token = getattr(settings, "ALERTMANAGER_WEBHOOK_TOKEN", "")
        provided = request.headers.get("X-Alertmanager-Token", "")
        if expected_token and provided and not hmac.compare_digest(provided, expected_token):
            return Response(
                {"error": {"code": "UNAUTHORIZED", "message": "Invalid webhook token."}},
                status=status.HTTP_401_UNAUTHORIZED,
            )

        alerts = request.data.get("alerts", [])
        if not isinstance(alerts, list):
            return Response(
                {"error": {"code": "VALIDATION_ERROR", "message": "alerts must be a list."}},
                status=status.HTTP_422_UNPROCESSABLE_ENTITY,
            )

        created = 0
        for item in alerts:
            labels = item.get("labels", {})
            annotations = item.get("annotations", {})
            OperationalAlert.objects.create(
                alert_name=labels.get("alertname", "UnknownAlert")[:120],
                severity=labels.get("severity", "warning")[:32],
                service=labels.get("service", "")[:64],
                status=item.get("status", OperationalAlert.STATUS_FIRING)[:16],
                summary=annotations.get("summary", "")[:255],
                description=annotations.get("description", ""),
                labels=labels,
                annotations=annotations,
            )
            created += 1

        return Response({"received": created}, status=status.HTTP_201_CREATED)


class OperationalAlertListView(APIView):
    """Admin-only list of infrastructure alerts from Prometheus/Alertmanager."""

    permission_classes = [IsMunicipalAdmin]

    def get(self, request):
        alerts = OperationalAlert.objects.all()[:100]
        data = [
            {
                "id": a.id,
                "alertName": a.alert_name,
                "severity": a.severity,
                "service": a.service,
                "status": a.status,
                "summary": a.summary,
                "description": a.description,
                "receivedAt": a.received_at,
            }
            for a in alerts
        ]
        return Response({"data": data})


class SystemConfigView(APIView):
    """Admin-only system configuration management."""

    permission_classes = [IsMunicipalAdmin]

    def get(self, request):
        configs = list(SystemConfig.objects.values("key", "value", "description", "updated_at"))
        return Response({"data": configs})

    def put(self, request):
        key = (request.data.get("key") or "").strip()
        value = request.data.get("value")
        description = request.data.get("description", "")
        if not key or value is None:
            return Response(
                {"error": {"code": "VALIDATION_ERROR", "message": "key and value are required."}},
                status=status.HTTP_422_UNPROCESSABLE_ENTITY,
            )
        obj, _ = SystemConfig.objects.update_or_create(
            key=key,
            defaults={"value": value, "description": description},
        )
        log_audit(request.user.id, request.user.municipal_role, "UPDATE_SYSTEM_CONFIG", key, {"value": value})
        return Response({"key": obj.key, "value": obj.value, "description": obj.description})
