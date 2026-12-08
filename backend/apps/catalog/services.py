from django.db import transaction
from django.db.models import F, OuterRef, Prefetch, Q, Subquery

from apps.inventory.services import initialize_stock
from common.errors import AppError

from .models import Category, Product, Variant, Wish


def list_active_categories():
    return Category.objects.filter(is_active=True).order_by("id")


def list_active_products(category_slug=None, *, filters=None):
    products = Product.objects.filter(is_active=True, category__is_active=True)
    if category_slug:
        products = products.filter(category__slug=category_slug)
    filters = filters or {}
    if search := filters.get("search"):
        products = products.filter(
            Q(name__icontains=search)
            | Q(description__icontains=search)
            | Q(category__name__icontains=search)
        )
    if "featured" in filters:
        products = products.filter(is_featured=filters["featured"])
    matches = Variant.objects.filter(product_id=OuterRef("pk"), is_active=True)
    criteria = {
        "size": "size__iexact",
        "color": "color__iexact",
        "min_price": "unit_price__gte",
        "max_price": "unit_price__lte",
    }
    constraints = {
        field: filters[key] for key, field in criteria.items() if key in filters
    }
    if "availability" in filters:
        constraints[
            "stock__quantity__gt" if filters["availability"] else "stock__quantity"
        ] = 0
    if constraints:
        matches = matches.filter(**constraints)
    if constraints or filters.get("sort") in {"price_asc", "price_desc"}:
        products = products.annotate(
            matched_price=Subquery(
                matches.order_by("unit_price").values("unit_price")[:1]
            )
        )
    if constraints:
        products = products.filter(matched_price__isnull=False)
    ordering = {
        "newest": ("-created_at", "-id"),
        "price_asc": (F("matched_price").asc(nulls_last=True), "id"),
        "price_desc": (F("matched_price").desc(nulls_last=True), "id"),
    }.get(filters.get("sort"), ("id",))
    variants = (
        Variant.objects.filter(is_active=True).select_related("stock").order_by("id")
    )
    return (
        products.select_related("category")
        .prefetch_related(
            Prefetch("variants", queryset=variants, to_attr="active_variants")
        )
        .prefetch_related("images")
        .order_by(*ordering)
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


def list_wishes(user):
    return list_active_products().filter(wishes__user=user)


def add_wish(user, product_id):
    if not Product.objects.filter(
        pk=product_id, is_active=True, category__is_active=True
    ).exists():
        raise AppError("not_found", "Product not found.", 404)
    Wish.objects.get_or_create(user=user, product_id=product_id)


def remove_wish(user, product_id):
    Wish.objects.filter(user=user, product_id=product_id).delete()
