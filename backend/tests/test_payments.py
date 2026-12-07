import json
from decimal import Decimal
from unittest.mock import Mock, patch
from uuid import uuid4

import pytest
from django.db import connection
from test_concurrency import race

from apps.cart.models import CartItem
from apps.cart.services import set_item
from apps.inventory.models import Stock
from apps.orders.models import Order, OrderStatus
from apps.orders.services import cancel_order, checkout, transition_order
from apps.payments.configuration import ProviderConfig
from apps.payments.models import Payment, PaymentStatus
from apps.payments.provider import ProviderError, UnitedPayment, provider_amount
from apps.payments.services import reconcile_payment, start_payment
from common.errors import AppError


@pytest.fixture
def provider_config(settings):
    config = ProviderConfig(
        "https://provider.example/api",
        "merchant@example.test",
        "test-only-placeholder",
        100,
        "AZN",
        "https://shop.example",
        frozenset({"https://checkout.example"}),
        4.0,
    )
    settings.UNITED_PAYMENT = config
    return config


def online_order(customer, variants, recipient, key=None):
    set_item(customer, variants[0].pk, 1)
    return checkout(
        customer,
        recipient,
        payment_method="united_payment",
        checkout_key=key or uuid4(),
    )


def provider_status(payment, **changes):
    return {
        "clientOrderId": str(payment.merchant_id),
        "transactionId": 9075,
        "amount": payment.provider_units,
        "currency": "AZN",
        "transactionType": "purchase",
        "status": "APPROVED",
        "isSuccess": True,
        "isReversed": False,
        "errorCode": "00",
        **changes,
    }


def test_disabled_payment_preserves_cart_and_offline_flow(
    db, settings, api, variants, recipient
):
    settings.UNITED_PAYMENT = None
    assert api.get("/api/v1/payments/options/").json() == {
        "united_payment_enabled": False
    }
    variant = variants[0]
    assert (
        api.put(
            f"/api/v1/cart/items/{variant.pk}/", {"quantity": 1}, format="json"
        ).status_code
        == 200
    )
    with patch.object(UnitedPayment, "_post") as post:
        response = api.post(
            "/api/v1/orders/checkout/",
            {
                **recipient,
                "payment_method": "united_payment",
                "checkout_key": str(uuid4()),
            },
            format="json",
        )
        assert response.status_code == 503
        assert response.json()["code"] == "payment_disabled"
        assert not Order.objects.exists() and not Payment.objects.exists()
        assert CartItem.objects.get().quantity == 1
        assert Stock.objects.get(variant=variant).quantity == 1
        response = api.post("/api/v1/orders/checkout/", recipient, format="json")
        assert response.status_code == 201
        assert response.json()["payment_method"] == "offline"
        post.assert_not_called()


def test_provider_amount_requires_exact_integer_units():
    assert provider_amount(Decimal("19.99"), 100) == 1999
    assert provider_amount(Decimal("19.00"), 1) == 19
    for value in ("19.99", "0", "-1", "NaN", "9223372036854775808"):
        with pytest.raises(ValueError):
            provider_amount(Decimal(value), 1)


def test_http_checkout_and_verification_flow(
    db, provider_config, api, customer, variants, recipient
):
    order = online_order(customer, variants, recipient)
    payment = order.payment
    replies = [
        {"token": "mock-token"},
        {
            "clientOrderId": str(payment.merchant_id),
            "transactionId": 9075,
            "url": "https://checkout.example/session",
            "status": "CREATED",
            "transactionType": "purchase",
        },
        {"token": "mock-token"},
        provider_status(payment),
    ]
    http = Mock()

    def next_response():
        response = Mock(status=200)
        response.read.return_value = json.dumps(replies.pop(0)).encode()
        return response

    http.getresponse.side_effect = next_response
    path = f"/api/v1/orders/{order.pk}/payment/"
    with patch(
        "apps.payments.provider.HTTPSConnection", return_value=http
    ) as connection_factory:
        assert api.get(path).json()["status"] == "NEW"
        started = api.post(path).json()
        assert started["status"] == "PENDING"
        assert started["checkout_url"] == "https://checkout.example/session"
        assert api.post(path).json() == started
        assert api.get(path).json()["status"] == "PENDING"
        verified = api.post(f"{path}verify/").json()
        assert verified["status"] == "APPROVED"
        assert verified["checkout_url"] is None
        assert api.post(f"{path}verify/").json() == verified
    assert http.request.call_count == 4
    auth, create, _, verify = [item.args for item in http.request.call_args_list]
    assert auth[:2] == ("POST", "/api/auth/")
    assert json.loads(auth[2]) == {
        "email": provider_config.email,
        "password": provider_config.password,
    }
    assert create[:2] == ("POST", "/api/transactions/checkout")
    assert create[3]["x-auth-token"] == "mock-token"
    assert json.loads(create[2]) == {
        "clientOrderId": str(payment.merchant_id),
        "amount": 2500,
        "language": "EN",
        "successUrl": f"https://shop.example/payments/{order.pk}/success",
        "cancelUrl": f"https://shop.example/payments/{order.pk}/cancel",
        "declineUrl": f"https://shop.example/payments/{order.pk}/failure",
    }
    assert verify[:2] == (
        "POST",
        "/api/transactions/transaction-status-by-order-id-detailed",
    )
    assert verify[3]["x-auth-token"] == "mock-token"
    assert json.loads(verify[2]) == {"clientOrderId": str(payment.merchant_id)}
    connection_factory.assert_called_with("provider.example", None, timeout=4)
    assert api.get(f"/api/v1/orders/{order.pk}/").json()["payment_status"] == "APPROVED"
    assert Stock.objects.get(variant=variants[0]).quantity == 0


