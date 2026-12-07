import os
from dataclasses import dataclass
from urllib.parse import urlsplit

from django.core.exceptions import ImproperlyConfigured


def https_origin(value):
    try:
        url = urlsplit(value)
        port = url.port
    except ValueError:
        return None
    if (
        url.scheme != "https"
        or not url.hostname
        or url.username is not None
        or any(ord(char) <= 32 or ord(char) == 127 for char in value)
        or "\\" in value
    ):
        return None
    authority = url.netloc.lower()
    if port == 443:
        authority = authority.removesuffix(":443")
    return f"https://{authority}"


@dataclass(frozen=True)
class ProviderConfig:
    base_url: str
    email: str
    password: str
    multiplier: int
    currency: str
    return_origin: str
    hosted_origins: frozenset[str]
    timeout: float
    azn_only_verified: bool = False


SANDBOX_ORIGIN = "https://test-vpos.unitedpayment.az"


def _valid_return_origin(value, base_url, debug):
    if https_origin(value) == value and value:
        return True
    if not (
        debug
        and https_origin(base_url) == SANDBOX_ORIGIN
        and os.getenv("UNITED_PAYMENT_ALLOW_LOOPBACK_HTTP", "false").lower() == "true"
    ):
        return False
    if not value.startswith("http://"):
        return False
    secure_equivalent = "https://" + value[len("http://") :]
    return https_origin(secure_equivalent) == secure_equivalent and urlsplit(
        value
    ).hostname in {"localhost", "127.0.0.1", "::1"}


def load_provider_config(*, debug=False):
    enabled = os.getenv("UNITED_PAYMENT_ENABLED", "false").lower()
    if enabled not in ("true", "false"):
        raise ImproperlyConfigured("UNITED_PAYMENT_ENABLED must be true or false.")
    if enabled == "false":
        return None
    try:
        multiplier = int(os.environ["UNITED_PAYMENT_AMOUNT_MULTIPLIER"])
        timeout = float(os.getenv("UNITED_PAYMENT_TIMEOUT", "10"))
    except (ValueError, KeyError):
        raise ImproperlyConfigured(
            "Configure the United Payment amount multiplier and timeout."
        ) from None
    base_url = os.getenv("UNITED_PAYMENT_BASE_URL", "").rstrip("/")
    email = os.getenv("UNITED_PAYMENT_EMAIL", "")
    password = os.getenv("UNITED_PAYMENT_PASSWORD", "")
    currency = os.getenv("UNITED_PAYMENT_CURRENCY", "AZN")
    return_url = os.getenv("UNITED_PAYMENT_RETURN_ORIGIN", "").rstrip("/")
    configured_origins = os.getenv("UNITED_PAYMENT_HOSTED_ORIGINS", "").split(",")
    origins = frozenset(origin.strip().rstrip("/") for origin in configured_origins)
    if (
        not https_origin(base_url)
        or urlsplit(base_url).query
        or urlsplit(base_url).fragment
        or not email
        or not password
        or currency != "AZN"
        or not _valid_return_origin(return_url, base_url, debug)
        or any(not origin or https_origin(origin) != origin for origin in origins)
        or not (0 < multiplier <= 10**9 and 0 < timeout <= 30)
    ):
        raise ImproperlyConfigured(
            "United Payment requires credentials, AZN, valid URLs and valid limits."
        )
    attestation = os.getenv("UNITED_PAYMENT_VERIFIED_AZN_MERCHANT", "")
    if attestation and attestation != f"{https_origin(base_url)}|{email}":
        raise ImproperlyConfigured(
            "The verified AZN merchant must match the configured provider origin and merchant email."
        )
    return ProviderConfig(
        base_url,
        email,
        password,
        multiplier,
        currency,
        return_url,
        origins,
        timeout,
        azn_only_verified=bool(attestation),
    )
