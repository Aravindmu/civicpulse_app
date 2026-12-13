import hashlib
import hmac
import secrets

from django.conf import settings
from django.core.cache import cache
from django.core.mail import send_mail

OTP_TTL_SECONDS = 600
MAX_OTP_ATTEMPTS = 5
COOLDOWN_SECONDS = 60


def _hash_otp(purpose: str, user_id: int, code: str) -> str:
    payload = f"{purpose}:{user_id}:{code}".encode("utf-8")
    return hmac.new(settings.SECRET_KEY.encode("utf-8"), payload, hashlib.sha256).hexdigest()


def issue_otp(user, purpose: str = "verify") -> tuple[bool, str]:
    """Generate a 6-digit OTP stored in Redis with cooldown rate-limiting."""
    cooldown_key = f"otp:cooldown:{purpose}:{user.id}"
    if cache.get(cooldown_key):
        return False, "Please wait before requesting another OTP."

    code = f"{secrets.randbelow(900000) + 100000}"
    otp_key = f"otp:code:{purpose}:{user.id}"
    attempts_key = f"otp:attempts:{purpose}:{user.id}"

    cache.set(otp_key, _hash_otp(purpose, user.id, code), timeout=OTP_TTL_SECONDS)
    cache.set(attempts_key, 0, timeout=OTP_TTL_SECONDS)
    cache.set(cooldown_key, "1", timeout=COOLDOWN_SECONDS)

    send_mail(
        subject=f"Your Municipal Platform {purpose.upper()} OTP",
        message=f"Hello {user.username},\n\nYour verification code is: {code}\nThis code expires in 10 minutes.",
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=[user.email],
        fail_silently=True,
    )
    return True, "OTP sent to your registered email."


def verify_otp(user, code: str, purpose: str = "verify") -> tuple[bool, str]:
    otp_key = f"otp:code:{purpose}:{user.id}"
    attempts_key = f"otp:attempts:{purpose}:{user.id}"

    stored_hash = cache.get(otp_key)
    if not stored_hash:
        return False, "OTP expired or not requested."

    attempts = int(cache.get(attempts_key) or 0)
    if attempts >= MAX_OTP_ATTEMPTS:
        cache.delete(otp_key)
        return False, "Too many invalid OTP attempts. Please request a new code."

    candidate_hash = _hash_otp(purpose, user.id, str(code).strip())
    if not hmac.compare_digest(stored_hash, candidate_hash):
        cache.set(attempts_key, attempts + 1, timeout=OTP_TTL_SECONDS)
        return False, "Invalid OTP code."

    cache.delete(otp_key)
    cache.delete(attempts_key)
    return True, "OTP verified."
