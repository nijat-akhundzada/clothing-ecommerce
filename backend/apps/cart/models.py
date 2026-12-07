from django.conf import settings
from django.db import models

from common.models import Timestamped


class Cart(Timestamped):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)


class CartItem(models.Model):
    cart = models.ForeignKey(Cart, on_delete=models.CASCADE, related_name="items")
    variant = models.ForeignKey("catalog.Variant", on_delete=models.PROTECT)
    quantity = models.PositiveSmallIntegerField()

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=("cart", "variant"), name="unique_cart_variant"
            ),
            models.CheckConstraint(
                condition=models.Q(quantity__range=(1, 99)), name="cart_quantity_range"
            ),
        ]
