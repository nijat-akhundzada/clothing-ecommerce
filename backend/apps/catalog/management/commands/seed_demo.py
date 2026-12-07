from decimal import Decimal
from pathlib import Path

from django.conf import settings
from django.core.files import File
from django.core.management.base import BaseCommand, CommandError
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


# title, slug suffix, photographed color, price, sizes, description
EXPANDED_COLLECTIONS = (
    (
        "Tops",
        "tops",
        (
            (
                "Oxford Pocket Shirt",
                "oxford-pocket-shirt",
                "white",
                "59.00",
                ("XS", "S", "M", "L"),
                "Cotton Oxford with a button-down collar and chest pocket.",
            ),
            (
                "Breton Long Sleeve",
                "breton-long-sleeve",
                "navy",
                "42.00",
                ("S", "M", "L", "XL"),
                "Striped cotton jersey with a straight hem and boat neckline.",
            ),
            (
                "Satin Collar Blouse",
                "satin-collar-blouse",
                "rose",
                "68.00",
                ("XS", "S", "M", "L"),
                "Short-sleeved satin with an open collar and button front.",
            ),
            (
                "Weekend Boxy Tee",
                "weekend-boxy-tee",
                "charcoal",
                "32.00",
                ("XS", "S", "M", "XL"),
                "Washed cotton jersey with a wide sleeve and dropped shoulder.",
            ),
            (
                "Linen Camp Shirt",
                "linen-camp-shirt",
                "blue",
                "74.00",
                ("S", "M", "L", "XL"),
                "Lightweight linen with a camp collar and single patch pocket.",
            ),
            (
                "Piqué Polo",
                "pique-polo",
                "green",
                "55.00",
                ("S", "M", "L", "XL"),
                "Textured cotton piqué with a two-button placket.",
            ),
        ),
    ),
    (
        "Bottoms",
        "bottoms",
        (
            (
                "Wide-Leg Tailored Trouser",
                "wide-leg-tailored-trouser",
                "black",
                "92.00",
                ("XS", "S", "M", "L"),
                "Wide-leg woven trousers with front pleats and a high rise.",
            ),
            (
                "Light Wash Straight Jean",
                "light-wash-straight-jean",
                "blue",
                "82.00",
                ("26", "28", "30", "32"),
                "Rigid pale-wash denim with a straight leg and five pockets.",
            ),
            (
                "Ecru Straight Jean",
                "ecru-straight-jean",
                "ecru",
                "86.00",
                ("26", "28", "30", "32"),
                "Undyed cotton denim with tonal stitching.",
            ),
            (
                "Pleated Linen Short",
                "pleated-linen-short",
                "caramel",
                "54.00",
                ("XS", "S", "M", "L"),
                "Pleated linen shorts with an above-knee cut and side pockets.",
            ),
            (
                "Ripstop Cargo Trouser",
                "ripstop-cargo-trouser",
                "olive",
                "89.00",
                ("S", "M", "L", "XL"),
                "Cotton ripstop with a straight leg and flap cargo pockets.",
            ),
            (
                "Bias-Cut Satin Skirt",
                "bias-cut-satin-skirt",
                "brown",
                "71.00",
                ("XS", "S", "M", "L"),
                "Fluid midi skirt cut on the bias with a clean waistband.",
            ),
        ),
    ),
    (
        "Outerwear",
        "outerwear",
        (
            (
                "Wool Chore Jacket",
                "wool-chore-jacket",
                "navy",
                "145.00",
                ("S", "M", "L", "XL"),
                "Wool-blend jacket with a boxy fit and three patch pockets.",
            ),
            (
                "Belted Trench Coat",
                "belted-trench-coat",
                "camel",
                "179.00",
                ("XS", "S", "M", "L"),
                "Longline trench with a storm flap, cuff straps and waist belt.",
            ),
        ),
    ),
    (
        "Knitwear",
        "knitwear",
        (
            (
                "Cable-Knit Crewneck",
                "cable-knit-crewneck",
                "cream",
                "102.00",
                ("XS", "S", "M", "L"),
                "Cable-knit cotton blend with ribbed cuffs and hem.",
            ),
            (
                "Button-Front Cardigan",
                "button-front-cardigan",
                "burgundy",
                "94.00",
                ("XS", "S", "M", "L"),
                "Soft brushed knit with a round neck and button closure.",
            ),
        ),
    ),
    (
        "Dresses",
        "dresses",
        (
            (
                "Rib-Knit Midi Dress",
                "rib-knit-midi-dress",
                "black",
                "105.00",
                ("XS", "S", "M", "L"),
                "Sleeveless ribbed midi dress with a fitted waist and straight hem.",
            ),
            (
                "Belted Linen Midi Dress",
                "belted-linen-midi-dress",
                "sage",
                "119.00",
                ("XS", "S", "M", "L"),
                "Sleeveless linen shirt dress with a removable tie belt.",
            ),
        ),
    ),
)
EXPANDED_FEATURED = {
    "demo-oxford-pocket-shirt",
    "demo-linen-camp-shirt",
    "demo-light-wash-straight-jean",
    "demo-wool-chore-jacket",
    "demo-belted-trench-coat",
    "demo-cable-knit-crewneck",
    "demo-rib-knit-midi-dress",
    "demo-belted-linen-midi-dress",
}


def expanded_products():
    for category, category_slug, products in EXPANDED_COLLECTIONS:
        for name, slug, color, price, sizes, description in products:
            variants = tuple(
                (size, color, price, stock)
                for size, stock in zip(sizes, (4, 8, 5, 0), strict=True)
            )
            yield category, category_slug, name, f"demo-{slug}", description, variants


class Command(BaseCommand):
    help = (
        "Create demonstration products and initialize stock for newly created variants."
    )

    def add_arguments(self, parser):
        parser.add_argument("--commercial-gallery", action="store_true")
        parser.add_argument(
            "--expanded",
            action="store_true",
            help="Include the 24-style development catalog.",
        )

    def handle(self, *args, **options):
        expanded = options["expanded"]
        if expanded and not settings.DEBUG:
            raise CommandError("The expanded demo catalog requires DJANGO_DEBUG=true.")
        products = (*PRODUCTS, *expanded_products()) if expanded else PRODUCTS
        created = 0
        for category_name, category_slug, name, slug, description, variants in products:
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
                            is_featured=slug in (FEATURED_PRODUCTS | EXPANDED_FEATURED),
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
