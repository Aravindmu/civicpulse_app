from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from functools import lru_cache
import logging
import sys

from django.conf import settings
from pymongo import ASCENDING, DESCENDING, MongoClient

from .logging import request_id_var

logger = logging.getLogger(__name__)
_MONGO_LOG_EXECUTOR = ThreadPoolExecutor(max_workers=2, thread_name_prefix="mongo-log")


def _dispatch_mongo_write(fn, *args) -> None:
    if "test" in sys.argv:
        fn(*args)
    else:
        _MONGO_LOG_EXECUTOR.submit(fn, *args)


@lru_cache(maxsize=1)
def get_mongo_client() -> MongoClient:
    return MongoClient(
        settings.MONGO_URI,
        serverSelectionTimeoutMS=3000,
        connectTimeoutMS=3000,
        socketTimeoutMS=5000,
    )


def get_mongo_db():
    client = get_mongo_client()
    return client[settings.MONGO_DB_NAME]


def ensure_mongo_indexes() -> None:
    db = get_mongo_db()
    db.activity_logs.create_index([("user_id", ASCENDING), ("created_at", DESCENDING)])
    db.audit_logs.create_index([("actor_id", ASCENDING), ("created_at", DESCENDING)])
    db.event_archives.create_index([("event_id", ASCENDING)], unique=True)
    db.event_archives.create_index([("topic", ASCENDING), ("created_at", DESCENDING)])
    db.contribution_metadata.create_index([("contribution_id", ASCENDING)], unique=True)
    db.dead_letter_events.create_index([("created_at", DESCENDING)])


def _sync_insert(collection_name: str, doc: dict) -> None:
    try:
        db = get_mongo_db()
        db[collection_name].insert_one(doc)
    except Exception:
        logger.exception(
            "MongoDB insert failed",
            extra={"extra_data": {"collection": collection_name}},
        )


def _safe_insert(collection_name: str, document: dict) -> None:
    doc = {
        **document,
        "request_id": request_id_var.get(),
        "created_at": datetime.now(timezone.utc),
    }
    _dispatch_mongo_write(_sync_insert, collection_name, doc)


def log_activity(user_id: int | None, action: str, entity_type: str, entity_id: str, metadata: dict | None = None) -> None:
    _safe_insert(
        "activity_logs",
        {
            "user_id": user_id,
            "action": action,
            "entity_type": entity_type,
            "entity_id": str(entity_id),
            "metadata": metadata or {},
        },
    )


def log_audit(actor_id: int | None, actor_role: str, action: str, target: str, details: dict | None = None) -> None:
    _safe_insert(
        "audit_logs",
        {
            "actor_id": actor_id,
            "actor_role": actor_role,
            "action": action,
            "target": target,
            "details": details or {},
        },
    )


def archive_kafka_event(event_id: str, topic: str, payload: dict) -> None:
    try:
        db = get_mongo_db()
        db.event_archives.update_one(
            {"event_id": event_id},
            {
                "$setOnInsert": {
                    "event_id": event_id,
                    "topic": topic,
                    "payload": payload,
                    "request_id": request_id_var.get(),
                    "created_at": datetime.now(timezone.utc),
                }
            },
            upsert=True,
        )
    except Exception:
        logger.exception("MongoDB event archive failed", extra={"extra_data": {"event_id": event_id, "topic": topic}})


def _sync_store_contribution_metadata(contribution_id: int, metadata: dict) -> None:
    try:
        db = get_mongo_db()
        db.contribution_metadata.update_one(
            {"contribution_id": contribution_id},
            {"$set": {"contribution_id": contribution_id, "metadata": metadata, "updated_at": datetime.now(timezone.utc)}},
            upsert=True,
        )
    except Exception:
        logger.exception("MongoDB contribution metadata write failed")


def store_contribution_metadata(contribution_id: int, metadata: dict) -> None:
    _dispatch_mongo_write(_sync_store_contribution_metadata, contribution_id, metadata)


def log_dead_letter_event(topic: str, payload: dict, error: str) -> None:
    _safe_insert(
        "dead_letter_events",
        {
            "topic": topic,
            "payload": payload,
            "error": error,
        },
    )