@pytest.mark.parametrize(
    "changes",
    [
        {"transactionId": 9076},
        {"transactionId": 0},
        {"clientOrderId": "wrong"},
        {"amount": "2499"},
        {"currency": "USD"},
        {"currency": ""},
        {"transactionType": "refund"},
        {"status": "UNKNOWN"},
        {"errorCode": "42"},
        {"isReversed": True},
        {"refundAmount": "sNaN"},
    ],
)
def test_mismatched_verification_stays_unresolved(
    db, provider_config, customer, variants, recipient, changes
):
    order = online_order(customer, variants, recipient)
    with patch.object(
        UnitedPayment,
        "checkout",
        return_value=(9075, "https://checkout.example/session"),
    ):
        start_payment(customer, order.pk)
    with patch.object(
        UnitedPayment,
        "_post",
        side_effect=[
            {"token": "mock-token"},
            provider_status(order.payment, **changes),
        ],
    ):
        payment = reconcile_payment(order.pk, user=customer)
    assert payment.status == PaymentStatus.PENDING
    assert payment.transaction_id == 9075
    order.refresh_from_db()
    assert order.status == OrderStatus.PENDING
    assert Stock.objects.get(variant=variants[0]).quantity == 0


@pytest.mark.parametrize(
    ("status", "expected"),
    [
        ("DECLINED", PaymentStatus.DECLINED),
        ("CANCELED", PaymentStatus.CANCELLED),
        ("FAILED", PaymentStatus.FAILED),
    ],
)
def test_verified_failure_restores_inventory_once(
    db, provider_config, customer, variants, recipient, status, expected
):
    order = online_order(customer, variants, recipient)
    with (
        patch.object(UnitedPayment, "checkout", side_effect=ProviderError),
        patch.object(
            UnitedPayment,
            "_post",
            side_effect=[
                {"token": "mock-token"},
                provider_status(order.payment, status=status, isSuccess=False),
            ],
        ) as post,
    ):
        assert start_payment(customer, order.pk).status == PaymentStatus.UNKNOWN
        assert start_payment(customer, order.pk).status == PaymentStatus.UNKNOWN
        assert reconcile_payment(order.pk, user=customer).status == expected
        assert reconcile_payment(order.pk, user=customer).status == expected
        assert post.call_count == 2
    assert cancel_order(customer, order.pk).status == OrderStatus.CANCELLED
    assert Stock.objects.get(variant=variants[0]).quantity == 1


def test_payment_ownership_idempotency_and_fulfillment_guard(
    db,
    provider_config,
    api,
    customer,
    other_customer,
    variants,
    recipient,
    django_user_model,
):
    key = uuid4()
    order = online_order(customer, variants, recipient, key)
    assert (
        checkout(
            customer, recipient, payment_method="united_payment", checkout_key=key
        ).pk
        == order.pk
    )
    with pytest.raises(AppError) as conflict:
        checkout(
            customer,
            {**recipient, "address": "Another address"},
            payment_method="united_payment",
            checkout_key=key,
        )
    assert conflict.value.code == "checkout_key_conflict"
    assert Payment.objects.count() == 1
    api.force_authenticate(other_customer)
    path = f"/api/v1/orders/{order.pk}/payment/"
    assert (
        api.get(path).status_code
        == api.post(path).status_code
        == api.post(f"{path}verify/").status_code
        == 404
    )
    staff = django_user_model.objects.create_superuser(username="fulfillment")
    with pytest.raises(AppError) as unpaid:
        transition_order(staff, order.pk, OrderStatus.CONFIRMED)
    assert unpaid.value.code == "payment_required"
    with patch.object(
        UnitedPayment,
        "checkout",
        return_value=(9075, "https://checkout.example/session"),
    ):
        start_payment(customer, order.pk)
    with patch.object(
        UnitedPayment, "status", return_value=(9075, PaymentStatus.APPROVED, "APPROVED")
    ):
        assert reconcile_payment(order.pk).status == PaymentStatus.APPROVED
    with pytest.raises(AppError) as paid:
        cancel_order(customer, order.pk)
    assert paid.value.code == "invalid_cancellation"
    order.refresh_from_db()
    assert order.status == OrderStatus.CONFIRMED
    assert (
        transition_order(staff, order.pk, OrderStatus.SHIPPED).status
        == OrderStatus.SHIPPED
    )


@pytest.mark.django_db(transaction=True)
def test_concurrent_online_checkout_and_payment_start(
    provider_config, customer, variants, recipient
):
    key = uuid4()
    set_item(customer, variants[0].pk, 1)
    orders = race(
        lambda: checkout(
            customer, recipient, payment_method="united_payment", checkout_key=key
        ),
        lambda: checkout(
            customer, recipient, payment_method="united_payment", checkout_key=key
        ),
    )
    order = Order.objects.get()
    assert [item.pk for item in orders] == [order.pk, order.pk]
    assert Payment.objects.get().order_id == order.pk

    def provider_checkout(payment):
        assert connection.get_autocommit()
        return 9075, "https://checkout.example/session"

    with patch.object(UnitedPayment, "checkout", side_effect=provider_checkout) as send:
        repeated = race(
            lambda: start_payment(customer, order.pk),
            lambda: start_payment(customer, order.pk),
        )
    send.assert_called_once()
    assert all(
        payment.status in (PaymentStatus.STARTING, PaymentStatus.PENDING)
        for payment in repeated
    )
    assert Payment.objects.get(order=order).status == PaymentStatus.PENDING
    assert Stock.objects.get(variant=variants[0]).quantity == 0


@pytest.mark.django_db(transaction=True)
def test_online_payment_start_races_cancellation(
    provider_config, customer, variants, recipient
):
    order = online_order(customer, variants, recipient)
    with patch.object(
        UnitedPayment,
        "checkout",
        return_value=(9075, "https://checkout.example/session"),
    ) as send:
        outcomes = race(
            lambda: start_payment(customer, order.pk),
            lambda: cancel_order(customer, order.pk),
        )
    order.refresh_from_db()
    payment = Payment.objects.get(order=order)
    if order.status == OrderStatus.CANCELLED:
        send.assert_not_called()
        assert payment.status == PaymentStatus.CANCELLED
        assert Stock.objects.get(variant=variants[0]).quantity == 1
    else:
        send.assert_called_once()
        assert order.status == OrderStatus.PENDING
        assert payment.status == PaymentStatus.PENDING
        assert "payment_cancellation_blocked" in outcomes
        assert Stock.objects.get(variant=variants[0]).quantity == 0


