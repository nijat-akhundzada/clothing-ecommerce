from decimal import Decimal
from io import BytesIO

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import IntegrityError, transaction
from PIL import Image
from rest_framework.test import APIClient

from apps.catalog.models import Product, ProductImage, Wish
from apps.catalog.services import create_variant, save_product

pytestmark = pytest.mark.django_db


def test_search_filters_and_ordering(client, variants):
    first, _ = variants
    other = save_product(
        Product(
            name="Linen blouse",
            slug="linen-blouse",
            description="Light cotton and linen",
            category=first.product.category,
            is_featured=True,
        )
    )
    create_variant(product=other, size="M", color="red", unit_price=Decimal("15"))
    path = "/api/v1/products/"

    def slugs(**query):
        response = client.get(path, query)
        assert response.status_code == 200
        return [product["slug"] for product in response.json()["results"]]

    assert slugs(search="linen") == ["linen-blouse"]
    assert slugs(search="cotton", sort="price_asc") == ["linen-blouse", "cotton-shirt"]
    assert slugs(sort="price_desc") == ["cotton-shirt", "linen-blouse"]
    assert slugs(sort="newest") == ["linen-blouse", "cotton-shirt"]
    assert slugs(featured="true") == ["linen-blouse"]
    assert slugs(
        category="shirts",
        size="m",
        color="BLACK",
        availability="true",
        min_price="25",
        max_price="25",
    ) == ["cotton-shirt"]
    assert slugs(size="L", availability="false") == ["cotton-shirt"]
    assert slugs(size="L", availability="true") == []
    assert slugs(color="red", max_price="12") == []
    assert client.get(path, {"min_price": "50", "max_price": "20"}).status_code == 400
    assert client.get("/api/v1/catalog/facets/").json() == {
        "sizes": ["L", "M"],
        "colors": ["black", "red"],
    }


def test_product_gallery_order_and_ownership(client, variants, settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path
    product = variants[0].product
    for label, position in (("Back", 2), ("Fabric", 1)):
        photo = BytesIO()
        Image.new("RGB", (8, 8), color="blue").save(photo, format="PNG")
        image = ProductImage(
            product=product,
            image=SimpleUploadedFile("cover.png", photo.getvalue()),
            alt_text=label,
            position=position,
        )
        image.full_clean()
        image.save()
    response = client.get(f"/api/v1/products/{product.slug}/").json()
    assert [image["alt_text"] for image in response["images"]] == ["Fabric", "Back"]
    assert all(
        image["url"].startswith("http://localhost:8000/media/products/")
        for image in response["images"]
    )


def test_wishlist_ownership_and_uniqueness(api, variants, customer, other_customer):
    product = variants[0].product
    path = f"/api/v1/wishlist/{product.pk}/"
    guest = APIClient()
    assert guest.put(path).status_code == 401
    assert guest.get("/api/v1/wishlist/").status_code == 401
    assert api.put(path).status_code == api.put(path).status_code == 204
    assert Wish.objects.get().user == customer
    with transaction.atomic(), pytest.raises(IntegrityError):
        Wish.objects.create(user=customer, product=product)
    assert [item["id"] for item in api.get("/api/v1/wishlist/").json()] == [product.pk]
    api.force_authenticate(other_customer)
    assert api.get("/api/v1/wishlist/").json() == []
    assert api.delete(path).status_code == 204
    assert Wish.objects.filter(user=customer).exists()
    api.force_authenticate(customer)
    assert api.delete(path).status_code == 204
    assert not Wish.objects.exists()
    product.is_active = False
    save_product(product)
    assert api.put(path).status_code == 404


def test_commercial_gallery_seed_is_repeatable(settings, tmp_path):
    from django.core.management import call_command

    settings.MEDIA_ROOT = tmp_path
    call_command("seed_demo", commercial_gallery=True)
    assert Product.objects.filter(is_featured=True).count() == 3
    first = list(ProductImage.objects.values_list("id", "image"))
    assert len(first) == 2
    call_command("seed_demo", commercial_gallery=True)
    assert list(ProductImage.objects.values_list("id", "image")) == first
    assert len(list(tmp_path.glob("products/*.webp"))) == 8


def test_cart_post_adds_quantity_without_reserving_stock(api, variants):
    from apps.inventory.models import Stock

    variant = variants[0]
    url = f"/api/v1/cart/items/{variant.pk}/"
    assert (
        api.post(url, {"quantity": 2}, format="json").json()["items"][0]["quantity"]
        == 2
    )
    assert (
        api.post(url, {"quantity": 1}, format="json").json()["items"][0]["quantity"]
        == 3
    )
    assert api.post(url, {"quantity": 97}, format="json").status_code == 400
    line = api.get("/api/v1/cart/").json()["items"][0]
    assert (line["quantity"], line["available"]) == (3, False)
    assert Stock.objects.get(variant=variant).quantity == 1


def test_expanded_demo_preserves_existing_stock_and_orders(
    settings, tmp_path, customer, recipient
):
    from django.core.management import call_command
    from django.core.management.base import CommandError

    from apps.cart.services import set_item
    from apps.catalog.models import Variant
    from apps.inventory.models import Stock
    from apps.orders.models import Order
    from apps.orders.services import checkout

    settings.MEDIA_ROOT = tmp_path
    settings.DEBUG = False
    with pytest.raises(CommandError, match="requires DJANGO_DEBUG"):
        call_command("seed_demo", expanded=True)
    settings.DEBUG = True
    call_command("seed_demo", expanded=True, commercial_gallery=True)
    assert Product.objects.count() == 24
    assert Product.objects.filter(image="").count() == 0
    assert len(list(tmp_path.glob("products/*.webp"))) == 26
    variant = Variant.objects.get(product__slug="demo-oxford-pocket-shirt", size="M")
    set_item(customer, variant.pk, 1)
    original = checkout(customer, recipient)
    before = Stock.objects.get(variant=variant).quantity

    call_command("seed_demo", expanded=True, commercial_gallery=True)
    assert Product.objects.count() == 24
    assert len(list(tmp_path.glob("products/*.webp"))) == 26
    assert Stock.objects.get(variant=variant).quantity == before
    assert Order.objects.get(pk=original.pk).items.get().quantity == 1
