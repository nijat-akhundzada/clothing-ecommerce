from django.db import transaction
from django.db.models import Prefetch

from apps.inventory.services import initialize_stock
from common.errors import AppError

from .models import Category, Product, Variant


def list_active_categories():
    return Category.objects.filter(is_active=True).order_by("id")


def list_active_products(category_slug=None):
    products = Product.objects.filter(is_active=True, category__is_active=True)
    if category_slug:
        products = products.filter(category__slug=category_slug)
    variants = (
        Variant.objects.filter(is_active=True).select_related("stock").order_by("id")
    )
    return (
        products.select_related("category")
        .prefetch_related(
            Prefetch("variants", queryset=variants, to_attr="active_variants")
        )
        .order_by("id")
    )


def get_variant(variant_id):
    try:
        return Variant.objects.get(
            pk=variant_id,
            is_active=True,
            product__is_active=True,
            product__category__is_active=True,
        )
    except Variant.DoesNotExist:
        raise AppError("not_found", "Variant not found.", 404) from None


def is_sellable(variant):
    return (
        variant.is_active
        and variant.product.is_active
        and variant.product.category.is_active
    )


def _locked_rows(model, ids):
    return {
        row.pk: row
        for row in model.objects.select_for_update().filter(pk__in=ids).order_by("pk")
    }


def lock_sellable_variants(variant_ids):
    ids = set(variant_ids)
    links = {
        pk: (product, category)
        for pk, product, category in Variant.objects.filter(pk__in=ids).values_list(
            "pk", "product_id", "product__category_id"
        )
    }
    categories = _locked_rows(Category, {category for _, category in links.values()})
    products = _locked_rows(Product, {product for product, _ in links.values()})
    variants = _locked_rows(Variant, ids)
    if links.keys() != ids or variants.keys() != ids:
        raise AppError(
            "catalog_changed", "The catalog changed. Review your cart and try again."
        )
    for pk, variant in variants.items():
        product_id, category_id = links[pk]
        product = products.get(product_id)
        category = categories.get(category_id)
        if (
            variant.product_id != product_id
            or not product
            or product.category_id != category_id
            or not category
        ):
            raise AppError(
                "catalog_changed",
                "The catalog changed. Review your cart and try again.",
            )
        variant.product = product
        product.category = category
        if not is_sellable(variant):
            raise AppError(
                "inactive_variant", "An item is no longer offered. Review your cart."
            )
    return variants


@transaction.atomic
def save_category(category):
    if category.pk:
        Category.objects.select_for_update().get(pk=category.pk)
    category.full_clean()
    category.save()
    return category


@transaction.atomic
def save_product(product):
    Category.objects.select_for_update().get(pk=product.category_id)
    if product.pk:
        Product.objects.select_for_update().get(pk=product.pk)
    product.full_clean()
    product.save()
    return product


@transaction.atomic
def save_variant(variant):
    category_id = Product.objects.values_list("category_id", flat=True).get(
        pk=variant.product_id
    )
    Category.objects.select_for_update().get(pk=category_id)
    Product.objects.select_for_update().get(pk=variant.product_id)
    creating = variant._state.adding
    if not creating:
        Variant.objects.select_for_update().get(pk=variant.pk)
    variant.full_clean()
    variant.save()
    if creating:
        initialize_stock(variant)
    return variant


def create_variant(**fields):
    return save_variant(Variant(**fields))