@pytest.mark.django_db(transaction=True)
def test_payment_verification_races_manual_cancellation(
    provider_config, customer, variants, recipient
):
    order = online_order(customer, variants, recipient)
    with patch.object(
        UnitedPayment,
        "checkout",
        return_value=(9075, "https://checkout.example/session"),
    ):
        start_payment(customer, order.pk)

    def status(payment):
        assert connection.get_autocommit()
        return 9075, PaymentStatus.APPROVED, "APPROVED"

    with patch.object(UnitedPayment, "status", side_effect=status):
        outcomes = race(
            lambda: reconcile_payment(order.pk),
            lambda: cancel_order(customer, order.pk),
        )
    assert any(
        code in outcomes
        for code in ("payment_cancellation_blocked", "invalid_cancellation")
    )
    assert Payment.objects.get(order=order).status == PaymentStatus.APPROVED
    order.refresh_from_db()
    assert order.status == OrderStatus.CONFIRMED
    assert Stock.objects.get(variant=variants[0]).quantity == 0


@pytest.mark.parametrize(
    "hosted_url",
    [
        "https://checkout.example.evil.test/redirect",
        "http://checkout.example/pay",
        "https://checkout.example@elsewhere.example/pay",
    ],
)
def test_checkout_rejects_hosted_url_outside_allowlist(
    db, provider_config, customer, variants, recipient, hosted_url
):
    order = online_order(customer, variants, recipient)
    reply = {
        "clientOrderId": str(order.payment.merchant_id),
        "transactionId": 42,
        "transactionType": "purchase",
        "url": hosted_url,
        "status": "CREATED",
    }
    with patch.object(
        UnitedPayment, "_post", side_effect=[{"token": "mock-token"}, reply]
    ):
        payment = start_payment(customer, order.pk)
    assert payment.status == PaymentStatus.UNKNOWN
    assert not payment.checkout_url
    assert Stock.objects.get(variant=variants[0]).quantity == 0


def test_unsigned_return_payload_cannot_mark_paid(
    db, provider_config, customer, variants, recipient, api
):
    order = online_order(customer, variants, recipient)
    with patch.object(
        UnitedPayment,
        "checkout",
        return_value=(9075, "https://checkout.example/session"),
    ):
        start_payment(customer, order.pk)
    with patch.object(UnitedPayment, "status", side_effect=ProviderError):
        response = api.post(
            f"/api/v1/orders/{order.pk}/payment/verify/?status=APPROVED",
            {
                "status": "APPROVED",
                "transactionId": 9075,
            },
            format="json",
        )
    assert response.status_code == 200
    assert response.json()["status"] == "PENDING"


def test_reconciliation_admin_action_requires_permission(
    db,
    provider_config,
    client,
    django_user_model,
    customer,
    variants,
    recipient,
):
    from django.contrib.auth.models import Permission
    from django.urls import reverse

    order = online_order(customer, variants, recipient)
    with patch.object(
        UnitedPayment,
        "checkout",
        return_value=(9075, "https://checkout.example/session"),
    ):
        start_payment(customer, order.pk)
    staff = django_user_model.objects.create_user(username="finance", is_staff=True)
    staff.user_permissions.add(
        Permission.objects.get(
            content_type__app_label="payments", codename="view_payment"
        )
    )
    client.force_login(staff)
    path = reverse("admin:payments_payment_changelist")
    form = {"action": "reconcile", "_selected_action": order.payment.pk}
    with patch.object(
        UnitedPayment, "status", return_value=(9075, PaymentStatus.APPROVED, "APPROVED")
    ) as verify:
        client.post(path, form)
        verify.assert_not_called()
        staff.user_permissions.add(
            Permission.objects.get(
                content_type__app_label="payments", codename="reconcile_payment"
            )
        )
        assert client.post(path, form).status_code == 302
        verify.assert_called_once()
    assert Payment.objects.get(order=order).status == PaymentStatus.APPROVED
    change = reverse("admin:payments_payment_change", args=[order.payment.pk])
    assert client.post(change, {"status": "FAILED"}).status_code == 403


def test_reusing_online_checkout_key_with_offline_method_conflicts(
    db, provider_config, api, customer, variants, recipient, settings
):
    key = uuid4()
    order = online_order(customer, variants, recipient, key)
    set_item(customer, variants[0].pk, 2)
    settings.UNITED_PAYMENT = None
    path = "/api/v1/orders/checkout/"

    for method in ({}, {"payment_method": "offline"}):
        response = api.post(
            path, {**recipient, **method, "checkout_key": str(key)}, format="json"
        )
        assert response.status_code == 409
        assert response.json()["code"] == "checkout_key_conflict"
    replay = api.post(
        path,
        {
            **recipient,
            "payment_method": "united_payment",
            "checkout_key": str(key),
        },
        format="json",
    )
    assert replay.status_code == 201
    assert replay.json()["id"] == order.pk
    assert (
        api.post(
            path, {**recipient, "checkout_key": str(uuid4())}, format="json"
        ).status_code
        == 400
    )
    assert Order.objects.count() == Payment.objects.count() == 1
    assert CartItem.objects.get().quantity == 2
    assert Stock.objects.get(variant=variants[0]).quantity == 0


