from datetime import timedelta

from django.db import transaction
from django.utils import timezone
from rest_framework import generics, status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import User
from apps.accounts.permissions import SUPERVISOR_ROLES, scope_queryset_for_user
from apps.core.kafka import publish_event
from apps.core.metrics import COMPLAINTS_CREATED_TOTAL
from apps.core.mongo import log_activity, log_audit

from .models import Complaint, ComplaintUpdate
from .serializers import ComplaintSerializer


class ComplaintListCreateView(generics.ListCreateAPIView):
    serializer_class = ComplaintSerializer
    filterset_fields = ["status", "priority", "ward", "department", "category"]
    search_fields = ["reference_code", "title", "description", "location_text"]

    def get_queryset(self):
        qs = Complaint.objects.select_related("citizen", "ward", "department", "assigned_to").prefetch_related("updates")
        return scope_queryset_for_user(qs, self.request.user)

    def perform_create(self, serializer):
        user = self.request.user
        # Citizens create for themselves; Data Entry Operators can also register on behalf of a citizen if specified
        citizen = user
        if user.is_municipal and user.municipal_role == User.ROLE_DATA_ENTRY and self.request.data.get("citizen"):
            candidate = User.objects.filter(pk=self.request.data.get("citizen"), user_category=User.CATEGORY_CITIZEN).first()
            if candidate:
                citizen = candidate

        with transaction.atomic():
            complaint = serializer.save(citizen=citizen, status=Complaint.STATUS_SUBMITTED)
            ComplaintUpdate.objects.create(
                complaint=complaint,
                actor=user,
                from_status="",
                to_status=Complaint.STATUS_SUBMITTED,
                note="Complaint submitted.",
            )

        COMPLAINTS_CREATED_TOTAL.labels(priority=complaint.priority).inc()
        publish_event(
            "complaint.created",
            {
                "complaint_id": complaint.id,
                "reference_code": complaint.reference_code,
                "citizen_id": complaint.citizen_id,
                "ward_id": complaint.ward_id,
                "department_id": complaint.department_id,
                "title": complaint.title,
                "priority": complaint.priority,
            },
            key=str(complaint.id),
        )
        log_activity(user.id, "COMPLAINT_CREATED", "complaint", str(complaint.id), {"reference": complaint.reference_code})


class ComplaintDetailView(generics.RetrieveDestroyAPIView):
    serializer_class = ComplaintSerializer

    def get_queryset(self):
        qs = Complaint.objects.select_related("citizen", "ward", "department", "assigned_to").prefetch_related("updates")
        return scope_queryset_for_user(qs, self.request.user)

    def destroy(self, request, *args, **kwargs):
        user = request.user
        if user.user_category != User.CATEGORY_CITIZEN:
            return Response(
                {"error": {"code": "FORBIDDEN", "message": "Only residents can delete their own complaints."}},
                status=status.HTTP_403_FORBIDDEN,
            )

        complaint = self.get_queryset().filter(pk=kwargs["pk"], citizen=user).first()
        if not complaint:
            return Response(
                {"error": {"code": "NOT_FOUND", "message": "Complaint not found."}},
                status=status.HTTP_404_NOT_FOUND,
            )
        if complaint.status != Complaint.STATUS_SUBMITTED:
            return Response(
                {"error": {"code": "CONFLICT", "message": "A complaint can only be deleted before municipal processing starts."}},
                status=status.HTTP_409_CONFLICT,
            )
        if timezone.now() > complaint.created_at + timedelta(hours=1):
            return Response(
                {"error": {"code": "DELETION_WINDOW_EXPIRED", "message": "Complaints can only be deleted within one hour of submission."}},
                status=status.HTTP_410_GONE,
            )

        photo = complaint.photo
        with transaction.atomic():
            complaint.delete()
            if photo:
                transaction.on_commit(lambda: photo.delete(save=False))

        log_activity(user.id, "COMPLAINT_DELETED", "complaint", str(kwargs["pk"]))
        return Response(status=status.HTTP_204_NO_CONTENT)


