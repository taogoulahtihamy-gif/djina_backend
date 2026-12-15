"""
core/otp.py
Utilitaires OTP (cache) : génération, validation, invalidation.
"""
import os
import secrets
from datetime import datetime, timezone
import string
import logging
from django.core.cache import cache

logger = logging.getLogger(__name__)

OTP_LENGTH = 6
OTP_TTL = 300          # 5 minutes
OTP_MAX_ATTEMPTS = 5   # tentatives max
OTP_COOLDOWN = 60      # cooldown avant renvoi


def _otp_key(phone: str) -> str:
    return f"otp:code:{phone}"


def _attempts_key(phone: str) -> str:
    return f"otp:attempts:{phone}"


def _cooldown_key(phone: str) -> str:
    return f"otp:cooldown:{phone}"


def _demo_code(phone):
    if os.environ.get("DJANGO_SETTINGS_MODULE") != "transport_platform.demo_settings":
        return None
    key = {"+000000000002": "DEMO_CLIENT_OTP", "+000000000003": "DEMO_DRIVER_OTP"}.get(phone)
    if not key:
        return None
    try:
        expiry = datetime.fromisoformat(os.environ.get("DEMO_OTP_EXPIRES", ""))
        if datetime.now(timezone.utc) >= expiry:
            return None
    except (ValueError, TypeError):
        return None
    code = os.environ.get(key, "")
    return code if len(code) == 6 and code.isascii() and code.isdigit() else None


def generate_otp(phone: str) -> str:
    if cache.get(_cooldown_key(phone)):
        raise ValueError("Please wait before requesting a new OTP.")

    code = _demo_code(phone)
    if code is None:
        if os.environ.get("DJANGO_SETTINGS_MODULE") == "transport_platform.demo_settings":
            raise ValueError("Accès OTP de démonstration expiré ou non configuré.")
        code = "".join(secrets.choice(string.digits) for _ in range(OTP_LENGTH))
    cache.set(_otp_key(phone), code, timeout=OTP_TTL)

    cache.delete(_attempts_key(phone))
    cache.set(_cooldown_key(phone), True, timeout=OTP_COOLDOWN)

    logger.info("OTP generated for phone %s", phone)
    return code


def validate_otp(phone: str, code: str) -> bool:
    stored = cache.get(_otp_key(phone))
    if stored is None:
        return False

    attempts = cache.get(_attempts_key(phone), 0) + 1
    cache.set(_attempts_key(phone), attempts, timeout=OTP_TTL)

    if attempts > OTP_MAX_ATTEMPTS:
        cache.delete(_otp_key(phone))
        cache.delete(_attempts_key(phone))
        logger.warning("Too many OTP attempts for phone %s — OTP invalidated", phone)
        return False

    if os.environ.get("DJANGO_SETTINGS_MODULE") == "transport_platform.demo_settings":
        configured = _demo_code(phone)
        if configured is None or not secrets.compare_digest(stored, configured):
            return False

    if not secrets.compare_digest(stored, code):
        return False

    cache.delete(_otp_key(phone))
    cache.delete(_attempts_key(phone))
    logger.info("OTP validated successfully for phone %s", phone)
    return True


def invalidate_otp(phone: str) -> None:
    cache.delete(_otp_key(phone))
    cache.delete(_attempts_key(phone))
    cache.delete(_cooldown_key(phone))
