import base64
import binascii
import json
import re
from uuid import UUID

from common.errors import AppError

from .provider import MAX_INT64

MAX_RETURN_BYTES = 8192
MAX_ENCODED_RETURN = 4 * ((MAX_RETURN_BYTES + 2) // 3)
OPTIONAL_FIELDS = (
    "BankTransaction",
    "CardMask",
    "CardUID",
    "BankSessionId",
    "BankOrderId",
)


def _unique_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError
        result[key] = value
    return result


def _reject_constant(_value):
    raise ValueError


def decode_return(encoded):
    """Return the two lookup identifiers; browser status and card fields are discarded."""
    try:
        if not 0 < len(encoded) <= MAX_ENCODED_RETURN:
            raise ValueError
        # Some providers append standard Base64 without escaping plus signs.
        value = encoded.replace(" ", "+")
        if not re.fullmatch(r"[A-Za-z0-9+/_-]+={0,2}", value):
            raise ValueError
        if "=" in value and len(value) % 4:
            raise ValueError
        raw = base64.b64decode(
            value + "=" * (-len(value) % 4), altchars=b"-_", validate=True
        )
        if len(raw) > MAX_RETURN_BYTES:
            raise ValueError
        payload = json.loads(
            raw.decode("utf-8"),
            object_pairs_hook=_unique_keys,
            parse_constant=_reject_constant,
        )
        if not isinstance(payload, dict):
            raise ValueError
        merchant_id = payload.get("OrderId")
        if not isinstance(merchant_id, str) or len(merchant_id) != 36:
            raise ValueError
        order_id = UUID(merchant_id)
        transaction_id = payload.get("Transaction")
        if type(transaction_id) is str and re.fullmatch(r"[0-9]{1,19}", transaction_id):
            transaction_id = int(transaction_id)
        if type(transaction_id) is not int or not 0 < transaction_id <= MAX_INT64:
            raise ValueError
        status = payload.get("Status")
        if not isinstance(status, str) or not status.strip() or len(status) > 64:
            raise ValueError
        for field in OPTIONAL_FIELDS:
            entry = payload.get(field)
            if entry is not None and (not isinstance(entry, str) or len(entry) > 256):
                raise ValueError
        return order_id, transaction_id
    except (ValueError, binascii.Error, RecursionError):
        raise AppError(
            "invalid_payment_return",
            "Invalid payment return. Check the payment from your order.",
            400,
        ) from None
