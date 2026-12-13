import secrets

from django.utils import timezone
from rest_framework import generics, status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsSuperOrMunicipalAdmin
from apps.core.mongo import log_audit

from .models import Notification
from .serializers import NotificationSerializer
from .tasks import broadcast_announcement_task


class NotificationListView(generics.ListAPIView):
    serializer_class = NotificationSerializer
    filterset_fields = ["category", "is_read"]

    def get_queryset(self):
        return Notification.objects.filter(recipient=self.request.user)


class NotificationMarkReadView(APIView):
    def post(self, request, pk=None):
        now = timezone.now()
        if pk is not None:
            updated = Notification.objects.filter(pk=pk, recipient=request.user).update(is_read=True, read_at=now)
            if not updated:
                return Response({"error": {"code": "NOT_FOUND", "message": "Notification not found."}}, status=status.HTTP_404_NOT_FOUND)
        else:
            Notification.objects.filter(recipient=request.user, is_read=False).update(is_read=True, read_at=now)
        return Response({"status": "ok"})


class MunicipalAnnouncementView(APIView):
    permission_classes = [IsSuperOrMunicipalAdmin]

    def post(self, request):
        title = (request.data.get("title") or "").strip()
        message = (request.data.get("message") or "").strip()
        ward_id = request.data.get("ward_id")
        if not title or not message:
            return Response(
                {"error": {"code": "VALIDATION_ERROR", "message": "title and message are required."}},
                status=status.HTTP_422_UNPROCESSABLE_ENTITY,
            )
        ref = secrets.token_hex(6)
        try:
            broadcast_announcement_task.delay(title, message, ward_id, ref)
        except Exception:
            broadcast_announcement_task(title, message, ward_id, ref)

        log_audit(request.user.id, request.user.municipal_role, "BROADCAST_ANNOUNCEMENT", ref, {"ward_id": ward_id})
        return Response({"status": "queued", "announcementRef": ref}, status=status.HTTP_202_ACCEPTED)