def test_authentication_failure_reopens_only_unsent_checkout(
    db, provider_config, api, customer, variants, recipient
):
    order = online_order(customer, variants, recipient)
    payment = order.payment
    path = f"/api/v1/orders/{order.pk}/payment/"
    with patch.object(UnitedPayment, "_post", side_effect=ProviderError) as post:
        response = api.post(path)
        assert response.status_code == 503
        assert response.json()["code"] == "payment_provider_unavailable"
        post.assert_called_once_with(
            "/auth/",
            {
                "email": provider_config.email,
                "password": provider_config.password,
            },
        )
    payment.refresh_from_db()
    assert payment.status == PaymentStatus.NEW
    assert not payment.transaction_id and not payment.checkout_url
    assert Stock.objects.get(variant=variants[0]).quantity == 0

    reply = {
        **provider_status(payment, status="CREATED"),
        "url": "https://checkout.example/session",
    }
    with patch.object(
        UnitedPayment, "_post", side_effect=[{"token": "mock-token"}, reply]
    ) as post:
        assert api.post(path).json()["status"] == "PENDING"
        assert api.post(path).json()["status"] == "PENDING"
        assert post.call_count == 2


@pytest.mark.django_db(transaction=True)
def test_interrupted_checkout_recovers_by_verification_without_resending(
    provider_config, customer, variants, recipient
):
    order = online_order(customer, variants, recipient)

    class WorkerInterrupted(BaseException):
        pass

    with patch.object(UnitedPayment, "checkout", side_effect=WorkerInterrupted) as send:
        with pytest.raises(WorkerInterrupted):
            start_payment(customer, order.pk)
        assert start_payment(customer, order.pk).status == PaymentStatus.STARTING
        with patch.object(UnitedPayment, "status", side_effect=ProviderError):
            assert (
                reconcile_payment(order.pk, user=customer).status
                == PaymentStatus.STARTING
            )
        assert Stock.objects.get(variant=variants[0]).quantity == 0

        with patch.object(
            UnitedPayment,
            "status",
            return_value=(9075, PaymentStatus.APPROVED, "APPROVED"),
        ):
            assert (
                reconcile_payment(order.pk, user=customer).status
                == PaymentStatus.APPROVED
            )
        assert start_payment(customer, order.pk).status == PaymentStatus.APPROVED
        send.assert_called_once()
    assert Payment.objects.get(order=order).transaction_id == 9075
    assert Stock.objects.get(variant=variants[0]).quantity == 0


@pytest.mark.django_db(transaction=True)
def test_concurrent_decline_reconciliation_restores_stock_once(
    provider_config, customer, variants, recipient
):
    from threading import Barrier

    order = online_order(customer, variants, recipient)
    with patch.object(UnitedPayment, "checkout", side_effect=ProviderError) as send:
        assert start_payment(customer, order.pk).status == PaymentStatus.UNKNOWN
        both_read_status = Barrier(2)

        def declined(payment):
            assert connection.get_autocommit()
            both_read_status.wait(timeout=5)
            return 9075, PaymentStatus.DECLINED, "DECLINED"

        with patch.object(UnitedPayment, "status", side_effect=declined):
            outcomes = race(
                lambda: reconcile_payment(order.pk, user=customer),
                lambda: reconcile_payment(order.pk, user=customer),
            )
        assert [payment.status for payment in outcomes] == [PaymentStatus.DECLINED] * 2
        assert start_payment(customer, order.pk).status == PaymentStatus.DECLINED
        send.assert_called_once()
    assert Order.objects.get(pk=order.pk).status == OrderStatus.CANCELLED
    assert Payment.objects.count() == 1
    assert Stock.objects.get(variant=variants[0]).quantity == 1


def test_payment_return_requires_owner_to_authenticate_again(
    db, provider_config, customer, other_customer, variants, recipient
):
    from rest_framework.test import APIClient

    order = online_order(customer, variants, recipient)
    password = "test-only-recovery-password"
    for user in (customer, other_customer):
        user.set_password(password)
        user.save(update_fields=["password"])
    with patch.object(
        UnitedPayment,
        "checkout",
        return_value=(9075, "https://checkout.example/session"),
    ):
        start_payment(customer, order.pk)
    path = f"/api/v1/orders/{order.pk}/payment/verify/"
    browser = APIClient()
    with patch.object(
        UnitedPayment, "status", return_value=(9075, PaymentStatus.APPROVED, "APPROVED")
    ) as verify:
        assert browser.post(path).status_code == 401
        token_url = "/api/v1/auth/token/"
        for user, expected_status in ((other_customer, 404), (customer, 200)):
            token = browser.post(
                token_url,
                {"username": user.username, "password": password},
                format="json",
            ).json()["access"]
            browser.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")
            assert browser.post(path).status_code == expected_status
        verify.assert_called_once()
    assert Payment.objects.get(order=order).status == PaymentStatus.APPROVED


def encode_browser_return(payment, **changes):
    from base64 import urlsafe_b64encode

    payload = {
        "OrderId": str(payment.merchant_id),
        "Transaction": 9075,
        "Status": "APPROVED",
        "BankTransaction": "test-bank-ref",
        "CardMask": "000000******0000",
        "CardUID": "test-card-ref",
        "BankSessionId": "test-session",
        "BankOrderId": "test-bank-order",
        **changes,
    }
    return urlsafe_b64encode(json.dumps(payload).encode()).decode().rstrip("=")


def test_browser_return_requires_owner_and_uses_provider_status(
    db, provider_config, api, customer, other_customer, variants, recipient
):
    from rest_framework.test import APIClient

    order = online_order(customer, variants, recipient)
    with patch.object(
        UnitedPayment,
        "checkout",
        return_value=(9075, "https://checkout.example/session"),
    ):
        start_payment(customer, order.pk)
    path = f"/api/v1/orders/{order.pk}/payment/return/"
    body = {"up": encode_browser_return(order.payment)}
    with patch.object(
        UnitedPayment, "status", return_value=(9075, PaymentStatus.DECLINED, "DECLINED")
    ) as verify:
        assert APIClient().post(path, body, format="json").status_code == 401
        api.force_authenticate(other_customer)
        assert api.post(path, body, format="json").status_code == 404
        verify.assert_not_called()
        api.force_authenticate(customer)
        for _ in range(2):
            response = api.post(path, body, format="json")
            assert response.status_code == 200
            assert response.json()["status"] == "DECLINED"
            assert set(response.json()) == {
                "order_id",
                "order_status",
                "status",
                "amount",
                "currency",
                "checkout_url",
                "transaction_reference",
            }
        verify.assert_called_once()
    order.refresh_from_db()
    assert order.status == OrderStatus.CANCELLED
    assert Stock.objects.get(variant=variants[0]).quantity == 1
    assert Payment.objects.get(order=order).provider_status == "DECLINED"


