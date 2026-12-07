import pytest
from django.contrib.auth.models import Permission
from django.test import Client
from django.urls import reverse

from apps.cart.services import set_item
from apps.catalog.models import Variant
from apps.inventory.models import Stock
from apps.orders.models import Order
from apps.orders.services import checkout

pytestmark = pytest.mark.django_db


def grant(user, app, *codes):
    user.user_permissions.add(
        *Permission.objects.filter(content_type__app_label=app, codename__in=codes)
    )


def test_admin_entry_and_permission_checks(
    client, django_user_model, customer, variants
):
    stock = variants[0].stock
    url = reverse("admin:inventory_stock_adjust", args=[stock.pk])
    client.force_login(customer)
    assert client.get("/admin/").status_code == 302
    staff = django_user_model.objects.create_user(username="readonly", is_staff=True)
    grant(staff, "inventory", "view_stock")
    client.force_login(staff)
    assert client.get("/admin/").status_code == 200
    assert client.get(reverse("admin:inventory_stock_changelist")).status_code == 200
    assert client.post(url, {"delta": 4}).status_code == 403
    stock.refresh_from_db()
    assert stock.quantity == 1


def test_adjustment_admin_post_and_csrf(django_user_model, variants):
    staff = django_user_model.objects.create_user(username="inventory", is_staff=True)
    grant(staff, "inventory", "view_stock", "change_stock")
    client = Client(enforce_csrf_checks=True)
    client.force_login(staff)
    first, _ = variants
    url = reverse("admin:inventory_stock_adjust", args=[first.stock.pk])
    assert client.get(url).status_code == 200
    assert client.post(url, {"delta": 2}).status_code == 403
    csrf = client.cookies["csrftoken"].value
    assert (
        client.post(url, {"delta": -2, "csrfmiddlewaretoken": csrf}).status_code == 200
    )
    assert Stock.objects.get(variant=first).quantity == 1
    assert (
        client.post(url, {"delta": 2, "csrfmiddlewaretoken": csrf}).status_code == 302
    )
    assert Stock.objects.get(variant=first).quantity == 3
    change = reverse("admin:inventory_stock_change", args=[first.stock.pk])
    assert (
        client.post(change, {"quantity": 99, "csrfmiddlewaretoken": csrf}).status_code
        == 403
    )
    assert Stock.objects.get(variant=first).quantity == 3


def test_variant_admin_post_initializes_stock_and_protects_parent(
    client, django_user_model, variants
):
    staff = django_user_model.objects.create_superuser(username="catalog-admin")
    client.force_login(staff)
    first, _ = variants
    payload = {
        "product": first.product_id,
        "size": " xs ",
        "color": " NAVY ",
        "unit_price": "45.00",
        "is_active": "on",
    }
    response = client.post(reverse("admin:catalog_variant_add"), payload)
    assert response.status_code == 302
    variant = Variant.objects.get(size="XS", color="navy")
    assert variant.stock.quantity == 0
    response = client.post(
        reverse("admin:catalog_variant_change", args=[variant.pk]),
        {**payload, "product": 99999},
    )
    assert response.status_code == 302
    variant.refresh_from_db()
    assert variant.product_id == first.product_id
    assert (
        client.post(
            reverse("admin:catalog_variant_delete", args=[variant.pk]), {"post": "yes"}
        ).status_code
        == 403
    )


def test_fulfillment_actions_cannot_bypass_permissions_or_state(
    client, django_user_model, customer, variants, recipient
):
    first, _ = variants
    set_item(customer, first.pk, 1)
    order = checkout(customer, recipient)
    staff = django_user_model.objects.create_user(
        username="orders-staff", is_staff=True
    )
    grant(staff, "orders", "view_order", "view_orderitem", "change_order")
    client.force_login(staff)
    changelist = reverse("admin:orders_order_changelist")
    detail = reverse("admin:orders_order_change", args=[order.pk])
    assert client.get(detail).status_code == 200
    assert client.post(detail, {"status": "DELIVERED"}).status_code == 403
    assert (
        client.get(reverse("admin:orders_order_delete", args=[order.pk])).status_code
        == 403
    )
    client.post(changelist, {"action": "confirm", "_selected_action": order.pk})
    assert Order.objects.get(pk=order.pk).status == "PENDING"
    grant(staff, "orders", "fulfill_order")
    assert (
        client.post(
            changelist, {"action": "ship", "_selected_action": order.pk}
        ).status_code
        == 302
    )
    assert Order.objects.get(pk=order.pk).status == "PENDING"
    client.post(changelist, {"action": "confirm", "_selected_action": order.pk})
    assert Order.objects.get(pk=order.pk).status == "CONFIRMED"
    for _ in range(2):
        assert (
            client.post(
                changelist, {"action": "cancel", "_selected_action": order.pk}
            ).status_code
            == 302
        )
    assert Order.objects.get(pk=order.pk).status == "CANCELLED"
    assert Stock.objects.get(variant=first).quantity == 1


def test_staff_can_edit_customer_without_privilege_escalation(
    client, django_user_model, customer
):
    staff = django_user_model.objects.create_user(
        username="customer-staff", is_staff=True
    )
    admin = django_user_model.objects.create_superuser(username="site-admin")
    grant(staff, "identity", "view_user", "change_user", "add_user")
    client.force_login(staff)
    path = reverse("admin:identity_user_change", args=[customer.pk])
    assert (
        client.post(
            path,
            {
                "username": customer.username,
                "email": "shopper@example.test",
                "is_active": "on",
                "is_staff": "on",
                "is_superuser": "on",
            },
        ).status_code
        == 302
    )
    customer.refresh_from_db()
    assert customer.email == "shopper@example.test"
    assert not customer.is_staff and not customer.is_superuser
    assert (
        client.post(
            reverse("admin:identity_user_add"), {"username": "unapproved"}
        ).status_code
        == 403
    )
    assert (
        client.post(
            reverse("admin:auth_user_password_change", args=[customer.pk]), {}
        ).status_code
        == 403
    )
    staff_target = client.get(
        reverse("admin:identity_user_change", args=[admin.pk]), follow=True
    )
    assert (
        staff_target.redirect_chain and staff_target.redirect_chain[0][0] == "/admin/"
    )
