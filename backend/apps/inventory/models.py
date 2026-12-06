from django.db import models


class Stock(models.Model):
    variant = models.OneToOneField(
        "catalog.Variant", on_delete=models.PROTECT, related_name="stock"
    )
    quantity = models.PositiveIntegerField(default=0)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name_plural = "stock"
        constraints = [
            models.CheckConstraint(
                condition=models.Q(quantity__gte=0), name="stock_nonnegative"
            ),
        ]

    def __str__(self):
        return str(self.variant)
