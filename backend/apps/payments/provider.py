import json
from decimal import Decimal, InvalidOperation
from http.client import HTTPException, HTTPSConnection
from urllib.parse import urlsplit

from .configuration import https_origin
from .models import PaymentStatus

MAX_RESPONSE = 1024 * 1024
MAX_INT64 = 2**63 - 1


class ProviderError(Exception):
    pass


class CheckoutAuthenticationError(ProviderError):
    """Provider authentication failed before any checkout request was sent."""


def provider_amount(amount, multiplier):
    units = amount * multiplier
    if (
        not units.is_finite()
        or not 0 < units <= MAX_INT64
        or units != units.to_integral_value()
    ):
        raise ValueError("Amount cannot be represented in provider units.")
    return int(units)


def _transaction_id(payload):
    value = payload.get("transactionId")
    if type(value) is not int or not 0 < value <= MAX_INT64:
        raise ProviderError("Invalid provider transaction ID.")
    return value


def _validate_identity(payload, payment):
    if (
        payload.get("clientOrderId") != str(payment.merchant_id)
        or str(payload.get("transactionType")).lower() != "purchase"
    ):
        raise ProviderError("Unexpected merchant order or transaction type.")
    tx_id = _transaction_id(payload)
    if payment.transaction_id is not None and tx_id != payment.transaction_id:
        raise ProviderError("Unexpected provider transaction ID.")
    return tx_id


def classify_verification(payload, payment):
    tx_id = _validate_identity(payload, payment)
    try:
        amount = Decimal(str(payload["amount"]))
        refund = Decimal(str(payload.get("refundAmount", 0)))
    except (KeyError, InvalidOperation):
        raise ProviderError("Invalid provider amount.") from None
    if (
        not amount.is_finite()
        or amount != payment.provider_units
        or str(payload.get("currency")).upper() != payment.currency
    ):
        raise ProviderError("Unexpected amount or currency.")
    if (
        not refund.is_finite()
        or refund != 0
        or payload.get("isReversed", False) is not False
    ):
        raise ProviderError("Reversal or refund requires manual investigation.")
    status = str(payload.get("status")).strip().upper()
    success = payload.get("isSuccess")
    if (
        success is True
        and status == "APPROVED"
        and payload.get("errorCode") in (None, "", "00")
    ):
        return tx_id, PaymentStatus.APPROVED, status
    if success is False:
        result = {
            "CREATED": PaymentStatus.PENDING,
            "PENDING": PaymentStatus.PENDING,
            "CANCELED": PaymentStatus.CANCELLED,
            "CANCELLED": PaymentStatus.CANCELLED,
            "DECLINED": PaymentStatus.DECLINED,
            "FAILED": PaymentStatus.FAILED,
        }.get(status)
        if result:
            return tx_id, result, status
    raise ProviderError("Unknown or inconsistent provider state.")


class UnitedPayment:
    def __init__(self, config):
        self.config = config

    def _post(self, path, payload, token=None):
        base = urlsplit(self.config.base_url)
        conn = HTTPSConnection(base.hostname, base.port, timeout=self.config.timeout)
        headers = {"Accept": "application/json", "Content-Type": "application/json"}
        if token:
            headers["x-auth-token"] = token
        try:
            conn.request("POST", base.path + path, json.dumps(payload), headers)
            response = conn.getresponse()
            if not 200 <= response.status < 300:
                raise ProviderError("Provider returned an unsuccessful HTTP status.")
            body = response.read(MAX_RESPONSE + 1)
            if len(body) > MAX_RESPONSE:
                raise ProviderError("Provider response exceeds the size limit.")
            result = json.loads(body, parse_float=Decimal)
            if not isinstance(result, dict):
                raise ProviderError("Invalid provider response.")
            return result
        except (HTTPException, OSError, ValueError):
            raise ProviderError("Could not obtain a valid provider response.") from None
        finally:
            conn.close()

    def authenticate(self):
        response = self._post(
            "/auth/", {"email": self.config.email, "password": self.config.password}
        )
        token = response.get("token")
        if (
            not isinstance(token, str)
            or not token.strip()
            or not token.isascii()
            or any(not 32 < ord(c) < 127 for c in token)
        ):
            raise ProviderError("Invalid provider token.")
        return token

    def checkout(self, payment):
        try:
            token = self.authenticate()
        except ProviderError:
            raise CheckoutAuthenticationError(
                "Could not authenticate with the payment provider."
            ) from None
        base = f"{self.config.return_origin}/payments/{payment.order_id}"
        response = self._post(
            "/transactions/checkout",
            {
                "clientOrderId": str(payment.merchant_id),
                "amount": payment.provider_units,
                "language": "EN",
                "successUrl": f"{base}/success",
                "cancelUrl": f"{base}/cancel",
                "declineUrl": f"{base}/failure",
            },
            token,
        )
        tx_id = _validate_identity(response, payment)
        url = response.get("url")
        if (
            not isinstance(url, str)
            or len(url) > 2048
            or https_origin(url) not in self.config.hosted_origins
        ):
            raise ProviderError("Invalid hosted checkout URL.")
        if (
            not isinstance(response.get("status"), str)
            or not response["status"].strip()
        ):
            raise ProviderError("Missing provider checkout status.")
        return tx_id, url

    def status(self, payment):
        payload = self._post(
            "/transactions/transaction-status-by-order-id-detailed",
            {"clientOrderId": str(payment.merchant_id)},
            self.authenticate(),
        )
        return classify_verification(payload, payment)
