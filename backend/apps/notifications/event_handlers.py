from apps.notifications.models import Notification
from apps.notifications.tasks import create_and_push_notification


def handle_domain_event(topic: str, event: dict) -> None:
    """Translate Kafka domain events into user-facing notifications idempotently."""
    event_id = event["event_id"]
    payload = event["payload"]

    if topic == "citizen.registered":
        create_and_push_notification(
            recipient_id=payload["user_id"],
            category=Notification.CAT_ACCOUNT,
            title="Welcome to Smart Municipal Platform",
            message="Your citizen account has been created. Verify your OTP to unlock full participation.",
            payload=payload,
            idempotency_key=f"evt:{event_id}",
            send_email=True,
        )
    elif topic == "complaint.created":
        create_and_push_notification(
            recipient_id=payload["citizen_id"],
            category=Notification.CAT_COMPLAINT,
            title=f"Complaint Registered ({payload['reference_code']})",
            message=f"Your complaint '{payload['title']}' has been received and queued for review.",
            payload=payload,
            idempotency_key=f"evt:{event_id}",
        )
    elif topic == "complaint.assigned":
        create_and_push_notification(
            recipient_id=payload["citizen_id"],
            category=Notification.CAT_COMPLAINT,
            title=f"Complaint Assigned ({payload['reference_code']})",
            message=f"Your complaint has been assigned to {payload['assigned_to_username']}.",
            payload=payload,
            idempotency_key=f"evt:{event_id}:citizen",
        )
        create_and_push_notification(
            recipient_id=payload["assigned_to_id"],
            category=Notification.CAT_COMPLAINT,
            title=f"New Task Assigned ({payload['reference_code']})",
            message="A municipal complaint has been assigned to you for action.",
            payload=payload,
            idempotency_key=f"evt:{event_id}:assignee",
        )
    elif topic == "complaint.updated":
        create_and_push_notification(
            recipient_id=payload["citizen_id"],
            category=Notification.CAT_COMPLAINT,
            title=f"Complaint Status: {payload['to_status']}",
            message=f"Complaint {payload['reference_code']} moved from {payload['from_status']} to {payload['to_status']}.",
            payload=payload,
            idempotency_key=f"evt:{event_id}",
        )
    elif topic == "snap.submitted":
        create_and_push_notification(
            recipient_id=payload["citizen_id"],
            category=Notification.CAT_SNAP,
            title=f"Snap Submitted ({payload['reference_code']})",
            message="Your community impact snap is pending officer verification.",
            payload=payload,
            idempotency_key=f"evt:{event_id}",
        )
    elif topic == "snap.verified":
        status_label = payload["status"]
        pts = payload.get("points_awarded", 0)
        msg = (
            f"Your snap {payload['reference_code']} was approved! You earned {pts} reward points."
            if status_label in {"APPROVED", "REWARDED"}
            else f"Your snap {payload['reference_code']} was rejected: {payload.get('review_notes', '')}"
        )
        create_and_push_notification(
            recipient_id=payload["citizen_id"],
            category=Notification.CAT_SNAP,
            title=f"Snap {status_label.title()}",
            message=msg,
            payload=payload,
            idempotency_key=f"evt:{event_id}",
            send_email=True,
        )
    elif topic == "reward.earned":
        create_and_push_notification(
            recipient_id=payload["citizen_id"],
            category=Notification.CAT_REWARD,
            title=f"+{payload['points']} Reward Points Credited",
            message=f"{payload['description']}. Current balance: {payload['balance_after']} pts.",
            payload=payload,
            idempotency_key=f"evt:{event_id}",
        )
    elif topic == "scratchcard.generated":
        create_and_push_notification(
            recipient_id=payload["citizen_id"],
            category=Notification.CAT_REWARD,
            title="New Scratch Card Unlocked!",
            message=f"Card {payload['card_code']} is ready in your Scratch Cards vault.",
            payload=payload,
            idempotency_key=f"evt:{event_id}",
        )
    elif topic == "reward.redeemed":
        create_and_push_notification(
            recipient_id=payload["citizen_id"],
            category=Notification.CAT_REWARD,
            title=f"Gift Redemption {payload['status'].replace('_', ' ').title()}",
            message=f"Redemption {payload['reference_code']} for {payload['gift_name']} ({payload['points_spent']} pts).",
            payload=payload,
            idempotency_key=f"evt:{event_id}",
            send_email=True,
        )
