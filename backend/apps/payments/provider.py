import json
import logging
from decimal import Decimal, InvalidOperation
from http.client import HTTPException, HTTPSConnection
from urllib.parse import urlsplit

from .configuration import https_origin
from .models import PaymentStatus

logger = logging.getLogger("clothing.payments")

# Names are copied from the contract, never from arbitrary provider-authored strings.
SAFE_FIELDS = frozenset(
    {
        "token",
        "clientOrderId",
        "transactionId",
        "status",
        "transactionType",
        "url",
        "amount",
        "currency",
        "isSuccess",
        "isReversed",
        "refundAmount",
        "errorCode",
        "bankName",
    }
)

MAX_RESPONSE = 1024 * 1024
MAX_INT64 = 2**63 - 1


class ProviderError(Exception):
    def __init__(self, reason="unspecified"):
        self.reason = reason
        super().__init__(reason)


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
        raise ProviderError("invalid_transaction_id")
    return value


def _validate_identity(payload, payment):
    if payload.get("clientOrderId") != str(payment.merchant_id):
        raise ProviderError("merchant_order_mismatch")
    transaction_type = payload.get("transactionType")
    if not isinstance(transaction_type, str) or transaction_type.lower() != "purchase":
        raise ProviderError("unexpected_transaction_type")
    tx_id = _transaction_id(payload)
    if payment.transaction_id is not None and tx_id != payment.transaction_id:
        raise ProviderError("transaction_id_mismatch")
    return tx_id


def classify_verification(payload, payment, *, azn_only_verified=False):
    tx_id = _validate_identity(payload, payment)
    try:
        amount = Decimal(str(payload["amount"]))
        refund = Decimal(str(payload.get("refundAmount", 0)))
    except (KeyError, InvalidOperation):
        raise ProviderError("invalid_amount") from None
    if not amount.is_finite() or amount != payment.provider_units:
        raise ProviderError("amount_mismatch")
    status = str(payload.get("status")).strip().upper()
    success = payload.get("isSuccess")
    if "currency" not in payload:
        pending = success is False and status in {"PENDING", "CREATED"}
        confirmed_azn = (
            azn_only_verified
            and payment.currency == "AZN"
            and success is True
            and status == "APPROVED"
            and payload.get("errorCode") == "00"
        )
        if not (pending or confirmed_azn):
            raise ProviderError("currency_unverified")
    else:
        currency = payload["currency"]
        if not isinstance(currency, str) or currency.upper() != payment.currency:
            raise ProviderError("currency_mismatch")
    if (
        not refund.is_finite()
        or refund != 0
        or payload.get("isReversed", False) is not False
    ):
        raise ProviderError("refund_or_reversal")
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
    raise ProviderError("inconsistent_provider_status")


class UnitedPayment:
    def __init__(self, config, *, order_id):
        self.config = config
        self.order_id = order_id

    def _post(self, path, payload, token=None):
        logger.info(
            "Provider request",
            extra={
                "event": "payment_provider_request",
                "order_id": self.order_id,
                "method": "POST",
                "path": path,
            },
        )
        base = urlsplit(self.config.base_url)
        conn = HTTPSConnection(base.hostname, base.port, timeout=self.config.timeout)
        headers = {"Accept": "application/json", "Content-Type": "application/json"}
        if token:
            headers["x-auth-token"] = token
        try:
            conn.request("POST", base.path + path, json.dumps(payload), headers)
            response = conn.getresponse()
            logger.info(
                "Provider HTTP response",
                extra={
                    "event": "payment_provider_http",
                    "path": path,
                    "order_id": self.order_id,
                    "status": response.status,
                },
            )
            body = response.read(MAX_RESPONSE + 1)
            if len(body) > MAX_RESPONSE:
                raise ProviderError("response_too_large")
            try:
                result = json.loads(body, parse_float=Decimal)
            except (ValueError, RecursionError):
                result = None
            if isinstance(result, dict):
                logger.info(
                    "Provider response shape",
                    extra={
                        "event": "payment_provider_fields",
                        "path": path,
                        "order_id": self.order_id,
                        "response_fields": sorted(result.keys() & SAFE_FIELDS),
                        "unknown_field_count": len(result.keys() - SAFE_FIELDS),
                    },
                )
            if not 200 <= response.status < 300:
                raise ProviderError("http_error")
            if not isinstance(result, dict):
                raise ProviderError("invalid_response")
            return result
        except (HTTPException, OSError, ValueError):
            raise ProviderError("transport_error") from None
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
            raise ProviderError("invalid_auth_token")
        return token

    def checkout(self, payment):
        try:
            token = self.authenticate()
        except ProviderError as exc:
            _log_rejection("auth", payment.order_id, exc.reason)
            raise CheckoutAuthenticationError(exc.reason) from None
        try:
            response = self._create_checkout(payment, token)
            return self._checkout_result(payment, response)
        except ProviderError as exc:
            _log_rejection("checkout", payment.order_id, exc.reason)
            raise

    def _create_checkout(self, payment, token):
        base = f"{self.config.return_origin}/payments/{payment.order_id}"
        return self._post(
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

    def _checkout_result(self, payment, response):
        url = response.get("url")
        origin = (
            https_origin(url) if isinstance(url, str) and len(url) <= 2048 else None
        )
        allowed = origin in self.config.hosted_origins
        logger.info(
            "Provider checkout origin",
            extra={
                "event": "payment_provider_checkout_origin",
                "order_id": payment.order_id,
                "checkout_origin": origin if allowed else None,
                "origin_validation": "allowed"
                if allowed
                else "unlisted"
                if origin
                else "invalid",
            },
        )
        tx_id = _validate_identity(response, payment)
        if not origin:
            raise ProviderError("invalid_checkout_url")
        if not allowed:
            raise ProviderError("checkout_origin_unlisted")
        if (
            not isinstance(response.get("status"), str)
            or not response["status"].strip()
        ):
            raise ProviderError("missing_checkout_status")
        return tx_id, url

    def status(self, payment):
        try:
            payload = self._post(
                "/transactions/transaction-status-by-order-id-detailed",
                {"clientOrderId": str(payment.merchant_id)},
                self.authenticate(),
            )
            return classify_verification(
                payload, payment, azn_only_verified=self.config.azn_only_verified
            )
        except ProviderError as exc:
            _log_rejection("status", payment.order_id, exc.reason)
            raise


def _log_rejection(operation, order_id, reason):
    logger.warning(
        "Provider response rejected",
        extra={
            "event": "payment_provider_rejected",
            "operation": operation,
            "order_id": order_id,
            "reason": reason,
        },
    )
