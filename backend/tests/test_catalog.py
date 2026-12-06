from decimal import Decimal
from io import BytesIO
from unittest.mock import patch

import pytest
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.db import IntegrityError, transaction
from PIL import Image

from apps.catalog.models import Category, Product, Variant
from apps.catalog.services import (
    create_variant,
    save_category,
    save_product,
    save_variant,
)
from apps.inventory.models import Stock
from apps.inventory.services import adjust_stock
from common.errors import AppError

pytestmark = pytest.mark.django_db


def test_catalog_filters_and_availability(client, variants):
    first, second = variants
    assert (first.size, first.color) == ("M", "black")
    url = "/api/v1/products/"
    assert client.get(f"{url}?category=missing").json()["count"] == 0
    (item,) = client.get(f"{url}?category=shirts").json()["results"]
    assert item["image_url"] is None
    assert [(v["unit_price"], v["available"]) for v in item["variants"]] == [
        ("25.00", True),
        ("26.00", False),
    ]
    second.is_active = False
    save_variant(second)
    assert len(client.get(f"{url}{first.product.slug}/").json()["variants"]) == 1
    first.product.is_active = False
    save_product(first.product)
    assert client.get(f"{url}{first.product.slug}/").status_code == 404
    first.product.is_active = True
    save_product(first.product)
    category = first.product.category
    category.is_active = False
    save_category(category)
    assert client.get("/api/v1/categories/").json() == []
    assert client.get(url).json()["count"] == 0


def test_constraints_and_immutable_parents(variants):
    first, second = variants
    with pytest.raises(ValidationError):
        create_variant(
            product=first.product,
            size="m",
            color=" Black ",
            unit_price=Decimal("25.00"),
        )
    with pytest.raises(IntegrityError), transaction.atomic():
        Variant.objects.filter(pk=second.pk).update(size=first.size, color=first.color)
    with pytest.raises(IntegrityError), transaction.atomic():
        Variant.objects.filter(pk=first.pk).update(unit_price=Decimal("-1"))
    with pytest.raises(IntegrityError), transaction.atomic():
        Stock.objects.filter(variant=first).update(quantity=-1)
    with pytest.raises(TypeError):
        Variant.objects.bulk_create(
            [Variant(product=first.product, size="XS", color="red", unit_price=1)]
        )

    category = save_category(Category(name="Other", slug="other"))
    product = save_product(
        Product(category=category, name="Other", slug="other", description="Other")
    )
    first.product = product
    with pytest.raises(ValidationError, match="product is fixed"):
        save_variant(first)
    product.category = second.product.category
    with pytest.raises(ValidationError, match="category is fixed"):
        save_product(product)


def test_variant_creation_rolls_back_when_stock_initialization_fails(variants):
    first, _ = variants
    with patch(
        "apps.catalog.services.initialize_stock",
        side_effect=RuntimeError("controlled failure"),
    ):
        with pytest.raises(RuntimeError, match="controlled failure"):
            create_variant(
                product=first.product,
                size="XL",
                color="green",
                unit_price=Decimal("2.00"),
            )
    assert Variant.objects.count() == Stock.objects.count() == 2
    created = create_variant(
        product=first.product, size="XL", color="green", unit_price=Decimal("2.00")
    )
    assert created.stock.quantity == 0


def test_reject_negative_adjustment(variants):
    first, _ = variants
    with pytest.raises(AppError, match="outside"):
        adjust_stock(first.pk, -2)
    assert Stock.objects.get(variant=first).quantity == 1


@pytest.mark.parametrize("kind", ["svg", "fake", "oversize"])
def test_reject_invalid_images(variants, kind):
    product = variants[0].product
    images = {
        "svg": b"<svg/>",
        "fake": b"invalid",
        "oversize": b"X" * (5 * 1024 * 1024 + 1),
    }
    product.image = SimpleUploadedFile(f"image.{kind}", images[kind])
    with pytest.raises(ValidationError) as outcome:
        save_product(product)
    assert "image" in outcome.value.message_dict


@pytest.mark.parametrize(
    "image_format, extension", [("JPEG", ".jpg"), ("PNG", ".png"), ("WEBP", ".webp")]
)
def test_image_uses_random_safe_filename_and_absolute_url(
    client, settings, tmp_path, variants, image_format, extension
):
    settings.MEDIA_ROOT = tmp_path
    buffer = BytesIO()
    Image.new("RGB", (4, 4)).save(buffer, format=image_format)
    product = variants[0].product
    product.image = SimpleUploadedFile("unsafe.svg", buffer.getvalue())
    save_product(product)
    url = client.get(f"/api/v1/products/{product.slug}/").json()["image_url"]
    assert url.startswith("http://localhost:8000/media/products/")
    assert url.endswith(extension)
    assert (tmp_path / product.image.name).exists()


def test_demo_seed_keeps_existing_stock(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path
    call_command("seed_demo")
    before = (
        Category.objects.count(),
        Product.objects.count(),
        Variant.objects.count(),
    )
    assert before == (3, 6, 16)
    assert len(list(tmp_path.glob("products/*.webp"))) == 6
    assert Stock.objects.filter(quantity=0).exists()
    scarce = Stock.objects.get(quantity=1)
    adjust_stock(scarce.variant_id, -1)
    call_command("seed_demo")
    assert (
        Category.objects.count(),
        Product.objects.count(),
        Variant.objects.count(),
    ) == before
    assert len(list(tmp_path.glob("products/*.webp"))) == 6
    scarce.refresh_from_db()
    assert scarce.quantity == 0
