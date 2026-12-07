from uuid import uuid4

import pytest
from django.urls import reverse

from apps.cart.services import set_item
from apps.inventory.models import Stock
from apps.orders.models import Order, OrderStatus, PaymentMethod
from apps.orders.services import cancel_order, checkout, transition_order
from apps.payments.models import Payment, PaymentStatus
from common.errors import AppError

pytestmark = pytest.mark.django_db


@pytest.fixture
def staff(django_user_model):
    return django_user_model.objects.create_superuser(username="fulfillment")


@pytest.fixture
def historical_order(customer, variants, recipient):
    def create(status):
        variant = variants[0]
        set_item(customer, variant.pk, 1)
        order = checkout(customer, recipient)
        # Model the persisted online order as it exists on an upgraded database.
        Order.objects.filter(pk=order.pk).update(
            payment_method=PaymentMethod.UNITED_PAYMENT, checkout_key=uuid4()
        )
        if status is not None:
            Payment.objects.create(
                order=order,
                amount=order.total,
                provider_units=int(order.total),
                transaction_id=123,
                status=status,
                checkout_url="https://gateway.example.test/old-session",
            )
        return order

    return create


@pytest.mark.parametrize(
    "status",
    [
        None,
        PaymentStatus.NEW,
        PaymentStatus.STARTING,
        PaymentStatus.PENDING,
        PaymentStatus.UNKNOWN,
        PaymentStatus.DECLINED,
        PaymentStatus.CANCELLED,
        PaymentStatus.FAILED,
    ],
)
def test_historical_order_without_approval_keeps_allocated_stock(
    api, historical_order, staff, variants, status
):
    order = historical_order(status)
    payments_before = list(Payment.objects.filter(order=order).values())
    url = f"/api/v1/orders/{order.pk}/"
    detail = api.get(url).json()
    assert detail["payment_status"] == status
    assert "checkout_url" not in detail
    assert api.post(f"{url}cancel/", {}, format="json").status_code == 409
    with pytest.raises(AppError) as cancellation:
        cancel_order(staff, order.pk, customer_scope=False)
    assert cancellation.value.code == "payment_cancellation_blocked"
    with pytest.raises(AppError) as fulfillment:
        transition_order(staff, order.pk, OrderStatus.CONFIRMED)
    assert fulfillment.value.code == "payment_required"
    order.refresh_from_db()
    assert order.status == OrderStatus.PENDING
    assert Stock.objects.get(variant=variants[0]).quantity == 0
    assert list(Payment.objects.filter(order=order).values()) == payments_before


def test_approved_historical_order_fulfills_without_changing_payment_or_stock(
    historical_order, staff, variants
):
    order = historical_order(PaymentStatus.APPROVED)
    payment_before = Payment.objects.values().get(order=order)
    transition_order(staff, order.pk, OrderStatus.CONFIRMED)
    with pytest.raises(AppError) as cancellation:
        cancel_order(staff, order.pk, customer_scope=False)
    assert cancellation.value.code == "payment_cancellation_blocked"
    transition_order(staff, order.pk, OrderStatus.SHIPPED)
    transition_order(staff, order.pk, OrderStatus.DELIVERED)
    order.refresh_from_db()
    assert order.status == OrderStatus.DELIVERED
    assert Stock.objects.get(variant=variants[0]).quantity == 0
    assert Payment.objects.values().get(order=order) == payment_before


def test_legacy_payment_admin_is_read_only(client, staff, historical_order):
    order = historical_order(PaymentStatus.APPROVED)
    payment = Payment.objects.get(order=order)
    client.force_login(staff)
    url = reverse("admin:payments_payment_change", args=[payment.pk])
    response = client.get(url)
    assert response.status_code == 200
    assert payment.checkout_url.encode() not in response.content
    assert client.post(url, {"status": PaymentStatus.CANCELLED}).status_code == 403
    payment.refresh_from_db()
    assert payment.status == PaymentStatus.APPROVED


def test_checkout_is_offline_only_and_payment_routes_are_removed(
    api, customer, variants, recipient
):
    variant = variants[0]
    set_item(customer, variant.pk, 1)
    url = "/api/v1/orders/checkout/"
    obsolete_fields = {
        "payment_method": PaymentMethod.UNITED_PAYMENT,
        "checkout_key": str(uuid4()),
    }
    assert (
        api.post(url, {**recipient, **obsolete_fields}, format="json").status_code
        == 400
    )
    assert not Order.objects.exists()
    assert Stock.objects.get(variant=variant).quantity == 1
    assert api.get("/api/v1/cart/").json()["items"][0]["quantity"] == 1

    result = api.post(url, recipient, format="json")
    assert result.status_code == 201
    assert result.json()["status"] == OrderStatus.PENDING
    assert result.json()["payment_method"] == PaymentMethod.OFFLINE
    assert result.json()["payment_status"] is None
    assert not Payment.objects.exists()
    assert Stock.objects.get(variant=variant).quantity == 0
    assert api.get("/api/v1/cart/").json()["items"] == []

    order_url = f"/api/v1/orders/{result.json()['id']}/payment/"
    assert api.get("/api/v1/payments/options/").status_code == 404
    assert api.get(order_url).status_code == 404
    for suffix in ("", "poll/", "return/", "verify/"):
        assert api.post(f"{order_url}{suffix}", {}, format="json").status_code == 404
