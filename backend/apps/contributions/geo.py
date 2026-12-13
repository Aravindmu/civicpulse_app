import logging
import math
from django_redis import get_redis_connection

from .models import MasterIssuePin

logger = logging.getLogger(__name__)
REDIS_GEO_KEY = "civicpulse:open_pins_geo"
CLUSTER_RADIUS_METERS = 50.0


def haversine_meters(lat1: float, lon1: float, lat2: float, lon2: float) -> int:
    """Compute great-circle distance in meters between two WGS84 coordinates."""
    r = 6371000.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlam = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlam / 2) ** 2
    return round(2 * r * math.atan2(math.sqrt(a), math.sqrt(1 - a)))


def index_pin_in_redis(pin: MasterIssuePin) -> None:
    try:
        conn = get_redis_connection("default")
        if pin.status == MasterIssuePin.STATUS_RESOLVED:
            conn.zrem(REDIS_GEO_KEY, str(pin.id))
        else:
            conn.geoadd(REDIS_GEO_KEY, (float(pin.longitude), float(pin.latitude), str(pin.id)))
    except Exception as exc:
        logger.warning("Failed updating Redis geo index for pin %s: %s", pin.id, exc)


def find_nearby_open_pin(lat: float, lng: float, category_id: int, radius_m: float = CLUSTER_RADIUS_METERS) -> tuple[MasterIssuePin | None, int | None]:
    """Find the closest open MasterIssuePin within 50m for the same category using Redis GEO + MySQL fallback."""
    candidate_ids: list[int] = []
    distances: dict[int, int] = {}

    try:
        conn = get_redis_connection("default")
        results = conn.georadius(REDIS_GEO_KEY, lng, lat, radius_m, unit="m", withdist=True, sort="ASC")
        for member, dist_m in results:
            pid = int(member.decode() if isinstance(member, bytes) else member)
            candidate_ids.append(pid)
            distances[pid] = round(float(dist_m))
    except Exception:
        candidate_ids = []

    if candidate_ids:
        pins = MasterIssuePin.objects.filter(
            id__in=candidate_ids,
            category_id=category_id,
        ).exclude(status=MasterIssuePin.STATUS_RESOLVED).select_related("category", "ward")
        by_id = {p.id: p for p in pins}
        for pid in candidate_ids:
            if pid in by_id:
                return by_id[pid], distances.get(pid, 0)

    # Fallback scan against MySQL open pins (covers Redis restart/eviction)
    best_pin = None
    best_dist = None
    open_pins = (
        MasterIssuePin.objects.filter(category_id=category_id)
        .exclude(status=MasterIssuePin.STATUS_RESOLVED)
        .select_related("category", "ward")[:200]
    )
    for pin in open_pins:
        index_pin_in_redis(pin)
        dist = haversine_meters(lat, lng, float(pin.latitude), float(pin.longitude))
        if dist <= radius_m and (best_dist is None or dist < best_dist):
            best_dist = dist
            best_pin = pin

    return best_pin, best_dist