@pytest.mark.parametrize(
    ("changes", "status"),
    [
        ({"OrderId": "not-a-uuid"}, 400),
        ({"OrderId": "e7ed2455-b2e7-4c68-babe-8a68a6041ddc"}, 409),
        ({"Transaction": True}, 400),
        ({"Transaction": -1}, 400),
        ({"Transaction": 9076}, 409),
        ({"Transaction": 2**63}, 400),
        ({"Status": ""}, 400),
        ({"CardUID": {"invalid": True}}, 400),
    ],
)
def test_browser_return_rejects_invalid_or_mismatching_fields(
    db, provider_config, api, customer, variants, recipient, changes, status
):
    order = online_order(customer, variants, recipient)
    with patch.object(
        UnitedPayment,
        "checkout",
        return_value=(9075, "https://checkout.example/session"),
    ):
        start_payment(customer, order.pk)
    with patch.object(UnitedPayment, "status") as verify:
        response = api.post(
            f"/api/v1/orders/{order.pk}/payment/return/",
            {
                "up": encode_browser_return(order.payment, **changes),
            },
            format="json",
        )
        assert response.status_code == status
        verify.assert_not_called()
    assert Payment.objects.get(order=order).status == PaymentStatus.PENDING
    assert Stock.objects.get(variant=variants[0]).quantity == 0


def test_browser_return_uses_verified_id_after_interrupted_creation(
    db, provider_config, api, customer, variants, recipient
):
    order = online_order(customer, variants, recipient)
    with patch.object(UnitedPayment, "checkout", side_effect=ProviderError):
        start_payment(customer, order.pk)
    path = f"/api/v1/orders/{order.pk}/payment/return/"
    with patch.object(
        UnitedPayment, "status", return_value=(9075, PaymentStatus.APPROVED, "APPROVED")
    ):
        response = api.post(
            path,
            {"up": encode_browser_return(order.payment, Transaction=9076)},
            format="json",
        )
        assert response.status_code == 409
        assert Payment.objects.get(order=order).transaction_id is None
        response = api.post(
            path,
            {"up": encode_browser_return(order.payment, Status="FAILED")},
            format="json",
        )
        assert response.status_code == 200
        assert response.json()["status"] == "APPROVED"
    assert Payment.objects.get(order=order).transaction_id == 9075
    assert Stock.objects.get(variant=variants[0]).quantity == 0


def test_return_decoder_rejects_bad_encoding_and_duplicate_keys():
    from base64 import b64encode

    from apps.payments.returns import MAX_ENCODED_RETURN, decode_return

    for invalid in (
        "%%%%",
        "a" * (MAX_ENCODED_RETURN + 1),
        b64encode(b"\xff").decode(),
        b64encode(b'{"OrderId":null,"OrderId":null}').decode(),
        b64encode(b"[]").decode(),
    ):
        with pytest.raises(AppError) as error:
            decode_return(invalid)
        assert error.value.code == "invalid_payment_return"
    order_id = uuid4()
    valid = json.dumps(
        {
            "OrderId": str(order_id),
            "Transaction": "9075",
            "Status": "APPROVED",
            "Extra": ">?>?",
        }
    )
    payload = b64encode(valid.encode()).decode()
    assert decode_return(payload.replace("+", " ")) == (order_id, 9075)


@pytest.mark.parametrize(
    ("debug", "opt_in", "base", "return_origin", "allowed"),
    [
        (
            True,
            "true",
            "https://test-vpos.unitedpayment.az/api",
            "http://localhost:3000",
            True,
        ),
        (
            True,
            "true",
            "https://test-vpos.unitedpayment.az/api",
            "http://127.0.0.1:3000",
            True,
        ),
        (
            True,
            "true",
            "https://test-vpos.unitedpayment.az/api",
            "http://[::1]:3000",
            True,
        ),
        (
            False,
            "true",
            "https://test-vpos.unitedpayment.az/api",
            "http://localhost:3000",
            False,
        ),
        (
            True,
            "false",
            "https://test-vpos.unitedpayment.az/api",
            "http://localhost:3000",
            False,
        ),
        (
            True,
            "true",
            "https://vpos.unitedpayment.az/api",
            "http://localhost:3000",
            False,
        ),
        (
            True,
            "true",
            "https://test-vpos.unitedpayment.az/api",
            "http://localhost.example:3000",
            False,
        ),
        (
            True,
            "true",
            "https://test-vpos.unitedpayment.az/api",
            "http://localhost:3000/other",
            False,
        ),
        (
            False,
            "false",
            "https://vpos.unitedpayment.az/api",
            "https://shop.example",
            True,
        ),
        (
            True,
            "false",
            "https://test-vpos.unitedpayment.az/api",
            "https://localhost:3000",
            True,
        ),
    ],
)
def test_loopback_http_requires_explicit_debug_sandbox_opt_in(
    monkeypatch, debug, opt_in, base, return_origin, allowed
):
    from django.core.exceptions import ImproperlyConfigured

    from apps.payments.configuration import load_provider_config

    config = {
        "ENABLED": "true",
        "EMAIL": "merchant@example.test",
        "PASSWORD": "placeholder",
        "AMOUNT_MULTIPLIER": "100",
        "HOSTED_ORIGINS": "https://checkout.example",
        "BASE_URL": base,
        "ALLOW_LOOPBACK_HTTP": opt_in,
        "RETURN_ORIGIN": return_origin,
    }
    for key, value in config.items():
        monkeypatch.setenv(f"UNITED_PAYMENT_{key}", value)
    if allowed:
        assert load_provider_config(debug=debug).return_origin == return_origin
    else:
        with pytest.raises(ImproperlyConfigured):
            load_provider_config(debug=debug)


