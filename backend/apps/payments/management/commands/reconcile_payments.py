from django.core.management.base import BaseCommand, CommandError

from apps.payments.models import UNRESOLVED, Payment
from apps.payments.services import reconcile_payment, require_provider
from common.errors import AppError


class Command(BaseCommand):
    help = "Verify unresolved United Payment transactions without resending checkout."

    def add_arguments(self, parser):
        parser.add_argument("--limit", type=int, default=50)
        parser.add_argument("--after-id", type=int, default=0)

    def handle(self, *args, **options):
        limit = options["limit"]
        if not 1 <= limit <= 1000:
            raise CommandError("Limit must be between 1 and 1000.")
        try:
            require_provider()
        except AppError as exc:
            raise CommandError(exc.detail) from None
        orders = list(
            Payment.objects.filter(status__in=UNRESOLVED, pk__gt=options["after_id"])
            .order_by("id")
            .values_list("order_id", flat=True)[:limit]
        )
        for order_id in orders:
            payment = reconcile_payment(order_id)
            self.stdout.write(
                f"Payment #{payment.pk}, order #{order_id}: {payment.status}"
            )