class ComplaintAssignView(APIView):
    def post(self, request, pk):
        user = request.user
        if not (user.is_municipal and user.municipal_role in SUPERVISOR_ROLES):
            return Response(
                {"error": {"code": "FORBIDDEN", "message": "Only municipal supervisors can assign complaints."}},
                status=status.HTTP_403_FORBIDDEN,
            )

        complaint = scope_queryset_for_user(Complaint.objects.all(), user).filter(pk=pk).first()
        if not complaint:
            return Response(
                {"error": {"code": "NOT_FOUND", "message": "Complaint not found in your scope."}},
                status=status.HTTP_404_NOT_FOUND,
            )

        assignee_id = request.data.get("assigned_to")
        department_id = request.data.get("department")
        assignee = User.objects.filter(pk=assignee_id, user_category=User.CATEGORY_MUNICIPAL, is_suspended=False).first()
        if not assignee:
            return Response(
                {"error": {"code": "VALIDATION_ERROR", "message": "Valid municipal employee required for assigned_to."}},
                status=status.HTTP_422_UNPROCESSABLE_ENTITY,
            )

        prev_status = complaint.status
        with transaction.atomic():
            complaint.assigned_to = assignee
            if department_id:
                complaint.department_id = department_id
            elif assignee.department_id and not complaint.department_id:
                complaint.department_id = assignee.department_id
            complaint.status = Complaint.STATUS_ASSIGNED
            complaint.save()
            ComplaintUpdate.objects.create(
                complaint=complaint,
                actor=user,
                from_status=prev_status,
                to_status=Complaint.STATUS_ASSIGNED,
                note=f"Assigned to {assignee.username}.",
            )

        publish_event(
            "complaint.assigned",
            {
                "complaint_id": complaint.id,
                "reference_code": complaint.reference_code,
                "citizen_id": complaint.citizen_id,
                "assigned_to_id": assignee.id,
                "assigned_to_username": assignee.username,
            },
            key=str(complaint.id),
        )
        log_audit(user.id, user.municipal_role, "ASSIGN_COMPLAINT", str(complaint.id), {"assignee_id": assignee.id})
        return Response(ComplaintSerializer(complaint).data)


class ComplaintStatusUpdateView(APIView):
    def post(self, request, pk):
        user = request.user
        if not user.is_municipal:
            return Response(
                {"error": {"code": "FORBIDDEN", "message": "Only municipal staff can update complaint status."}},
                status=status.HTTP_403_FORBIDDEN,
            )

        complaint = scope_queryset_for_user(Complaint.objects.all(), user).filter(pk=pk).first()
        if not complaint:
            return Response(
                {"error": {"code": "NOT_FOUND", "message": "Complaint not found in your scope."}},
                status=status.HTTP_404_NOT_FOUND,
            )

        new_status = request.data.get("status")
        note = request.data.get("note", "")
        valid_statuses = {c[0] for c in Complaint.STATUS_CHOICES}
        if new_status not in valid_statuses:
            return Response(
                {"error": {"code": "VALIDATION_ERROR", "message": "Invalid complaint status."}},
                status=status.HTTP_422_UNPROCESSABLE_ENTITY,
            )

        prev_status = complaint.status
        with transaction.atomic():
            complaint.status = new_status
            if new_status == Complaint.STATUS_RESOLVED:
                complaint.resolved_at = timezone.now()
                if note:
                    complaint.resolution_notes = note
            complaint.save()
            ComplaintUpdate.objects.create(
                complaint=complaint,
                actor=user,
                from_status=prev_status,
                to_status=new_status,
                note=note,
            )

        publish_event(
            "complaint.updated",
            {
                "complaint_id": complaint.id,
                "reference_code": complaint.reference_code,
                "citizen_id": complaint.citizen_id,
                "from_status": prev_status,
                "to_status": new_status,
                "note": note,
            },
            key=str(complaint.id),
        )
        log_audit(user.id, user.municipal_role, "UPDATE_COMPLAINT_STATUS", str(complaint.id), {"to_status": new_status})
        return Response(ComplaintSerializer(complaint).data)