def test_browser_return_cannot_bind_a_transaction_to_an_unstarted_payment(
    db, provider_config, api, customer, variants, recipient
):
    order = online_order(customer, variants, recipient)
    with patch.object(UnitedPayment, "status") as verify:
        response = api.post(
            f"/api/v1/orders/{order.pk}/payment/return/",
            {"up": encode_browser_return(order.payment)},
            format="json",
        )
        assert response.status_code == 409
        verify.assert_not_called()
    payment = Payment.objects.get(order=order)
    assert payment.status == PaymentStatus.NEW
    assert payment.transaction_id is None


def test_sandbox_pending_shape_recovers_missing_transaction_without_resending(
    db, provider_config, settings, customer, variants, recipient
):
    from dataclasses import replace

    from apps.catalog.services import save_variant

    settings.UNITED_PAYMENT = replace(provider_config, multiplier=1)
    variant = variants[0]
    variant.unit_price = Decimal("28.00")
    save_variant(variant)
    order = online_order(customer, variants, recipient)
    payment = order.payment

    with patch.object(UnitedPayment, "checkout", side_effect=ProviderError) as send:
        assert start_payment(customer, order.pk).status == PaymentStatus.UNKNOWN
        assert start_payment(customer, order.pk).transaction_id is None
        send.assert_called_once()

    detail = {
        "status": "Pending",
        "isReversed": False,
        "refundAmount": 0.0,
        "isSuccess": False,
        "transactionId": 120224,
        "clientOrderId": str(payment.merchant_id),
        "amount": 28.0,
        "transactionType": "Purchase",
        "bankName": "Kapital Bank",
    }
    http = Mock()
    auth = Mock(status=200)
    auth.read.return_value = b'{"token":"mock-token"}'
    status = Mock(status=200)
    status.read.return_value = json.dumps(detail).encode()
    http.getresponse.side_effect = [auth, status]

    with (
        patch("apps.payments.provider.HTTPSConnection", return_value=http),
        patch.object(UnitedPayment, "checkout") as send,
    ):
        recovered = reconcile_payment(order.pk, user=customer)
        assert start_payment(customer, order.pk).pk == payment.pk
        send.assert_not_called()
    assert [call.args[1] for call in http.request.call_args_list] == [
        "/api/auth/",
        "/api/transactions/transaction-status-by-order-id-detailed",
    ]
    assert json.loads(http.request.call_args.args[2]) == {
        "clientOrderId": str(payment.merchant_id)
    }
    assert recovered.status == PaymentStatus.PENDING
    payment.refresh_from_db()
    order.refresh_from_db()
    assert payment.transaction_id == 120224
    assert not payment.checkout_url
    assert order.status == OrderStatus.PENDING
    assert Stock.objects.get(variant=variant).quantity == 0


@pytest.mark.parametrize(
    ("changes", "omit_currency", "reason"),
    [
        (
            {"status": "Pending", "isSuccess": False, "currency": "USD"},
            False,
            "currency_mismatch",
        ),
        (
            {"status": "Pending", "isSuccess": False, "currency": None},
            False,
            "currency_mismatch",
        ),
        (
            {"status": "Pending", "isSuccess": False, "amount": 2499},
            True,
            "amount_mismatch",
        ),
        ({}, True, "currency_unverified"),
        ({"status": "DECLINED", "isSuccess": False}, True, "currency_unverified"),
    ],
)
def test_currency_omission_cannot_approve_or_restore_stock(
    db, provider_config, customer, variants, recipient, changes, omit_currency, reason
):
    from apps.payments.provider import classify_verification

    order = online_order(customer, variants, recipient)
    with patch.object(UnitedPayment, "checkout", side_effect=ProviderError):
        start_payment(customer, order.pk)
    detail = provider_status(order.payment, **changes)
    if omit_currency:
        del detail["currency"]
    with pytest.raises(ProviderError) as error:
        classify_verification(detail, order.payment)
    assert error.value.reason == reason
    with patch.object(UnitedPayment, "_post", side_effect=[{"token": "fake"}, detail]):
        assert (
            reconcile_payment(order.pk, user=customer).status == PaymentStatus.UNKNOWN
        )
    assert Payment.objects.get(order=order).transaction_id is None
    assert Order.objects.get(pk=order.pk).status == OrderStatus.PENDING
    assert Stock.objects.get(variant=variants[0]).quantity == 0


