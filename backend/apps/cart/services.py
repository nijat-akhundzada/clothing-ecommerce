from django.db import transaction

from apps.catalog.services import get_variant
from common.errors import AppError

from .models import Cart, CartItem


def get_or_create_cart(user):
    cart, _ = Cart.objects.get_or_create(user=user)
    return cart


def lock_cart(user):
    return Cart.objects.select_for_update().get(user=user)


def read_locked_items(cart):
    return list(cart.items.order_by("variant_id").values_list("variant_id", "quantity"))


def clear_locked_cart(cart):
    cart.items.all().delete()


def read_cart(user):
    return list(
        CartItem.objects.filter(cart__user=user)
        .select_related("variant__product__category", "variant__stock")
        .order_by("variant_id")
    )


def set_item(user, variant_id, quantity):
    if type(quantity) is not int or not 1 <= quantity <= 99:
        raise AppError(
            "validation_error", "Quantity must be a whole number from 1 to 99.", 400
        )
    get_or_create_cart(user)
    with transaction.atomic():
        cart = lock_cart(user)
        variant = get_variant(variant_id)
        CartItem.objects.update_or_create(
            cart=cart, variant=variant, defaults={"quantity": quantity}
        )
        return read_cart(user)


def remove_item(user, variant_id):
    get_or_create_cart(user)
    with transaction.atomic():
        cart = lock_cart(user)
        cart.items.filter(variant_id=variant_id).delete()
