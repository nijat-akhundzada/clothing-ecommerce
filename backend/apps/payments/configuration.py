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


def load_provider_config():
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
        or not return_url
        or https_origin(return_url) != return_url
        or any(not origin or https_origin(origin) != origin for origin in origins)
        or not (0 < multiplier <= 10**9 and 0 < timeout <= 30)
    ):
        raise ImproperlyConfigured(
            "United Payment requires credentials, AZN, HTTPS URLs and valid limits."
        )
    return ProviderConfig(
        base_url, email, password, multiplier, currency, return_url, origins, timeout
    )