@pytest.mark.parametrize(
    ("origin", "expected", "reason"),
    [
        ("https://checkout.example", "allowed", None),
        (
            "https://unlisted-sensitive-label.example",
            "unlisted",
            "checkout_origin_unlisted",
        ),
    ],
)
def test_provider_logs_only_sanitized_structure(
    db, provider_config, customer, variants, recipient, origin, expected, reason
):
    from io import StringIO
    from logging import StreamHandler

    from apps.payments.provider import logger
    from common.http import JsonFormatter

    order = online_order(customer, variants, recipient)
    url = f"{origin}/session/private-path?token=private-query"
    replies = (
        {"token": "secret-token-value"},
        {
            "clientOrderId": str(order.payment.merchant_id),
            "transactionId": 9075,
            "url": url,
            "status": "Created",
            "transactionType": "Purchase",
            "arbitrary-secret-key": "arbitrary-secret-value",
            "CardMask": "private-card-value",
        },
    )
    http = Mock()
    responses = [
        Mock(status=200, **{"read.return_value": json.dumps(reply).encode()})
        for reply in replies
    ]
    http.getresponse.side_effect = responses
    stream = StringIO()
    handler = StreamHandler(stream)
    handler.setFormatter(JsonFormatter())
    logger.addHandler(handler)
    try:
        with patch("apps.payments.provider.HTTPSConnection", return_value=http):
            payment = start_payment(customer, order.pk)
    finally:
        logger.removeHandler(handler)

    events = [json.loads(line) for line in stream.getvalue().splitlines()]
    assert all(event["order_id"] == order.pk for event in events)
    assert [
        event["status"] for event in events if event["event"] == "payment_provider_http"
    ] == [200, 200]
    fields = [
        event["response_fields"]
        for event in events
        if event["event"] == "payment_provider_fields"
    ]
    assert fields == [
        ["token"],
        ["clientOrderId", "status", "transactionId", "transactionType", "url"],
    ]
    shape = next(
        event
        for event in events
        if event["event"] == "payment_provider_checkout_origin"
    )
    assert shape["origin_validation"] == expected
    assert shape["checkout_origin"] == (origin if expected == "allowed" else None)
    assert [
        event["reason"]
        for event in events
        if event["event"] == "payment_provider_rejected"
    ] == ([reason] if reason else [])
    assert payment.status == (
        PaymentStatus.UNKNOWN if reason else PaymentStatus.PENDING
    )
    rendered = json.dumps(events)
    for secret in (
        provider_config.password,
        provider_config.email,
        "secret-token-value",
        "private-path",
        "private-query",
        "private-card-value",
        "arbitrary-secret-key",
        "arbitrary-secret-value",
        "unlisted-sensitive-label",
        str(order.payment.merchant_id),
    ):
        assert secret not in rendered


@pytest.mark.parametrize("attested", [False, True])
def test_poll_approved_sandbox_shape_requires_azn_attestation(
    db,
    provider_config,
    settings,
    api,
    customer,
    variants,
    recipient,
    attested,
):
    from dataclasses import replace

    from apps.catalog.services import save_variant

    settings.UNITED_PAYMENT = replace(
        provider_config, multiplier=1, azn_only_verified=attested
    )
    variant = variants[0]
    variant.unit_price = Decimal("85.00")
    save_variant(variant)
    order = online_order(customer, variants, recipient)
    with patch.object(UnitedPayment, "checkout", side_effect=ProviderError):
        start_payment(customer, order.pk)
    response = {
        "status": "APPROVED",
        "isSuccess": True,
        "amount": 85.0,
        "errorCode": "00",
        "transactionType": "Purchase",
        "transactionId": 120227,
        "clientOrderId": str(order.payment.merchant_id),
    }
    with patch.object(
        UnitedPayment, "_post", side_effect=[{"token": "test-token"}, response]
    ) as post:
        data = api.post(f"/api/v1/orders/{order.pk}/payment/poll/").json()
    assert post.call_count == 2
    assert data["status"] == ("APPROVED" if attested else "UNKNOWN")
    payment = Payment.objects.get(order=order)
    assert payment.transaction_id == (120227 if attested else None)
    assert Stock.objects.get(variant=variant).quantity == 0


@pytest.mark.parametrize(
    ("changes", "reason"),
    [
        ({"currency": "USD"}, "currency_mismatch"),
        ({"currency": None}, "currency_mismatch"),
        ({"errorCode": None}, "currency_unverified"),
    ],
)
def test_azn_attestation_never_overrides_explicit_currency_or_missing_success_code(
    db,
    provider_config,
    customer,
    variants,
    recipient,
    changes,
    reason,
):
    from apps.payments.provider import classify_verification

    order = online_order(customer, variants, recipient)
    response = provider_status(order.payment)
    response.pop("currency")
    response.update(changes)
    with pytest.raises(ProviderError) as error:
        classify_verification(response, order.payment, azn_only_verified=True)
    assert error.value.reason == reason


def test_azn_attestation_is_bound_to_merchant_and_provider_origin(monkeypatch):
    from django.core.exceptions import ImproperlyConfigured

    from apps.payments.configuration import load_provider_config

    for key, value in {
        "ENABLED": "true",
        "EMAIL": "merchant@example.test",
        "PASSWORD": "placeholder",
        "AMOUNT_MULTIPLIER": "1",
        "HOSTED_ORIGINS": "https://checkout.example",
        "BASE_URL": "https://provider.example/api",
        "RETURN_ORIGIN": "https://shop.example",
    }.items():
        monkeypatch.setenv(f"UNITED_PAYMENT_{key}", value)
    monkeypatch.delenv("UNITED_PAYMENT_VERIFIED_AZN_MERCHANT", raising=False)
    assert not load_provider_config().azn_only_verified
    monkeypatch.setenv(
        "UNITED_PAYMENT_VERIFIED_AZN_MERCHANT",
        "https://provider.example|merchant@example.test",
    )
    assert load_provider_config().azn_only_verified
    monkeypatch.setenv("UNITED_PAYMENT_EMAIL", "another@example.test")
    with pytest.raises(ImproperlyConfigured):
        load_provider_config()


