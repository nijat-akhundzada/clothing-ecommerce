from decimal import Decimal
from pathlib import Path

from django.core.files import File
from django.core.management.base import BaseCommand
from django.db import transaction

from apps.catalog.models import Category, Product, ProductImage, Variant
from apps.catalog.services import create_variant, save_category, save_product
from apps.inventory.services import adjust_stock

DEMO_IMAGES = Path(__file__).resolve().parents[2] / "demo_images"

FEATURED_PRODUCTS = {"studio-cotton-tee", "straight-pleat-trouser", "utility-overshirt"}
GALLERIES = {
    "studio-cotton-tee": "Cotton jersey and ribbed neckline",
    "utility-overshirt": "Twill pocket and stitching",
}

PRODUCTS = (
    (
        "Tops",
        "tops",
        "Studio Cotton Tee",
        "studio-cotton-tee",
        "A relaxed, heavyweight cotton tee with a ribbed neckline and clean shoulder seam.",
        (
            ("S", "chalk", "35.00", 5),
            ("M", "chalk", "35.00", 1),
            ("L", "charcoal", "35.00", 0),
        ),
    ),
    (
        "Tops",
        "tops",
        "Ribbed Tank",
        "ribbed-tank",
        "A close-fitting ribbed cotton tank with a high neckline and a soft stretch finish.",
        (("S", "black", "28.00", 6), ("M", "cream", "28.00", 8)),
    ),
    (
        "Bottoms",
        "bottoms",
        "Straight Pleat Trouser",
        "straight-pleat-trouser",
        "Straight-leg woven trousers with front pleats, a mid-rise waist and side pockets.",
        (
            ("S", "stone", "85.00", 4),
            ("M", "stone", "85.00", 6),
            ("L", "black", "85.00", 3),
        ),
    ),
    (
        "Bottoms",
        "bottoms",
        "Everyday Denim",
        "everyday-denim",
        "Straight-leg jeans in washed indigo denim with a classic five-pocket cut.",
        (
            ("28", "indigo", "78.00", 5),
            ("30", "indigo", "78.00", 7),
            ("32", "indigo", "78.00", 3),
        ),
    ),
    (
        "Outerwear",
        "outerwear",
        "Utility Overshirt",
        "utility-overshirt",
        "A boxy cotton twill layer with a button front and oversized patch pockets.",
        (
            ("S", "olive", "96.00", 3),
            ("M", "olive", "96.00", 5),
            ("L", "sand", "96.00", 2),
        ),
    ),
    (
        "Outerwear",
        "outerwear",
        "Merino Crewneck",
        "merino-crewneck",
        "A fine-gauge knit with a ribbed collar, cuffs and hem for easy layering.",
        (("M", "oat", "110.00", 3), ("L", "charcoal", "110.00", 4)),
    ),
)


class Command(BaseCommand):
    help = (
        "Create demonstration products and initialize stock for newly created variants."
    )

    def add_arguments(self, parser):
        parser.add_argument("--commercial-gallery", action="store_true")

    def handle(self, *args, **options):
        created = 0
        for category_name, category_slug, name, slug, description, variants in PRODUCTS:
            category = Category.objects.filter(slug=category_slug).first()
            if category is None:
                category = save_category(
                    Category(
                        name=category_name,
                        slug=category_slug,
                        is_featured=category_slug == "outerwear",
                        collection_message="Layers for changing weather"
                        if category_slug == "outerwear"
                        else "",
                    )
                )
            product = Product.objects.filter(slug=slug).first()
            if product is None:
                image_path = DEMO_IMAGES / f"{slug}.webp"
                with image_path.open("rb") as image:
                    product = save_product(
                        Product(
                            category=category,
                            name=name,
                            slug=slug,
                            description=description,
                            is_featured=slug in FEATURED_PRODUCTS,
                            image=File(image, name=image_path.name),
                        )
                    )
            if (
                options["commercial_gallery"]
                and slug in GALLERIES
                and not product.images.exists()
            ):
                image_path = DEMO_IMAGES / f"{slug}-detail.webp"
                with image_path.open("rb") as image:
                    gallery_image = ProductImage(
                        product=product,
                        image=File(image, name=image_path.name),
                        alt_text=GALLERIES[slug],
                    )
                    gallery_image.full_clean()
                    gallery_image.save()
            for size, color, price, quantity in variants:
                if Variant.objects.filter(
                    product=product, size=size, color=color
                ).exists():
                    continue
                with transaction.atomic():
                    variant = create_variant(
                        product=product,
                        size=size,
                        color=color,
                        unit_price=Decimal(price),
                    )
                    if quantity:
                        adjust_stock(variant.pk, quantity)
                created += 1
        self.stdout.write(self.style.SUCCESS(f"Created {created} demo variants."))
