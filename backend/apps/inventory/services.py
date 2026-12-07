from django.db import transaction

from common.errors import AppError

from .models import Stock

MAX_STOCK = 2_147_483_647


def initialize_stock(variant):
    return Stock.objects.create(variant=variant)


def lock_stocks(variant_ids):
    ids = set(variant_ids)
    stocks = {
        stock.variant_id: stock
        for stock in Stock.objects.select_for_update()
        .filter(variant_id__in=ids)
        .order_by("variant_id")
    }
    if stocks.keys() != ids:
        raise RuntimeError("Missing inventory row.")
    return stocks


def _apply_delta(stock, delta):
    quantity = stock.quantity + delta
    if not 0 <= quantity <= MAX_STOCK:
        raise AppError(
            "invalid_stock",
            "The adjustment would put stock outside the supported range.",
        )
    stock.quantity = quantity
    stock.save(update_fields=["quantity", "updated_at"])
    return stock


def allocate_locked(stocks, quantities):
    for variant_id, quantity in sorted(quantities.items()):
        _apply_delta(stocks[variant_id], -quantity)


def restore_locked(stocks, quantities):
    for variant_id, quantity in sorted(quantities.items()):
        _apply_delta(stocks[variant_id], quantity)


@transaction.atomic
def adjust_stock(variant_id, delta):
    if type(delta) is not int or delta == 0:
        raise AppError("invalid_stock", "Enter a nonzero whole-number adjustment.", 400)
    return _apply_delta(lock_stocks([variant_id])[variant_id], delta)
