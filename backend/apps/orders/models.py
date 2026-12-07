from django.conf import settings
from django.db import models

from common.models import Timestamped


class OrderStatus(models.TextChoices):
    PENDING = "PENDING", "Pending"
    CONFIRMED = "CONFIRMED", "Confirmed"
    SHIPPED = "SHIPPED", "Shipped"
    DELIVERED = "DELIVERED", "Delivered"
    CANCELLED = "CANCELLED", "Cancelled"


class PaymentMethod(models.TextChoices):
    OFFLINE = "offline", "Offline"
    UNITED_PAYMENT = "united_payment", "United Payment"


class Order(Timestamped):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="orders"
    )
    status = models.CharField(
        max_length=12, choices=OrderStatus, default=OrderStatus.PENDING
    )
    payment_method = models.CharField(
        max_length=16, choices=PaymentMethod, default=PaymentMethod.OFFLINE
    )
    checkout_key = models.UUIDField(null=True, blank=True, editable=False)
    recipient_name = models.CharField(max_length=120)
    phone = models.CharField(max_length=32)
    address = models.CharField(max_length=500)
    total = models.DecimalField(max_digits=16, decimal_places=2)
    currency = models.CharField(max_length=3, default="AZN")

    class Meta:
        permissions = [("fulfill_order", "Can fulfill and cancel orders")]
        indexes = [
            models.Index(fields=("user", "-created_at"), name="order_user_created"),
            models.Index(fields=("status", "-created_at"), name="order_status_created"),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=("user", "checkout_key"), name="unique_customer_checkout_key"
            ),
            models.CheckConstraint(
                condition=models.Q(payment_method="offline", checkout_key__isnull=True)
                | models.Q(payment_method="united_payment", checkout_key__isnull=False),
                name="online_order_requires_checkout_key",
            ),
            models.CheckConstraint(
                condition=models.Q(total__gte=0), name="order_total_nonnegative"
            ),
            models.CheckConstraint(
                condition=models.Q(status__in=OrderStatus.values),
                name="order_status_valid",
            ),
            models.CheckConstraint(
                condition=models.Q(currency="AZN"), name="order_currency_azn"
            ),
        ]

    def __str__(self):
        return f"Order #{self.pk}"


class OrderItemQuerySet(models.QuerySet):
    def update(self, **kwargs):
        raise TypeError("Order items are immutable.")

    def delete(self):
        raise TypeError("Order items are immutable.")


class OrderItem(models.Model):
    order = models.ForeignKey(Order, on_delete=models.PROTECT, related_name="items")
    variant = models.ForeignKey("catalog.Variant", on_delete=models.PROTECT)
    product_name = models.CharField(max_length=160)
    size = models.CharField(max_length=16)
    color = models.CharField(max_length=32)
    unit_price = models.DecimalField(max_digits=12, decimal_places=2)
    quantity = models.PositiveSmallIntegerField()
    line_total = models.DecimalField(max_digits=16, decimal_places=2)
    objects = OrderItemQuerySet.as_manager()

    class Meta:
        ordering = ("variant_id",)
        constraints = [
            models.UniqueConstraint(
                fields=("order", "variant"), name="unique_order_variant"
            ),
            models.CheckConstraint(
                condition=models.Q(quantity__range=(1, 99)), name="order_quantity_range"
            ),
            models.CheckConstraint(
                condition=models.Q(unit_price__gte=0), name="order_price_nonnegative"
            ),
            models.CheckConstraint(
                condition=models.Q(line_total__gte=0),
                name="order_line_total_nonnegative",
            ),
        ]

    def save(self, *args, **kwargs):
        if not self._state.adding or self.pk is not None:
            raise TypeError("Order items are immutable.")
        kwargs["force_insert"] = True
        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise TypeError("Order items are immutable.")
