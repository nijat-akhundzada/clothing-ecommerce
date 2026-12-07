from django.core.management.base import BaseCommand, CommandError

from apps.orders.models import OrderStatus, PaymentMethod
from apps.payments.models import UNRESOLVED, Payment, PaymentStatus
from apps.payments.services import (
    confirm_existing_approval,
    reconcile_payment,
    require_provider,
)
from common.errors import AppError


class Command(BaseCommand):
    help = "Verify unresolved United Payment transactions without resending checkout."

    def add_arguments(self, parser):
        parser.add_argument("--limit", type=int, default=50)
        parser.add_argument("--after-id", type=int, default=0)
        parser.add_argument(
            "--confirm-approved",
            action="store_true",
            help="Confirm pending online orders with stored verified approvals. No provider calls.",
        )
        parser.add_argument(
            "--order-id",
            type=int,
            action="append",
            help="Restrict operation to the listed order. May be repeated.",
        )

    def handle(self, *args, **options):
        limit = options["limit"]
        if not 1 <= limit <= 1000:
            raise CommandError("Limit must be between 1 and 1000.")
        rows = Payment.objects.filter(pk__gt=options["after_id"])
        if options["order_id"]:
            rows = rows.filter(order_id__in=options["order_id"])
        if options["confirm_approved"]:
            orders = list(
                rows.filter(
                    status=PaymentStatus.APPROVED,
                    transaction_id__isnull=False,
                    order__payment_method=PaymentMethod.UNITED_PAYMENT,
                    order__status=OrderStatus.PENDING,
                )
                .order_by("id")
                .values_list("order_id", flat=True)[:limit]
            )
            for order_id in orders:
                payment, changed = confirm_existing_approval(order_id)
                if changed:
                    self.stdout.write(
                        f"Payment #{payment.pk}, order #{order_id}: CONFIRMED"
                    )
            return
        try:
            require_provider()
        except AppError as exc:
            raise CommandError(exc.detail) from None
        orders = list(
            rows.filter(status__in=UNRESOLVED)
            .order_by("id")
            .values_list("order_id", flat=True)[:limit]
        )
        for order_id in orders:
            payment = reconcile_payment(order_id)
            self.stdout.write(
                f"Payment #{payment.pk}, order #{order_id}: {payment.status}"
            )
