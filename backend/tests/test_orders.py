from decimal import Decimal
from unittest.mock import patch

import pytest

from apps.cart.models import Cart, CartItem
from apps.cart.services import set_item
from apps.catalog.services import save_category, save_product, save_variant
from apps.inventory.models import Stock
from apps.orders.models import Order, OrderItem, OrderStatus
from apps.orders.services import cancel_order, checkout, transition_order
from common.errors import AppError

FULFILLMENT_SEQUENCE = {
    "PENDING": "CONFIRMED",
    "CONFIRMED": "SHIPPED",
    "SHIPPED": "DELIVERED",
}


def test_checkout_uses_current_price_and_keeps_snapshot(
    db, api, customer, variants, recipient
):
    first, _ = variants
    item_url = f"/api/v1/cart/items/{first.pk}/"
    assert api.put(item_url, {"quantity": 1}, format="json").json()["total"] == "25.00"
    cart_id = Cart.objects.get(user=customer).pk
    first.unit_price = Decimal("31.45")
    save_variant(first)
    order = api.post("/api/v1/orders/checkout/", recipient, format="json")
    assert order.status_code == 201
    order_data = order.json()
    assert order_data["total"] == "31.45"
    assert order_data["currency"] == "AZN"
    assert order_data["items"][0]["product_name"] == "Cotton shirt"
    assert order_data["items"][0]["unit_price"] == "31.45"
    assert Stock.objects.get(variant=first).quantity == 0
    assert Cart.objects.get(user=customer).pk == cart_id
    assert not CartItem.objects.exists()
    first.unit_price = Decimal("100.00")
    save_variant(first)
    assert api.get(f"/api/v1/orders/{order_data['id']}/").json() == order_data
    assert api.get("/api/v1/orders/").json()["results"] == [order_data]
    line = OrderItem.objects.get()
    line.unit_price = Decimal("0")
    with pytest.raises(TypeError):
        line.save()
    with pytest.raises(TypeError):
        OrderItem.objects.all().update(unit_price=0)


def test_unavailable_lines_and_late_failure_roll_back(
    db, api, customer, variants, recipient
):
    first, second = variants
    set_item(customer, first.pk, 1)
    set_item(customer, second.pk, 1)
    response = api.post("/api/v1/orders/checkout/", recipient, format="json")
    assert (
        response.status_code == 409 and response.json()["code"] == "insufficient_stock"
    )
    assert list(
        Stock.objects.order_by("variant_id").values_list("quantity", flat=True)
    ) == [1, 0]
    assert not Order.objects.exists()
    assert CartItem.objects.count() == 2
    api.delete(f"/api/v1/cart/items/{second.pk}/")

    def fail_after_allocation(cart):
        assert Stock.objects.get(variant=first).quantity == 0
        assert Order.objects.count() == OrderItem.objects.count() == 1
        cart.items.all().delete()
        raise RuntimeError("private controlled failure")

    with patch(
        "apps.orders.services.clear_locked_cart", side_effect=fail_after_allocation
    ):
        response = api.post("/api/v1/orders/checkout/", recipient, format="json")
    assert response.status_code == 500
    assert response.json() == {
        "code": "internal_error",
        "detail": "An unexpected error occurred.",
    }
    assert Stock.objects.get(variant=first).quantity == 1
    assert not Order.objects.exists() and not OrderItem.objects.exists()
    assert CartItem.objects.get().quantity == 1


def test_cart_validation_upsert_and_deactivation(db, api, variants, recipient):
    first, _ = variants
    path = f"/api/v1/cart/items/{first.pk}/"
    for invalid in (0, 100, 1.0, 2.5, True, "1"):
        assert api.put(path, {"quantity": invalid}, format="json").status_code == 400
    assert (
        api.put(path, {"quantity": 1, "unit_price": 0}, format="json").status_code
        == 400
    )
    assert (
        api.put(path, {"quantity": 2}, format="json").json()["items"][0]["available"]
        is False
    )
    cart = api.put(path, {"quantity": 1}, format="json").json()
    assert len(cart["items"]) == 1
    assert cart["items"][0]["available"] is True
    first.is_active = False
    save_variant(first)
    assert api.get("/api/v1/cart/").json()["items"][0]["available"] is False
    response = api.post("/api/v1/orders/checkout/", recipient, format="json")
    assert response.status_code == 409 and response.json()["code"] == "inactive_variant"
    assert api.put(path, {"quantity": 1}, format="json").status_code == 404
    for _ in range(2):
        assert api.delete(path).status_code == 204
    assert api.get("/api/v1/cart/").json()["total"] == "0.00"
    assert (
        api.post("/api/v1/orders/checkout/", recipient, format="json").json()["code"]
        == "empty_cart"
    )


def test_checkout_rejects_client_price_and_invalid_contact(db, api, recipient):
    endpoint = "/api/v1/orders/checkout/"
    for payload in (
        {**recipient, "total": "0.00"},
        {**recipient, "phone": "abcd01234"},
        {**recipient, "address": "  "},
    ):
        assert api.post(endpoint, payload, format="json").status_code == 400


def test_order_ownership_and_idempotent_cancellation(
    db, api, variants, customer, other_customer, recipient
):
    first, _ = variants
    set_item(customer, first.pk, 1)
    order = checkout(customer, recipient)
    path = f"/api/v1/orders/{order.pk}/"
    api.force_authenticate(other_customer)
    assert api.get(path).status_code == 404
    assert api.post(f"{path}cancel/", {}, format="json").status_code == 404
    assert api.get("/api/v1/orders/").json()["count"] == 0
    assert Stock.objects.get(variant=first).quantity == 0
    api.force_authenticate(customer)
    assert (
        api.post(f"{path}cancel/", {"status": "PENDING"}, format="json").status_code
        == 400
    )
    for _ in range(2):
        assert api.post(f"{path}cancel/").json()["status"] == "CANCELLED"
    assert Stock.objects.get(variant=first).quantity == 1


