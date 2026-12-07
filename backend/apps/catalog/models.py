from pathlib import Path
from uuid import uuid4

from django.core.exceptions import ValidationError
from django.db import models
from PIL import Image, UnidentifiedImageError

from common.models import Timestamped

IMAGE_EXTENSIONS = {"JPEG": ".jpg", "PNG": ".png", "WEBP": ".webp"}


def validate_image(upload):
    if upload.size > 5 * 1024 * 1024:
        raise ValidationError("Images must be 5 MB or smaller.")
    try:
        with Image.open(upload) as image:
            if image.format not in IMAGE_EXTENSIONS:
                raise ValidationError("Upload a JPEG, PNG or WebP image.")
            image.verify()
    except (UnidentifiedImageError, OSError, SyntaxError, Image.DecompressionBombError):
        raise ValidationError("Upload a valid JPEG, PNG or WebP image.") from None
    finally:
        upload.seek(0)


def product_image_path(instance, filename):
    # Derive the public extension from verified image content, never the supplied name.
    upload = instance.image.file
    with Image.open(upload) as image:
        extension = IMAGE_EXTENSIONS[image.format]
    upload.seek(0)
    return str(Path("products") / f"{uuid4().hex}{extension}")


class Category(Timestamped):
    name = models.CharField(max_length=100)
    slug = models.SlugField(max_length=120, unique=True)
    is_active = models.BooleanField(default=True)

    is_featured = models.BooleanField(default=False)
    collection_message = models.CharField(max_length=180, blank=True)

    class Meta:
        verbose_name_plural = "categories"

    def __str__(self):
        return self.name


class Product(Timestamped):
    category = models.ForeignKey(
        Category, on_delete=models.PROTECT, related_name="products"
    )
    name = models.CharField(max_length=160)
    slug = models.SlugField(max_length=180, unique=True)
    description = models.TextField()
    is_featured = models.BooleanField(default=False)
    image = models.ImageField(
        upload_to=product_image_path, validators=[validate_image], blank=True
    )
    is_active = models.BooleanField(default=True)

    def __str__(self):
        return self.name

    def clean(self):
        super().clean()
        if (
            self.pk
            and not Product.objects.filter(
                pk=self.pk, category_id=self.category_id
            ).exists()
        ):
            raise ValidationError({"category": "The category is fixed after creation."})


class VariantQuerySet(models.QuerySet):
    def bulk_create(self, *args, **kwargs):
        raise TypeError("Create variants through the catalog service.")


class Variant(Timestamped):
    product = models.ForeignKey(
        Product, on_delete=models.PROTECT, related_name="variants"
    )
    size = models.CharField(max_length=16)
    color = models.CharField(max_length=32)
    unit_price = models.DecimalField(max_digits=12, decimal_places=2)
    is_active = models.BooleanField(default=True)
    objects = VariantQuerySet.as_manager()

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=("product", "size", "color"), name="unique_product_size_color"
            ),
            models.CheckConstraint(
                condition=models.Q(unit_price__gte=0), name="variant_price_nonnegative"
            ),
        ]

    def __str__(self):
        return f"{self.product} · {self.size} / {self.color}"

    def normalize(self):
        self.size = self.size.strip().upper()
        self.color = self.color.strip().lower()

    def clean_fields(self, exclude=None):
        self.normalize()
        super().clean_fields(exclude)

    def clean(self):
        super().clean()
        if (
            self.pk
            and not Variant.objects.filter(
                pk=self.pk, product_id=self.product_id
            ).exists()
        ):
            raise ValidationError({"product": "The product is fixed after creation."})


class ProductImage(Timestamped):
    product = models.ForeignKey(
        Product, on_delete=models.CASCADE, related_name="images"
    )
    image = models.ImageField(upload_to=product_image_path, validators=[validate_image])
    alt_text = models.CharField(max_length=160, blank=True)
    position = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ("position", "id")


class Wish(Timestamped):
    user = models.ForeignKey("identity.User", on_delete=models.CASCADE)
    product = models.ForeignKey(
        Product, on_delete=models.CASCADE, related_name="wishes"
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=("user", "product"), name="unique_customer_wishlist_product"
            ),
        ]
