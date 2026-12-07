from decimal import Decimal

import pytest
from rest_framework.test import APIClient

from apps.catalog.models import Category, Product
from apps.catalog.services import create_variant, save_category, save_product
from apps.inventory.services import adjust_stock


@pytest.fixture
def customer(django_user_model):
    return django_user_model.objects.create_user(username="shopper")


@pytest.fixture
def other_customer(django_user_model):
    return django_user_model.objects.create_user(username="other")


@pytest.fixture
def recipient():
    return {
        "recipient_name": "Test Customer",
        "phone": "+994 50 123 45 67",
        "address": "Baku, test address",
    }


@pytest.fixture
def variants():
    category = save_category(Category(name="Shirts", slug="shirts"))
    product = save_product(
        Product(
            category=category,
            name="Cotton shirt",
            slug="cotton-shirt",
            description="Cotton",
        )
    )
    first = create_variant(
        product=product, size=" m ", color=" BLACK ", unit_price=Decimal("25.00")
    )
    second = create_variant(
        product=product, size="L", color="black", unit_price=Decimal("26.00")
    )
    adjust_stock(first.pk, 1)
    return first, second


@pytest.fixture
def api(customer):
    client = APIClient()
    client.force_authenticate(customer)
    return client
