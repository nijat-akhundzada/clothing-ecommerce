from uuid import uuid4

from django.db import models

from common.models import Timestamped


class PaymentStatus(models.TextChoices):
    NEW = "NEW", "Ready to start"
    STARTING = "STARTING", "Checkout claimed"
    PENDING = "PENDING", "Pending verification"
    UNKNOWN = "UNKNOWN", "Needs reconciliation"
    APPROVED = "APPROVED", "Paid"
    DECLINED = "DECLINED", "Declined"
    CANCELLED = "CANCELLED", "Cancelled"
    FAILED = "FAILED", "Failed"


UNRESOLVED = (PaymentStatus.STARTING, PaymentStatus.PENDING, PaymentStatus.UNKNOWN)
UNSUCCESSFUL = (PaymentStatus.DECLINED, PaymentStatus.CANCELLED, PaymentStatus.FAILED)


class Payment(Timestamped):
    order = models.OneToOneField(
        "orders.Order", on_delete=models.PROTECT, related_name="payment"
    )
    merchant_id = models.UUIDField(default=uuid4, unique=True, editable=False)
    transaction_id = models.PositiveBigIntegerField(unique=True, null=True, blank=True)
    amount = models.DecimalField(max_digits=16, decimal_places=2)
    provider_units = models.PositiveBigIntegerField()
    currency = models.CharField(max_length=3, default="AZN")
    status = models.CharField(
        max_length=12, choices=PaymentStatus, default=PaymentStatus.NEW
    )
    provider_status = models.CharField(max_length=24, blank=True)
    checkout_url = models.URLField(max_length=2048, blank=True)
    next_poll_at = models.DateTimeField(null=True, blank=True, editable=False)

    class Meta:
        permissions = [
            ("reconcile_payment", "Can reconcile payments with United Payment")
        ]
        indexes = [models.Index(fields=("status", "id"), name="payment_status_id")]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(amount__gt=0, provider_units__gt=0, currency="AZN"),
                name="payment_positive_azn",
            ),
            models.CheckConstraint(
                condition=models.Q(status__in=PaymentStatus.values),
                name="payment_status_valid",
            ),
            models.CheckConstraint(
                condition=~models.Q(status=PaymentStatus.APPROVED)
                | models.Q(transaction_id__isnull=False),
                name="paid_has_provider_transaction",
            ),
        ]

    def __str__(self):
        return f"Payment #{self.pk}"