def test_poll_rate_limit_owner_and_terminal_result(
    db,
    provider_config,
    api,
    customer,
    other_customer,
    variants,
    recipient,
):
    from datetime import timedelta

    from django.utils import timezone

    order = online_order(customer, variants, recipient)
    path = f"/api/v1/orders/{order.pk}/payment/poll/"
    with patch.object(UnitedPayment, "status") as status:
        assert api.post(path).json()["status"] == "NEW"
        status.assert_not_called()
    with patch.object(
        UnitedPayment,
        "checkout",
        return_value=(9075, "https://checkout.example/session"),
    ):
        start_payment(customer, order.pk)

    now = timezone.now()
    with patch.object(
        UnitedPayment,
        "status",
        side_effect=[
            (9075, PaymentStatus.PENDING, "PENDING"),
            (9075, PaymentStatus.DECLINED, "DECLINED"),
        ],
    ) as status:
        with patch("apps.payments.services.timezone.now", return_value=now):
            api.force_authenticate(other_customer)
            assert api.post(path).status_code == 404
            status.assert_not_called()
            api.force_authenticate(customer)
            assert api.post(path).json()["status"] == "PENDING"
            assert api.post(path).json()["status"] == "PENDING"
            status.assert_called_once()
        with patch(
            "apps.payments.services.timezone.now",
            return_value=now + timedelta(seconds=5),
        ):
            assert api.post(path).json()["status"] == "DECLINED"
            assert api.post(path).json()["status"] == "DECLINED"
        assert status.call_count == 2
    assert Order.objects.get(pk=order.pk).status == OrderStatus.CANCELLED
    assert Stock.objects.get(variant=variants[0]).quantity == 1


@pytest.mark.django_db(transaction=True)
def test_concurrent_polls_share_one_provider_request(
    provider_config, customer, variants, recipient
):
    from apps.payments.services import poll_payment

    order = online_order(customer, variants, recipient)
    with patch.object(UnitedPayment, "checkout", side_effect=ProviderError):
        start_payment(customer, order.pk)

    def verify(payment):
        assert connection.get_autocommit()
        return 9075, PaymentStatus.PENDING, "PENDING"

    with patch.object(UnitedPayment, "status", side_effect=verify) as status:
        results = race(
            lambda: poll_payment(customer, order.pk),
            lambda: poll_payment(customer, order.pk),
        )
    status.assert_called_once()
    assert all(payment.order_id == order.pk for payment in results)
    assert Payment.objects.get(order=order).status == PaymentStatus.PENDING
    assert Stock.objects.get(variant=variants[0]).quantity == 0


def test_approved_payment_and_confirmation_roll_back_together(
    db, provider_config, variants, customer, recipient
):
    order = online_order(customer, variants, recipient)
    with patch.object(
        UnitedPayment,
        "checkout",
        return_value=(9075, "https://checkout.example/session"),
    ):
        start_payment(customer, order.pk)
    with patch.object(
        UnitedPayment, "status", return_value=(9075, PaymentStatus.APPROVED, "APPROVED")
    ):
        with patch(
            "apps.orders.services.confirm_paid_order",
            side_effect=RuntimeError("write interrupted"),
        ):
            with pytest.raises(RuntimeError, match="write interrupted"):
                reconcile_payment(order.pk, user=customer)
        assert Payment.objects.get(order=order).status == PaymentStatus.PENDING
        assert Order.objects.get(pk=order.pk).status == OrderStatus.PENDING
        assert Stock.objects.get(variant=variants[0]).quantity == 0
        assert (
            reconcile_payment(order.pk, user=customer).order.status
            == OrderStatus.CONFIRMED
        )
    assert Payment.objects.get(order=order).status == PaymentStatus.APPROVED
    assert Stock.objects.get(variant=variants[0]).quantity == 0


def test_reconciliation_repairs_only_selected_pending_online_approval(
    db, provider_config, customer, variants, recipient, settings, django_user_model
):
    from django.core.management import call_command

    from apps.inventory.services import adjust_stock

    first = online_order(customer, variants, recipient)
    adjust_stock(variants[0].pk, 3)
    second = online_order(customer, variants, recipient)
    pending = online_order(customer, variants, recipient)
    set_item(customer, variants[0].pk, 1)
    offline = checkout(customer, recipient)
    for order, transaction_id in ((first, 120227), (second, 120228)):
        Payment.objects.filter(order=order).update(
            status=PaymentStatus.APPROVED,
            transaction_id=transaction_id,
            provider_status="APPROVED",
        )

    settings.UNITED_PAYMENT = None
    with patch.object(UnitedPayment, "status") as provider:
        for _ in range(2):
            call_command(
                "reconcile_payments", "--confirm-approved", "--order-id", str(first.pk)
            )
        assert Order.objects.get(pk=first.pk).status == OrderStatus.CONFIRMED
        assert Order.objects.get(pk=second.pk).status == OrderStatus.PENDING
        assert (
            reconcile_payment(second.pk, user=customer).order.status
            == OrderStatus.CONFIRMED
        )
        provider.assert_not_called()
    assert Order.objects.get(pk=pending.pk).status == OrderStatus.PENDING
    assert Order.objects.get(pk=offline.pk).status == OrderStatus.PENDING
    staff = django_user_model.objects.create_superuser(username="staff-review")
    assert (
        transition_order(staff, offline.pk, OrderStatus.CONFIRMED).status
        == OrderStatus.CONFIRMED
    )
    assert Stock.objects.get(variant=variants[0]).quantity == 0


def test_poll_repairs_existing_approvals_and_returns_receipt_fields(
    db, provider_config, api, customer, variants, recipient, django_user_model
):
    order = online_order(customer, variants, recipient)
    Payment.objects.filter(order=order).update(
        status=PaymentStatus.APPROVED,
        transaction_id=120228,
        provider_status="APPROVED",
    )
    path = f"/api/v1/orders/{order.pk}/payment/"
    assert api.get(path).json()["order_status"] == "PENDING"
    expected = {
        "order_id": order.pk,
        "order_status": "CONFIRMED",
        "status": "APPROVED",
        "amount": "25.00",
        "currency": "AZN",
        "checkout_url": None,
        "transaction_reference": "120228",
    }
    with patch.object(UnitedPayment, "status") as provider:
        assert api.post(f"{path}poll/").json() == expected
        assert api.post(f"{path}verify/").json() == expected
        staff = django_user_model.objects.create_superuser(username="shipping")
        transition_order(staff, order.pk, OrderStatus.SHIPPED)
        assert api.post(f"{path}poll/").json()["order_status"] == "SHIPPED"
        provider.assert_not_called()
    assert Stock.objects.get(variant=variants[0]).quantity == 0