@pytest.mark.parametrize("source", OrderStatus.values)
@pytest.mark.parametrize("target", OrderStatus.values)
def test_transition_matrix(db, django_user_model, customer, recipient, source, target):
    staff = django_user_model.objects.create_superuser(username="fulfillment")
    order = Order.objects.create(
        user=customer, status=source, total=Decimal("0"), **recipient
    )
    if FULFILLMENT_SEQUENCE.get(source) == target:
        assert transition_order(staff, order.pk, target).status == target
    else:
        with pytest.raises(AppError) as outcome:
            transition_order(staff, order.pk, target)
        assert outcome.value.code == "invalid_transition"
        assert Order.objects.get(pk=order.pk).status == source


@pytest.mark.parametrize("source", OrderStatus.values)
@pytest.mark.parametrize("staff_mode", [False, True])
def test_cancellation_matrix(
    db, django_user_model, customer, variants, recipient, source, staff_mode
):
    first, _ = variants
    set_item(customer, first.pk, 1)
    order = checkout(customer, recipient)
    staff = django_user_model.objects.create_superuser(username="fulfillment")
    while order.status != source and source != OrderStatus.CANCELLED:
        order = transition_order(staff, order.pk, FULFILLMENT_SEQUENCE[order.status])
    if source == OrderStatus.CANCELLED:
        order = cancel_order(customer, order.pk)
    actor = staff if staff_mode else customer
    if source in {OrderStatus.PENDING, OrderStatus.CANCELLED} or (
        staff_mode and source == OrderStatus.CONFIRMED
    ):
        assert (
            cancel_order(actor, order.pk, customer_scope=not staff_mode).status
            == OrderStatus.CANCELLED
        )
        assert Stock.objects.get(variant=first).quantity == 1
    else:
        with pytest.raises(AppError) as outcome:
            cancel_order(actor, order.pk, customer_scope=not staff_mode)
        assert outcome.value.code == "invalid_cancellation"
        assert Order.objects.get(pk=order.pk).status == source
        assert Stock.objects.get(variant=first).quantity == 0


def test_nonstaff_and_unpermitted_staff_cannot_fulfill(
    db, django_user_model, customer, recipient
):
    staff = django_user_model.objects.create_user(username="staff", is_staff=True)
    order = Order.objects.create(user=customer, total=0, **recipient)
    for actor in (staff, customer):
        for operation in (
            lambda: transition_order(actor, order.pk, OrderStatus.CONFIRMED),
            lambda: cancel_order(actor, order.pk, customer_scope=False),
        ):
            with pytest.raises(AppError) as outcome:
                operation()
            assert outcome.value.status == 403


def test_cancellation_rolls_back_after_partial_restoration(
    db, customer, variants, recipient
):
    from apps.inventory.services import adjust_stock, restore_locked

    first, second = variants
    adjust_stock(second.pk, 1)
    for variant in variants:
        set_item(customer, variant.pk, 1)
    order = checkout(customer, recipient)

    def fail_after_first_line(stocks, quantities):
        restore_locked(stocks, {first.pk: quantities[first.pk]})
        assert Stock.objects.get(variant=first).quantity == 1
        raise RuntimeError("controlled failure")

    with patch(
        "apps.orders.services.restore_locked", side_effect=fail_after_first_line
    ):
        with pytest.raises(RuntimeError, match="controlled failure"):
            cancel_order(customer, order.pk)

    order.refresh_from_db()
    assert order.status == OrderStatus.PENDING
    assert list(
        Stock.objects.order_by("variant_id").values_list("quantity", flat=True)
    ) == [0, 0]
    assert cancel_order(customer, order.pk).status == OrderStatus.CANCELLED
    assert list(
        Stock.objects.order_by("variant_id").values_list("quantity", flat=True)
    ) == [1, 1]


@pytest.mark.parametrize(
    ("target_path", "save_target"),
    [
        pytest.param((), save_variant, id="variant"),
        pytest.param(("product",), save_product, id="product"),
        pytest.param(("product", "category"), save_category, id="category"),
    ],
)
def test_checkout_rejects_catalog_deactivated_after_cart_add(
    db, api, customer, variants, recipient, target_path, save_target
):
    variant, _ = variants
    added = api.put(f"/api/v1/cart/items/{variant.pk}/", {"quantity": 1}, format="json")
    assert added.status_code == 200
    assert added.json()["items"][0]["available"] is True
    cart = Cart.objects.get(user=customer)
    before = list(cart.items.values_list("pk", "variant_id", "quantity"))
    stock_before = dict(Stock.objects.values_list("variant_id", "quantity"))

    target = variant
    for attribute in target_path:
        target = getattr(target, attribute)
    target.is_active = False
    save_target(target)

    response = api.post("/api/v1/orders/checkout/", recipient, format="json")
    assert response.status_code == 409
    assert response.json()["code"] == "inactive_variant"
    assert dict(Stock.objects.values_list("variant_id", "quantity")) == stock_before
    assert Cart.objects.get(user=customer).pk == cart.pk
    assert list(cart.items.values_list("pk", "variant_id", "quantity")) == before
    assert not Order.objects.exists()
    assert not OrderItem.objects.exists()
