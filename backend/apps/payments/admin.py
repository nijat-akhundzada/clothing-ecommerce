from django.contrib import admin, messages
from unfold.admin import ModelAdmin

from common.errors import AppError

from .models import Payment
from .services import reconcile_payment


@admin.register(Payment)
class PaymentAdmin(ModelAdmin):
    list_display = (
        "id",
        "order",
        "status",
        "amount",
        "currency",
        "transaction_id",
        "updated_at",
    )
    list_filter = ("status",)
    search_fields = ("=order__id", "=merchant_id", "=transaction_id")
    list_select_related = ("order",)
    readonly_fields = (
        "order",
        "merchant_id",
        "status",
        "amount",
        "currency",
        "provider_units",
        "transaction_id",
        "provider_status",
        "created_at",
        "updated_at",
    )
    fields = readonly_fields
    actions = ("reconcile",)

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_reconcile_permission(self, request):
        return self.has_view_permission(request) and request.user.has_perm(
            "payments.reconcile_payment"
        )

    @admin.action(permissions=["reconcile"], description="Verify selected payments")
    def reconcile(self, request, queryset):
        for order_id in queryset.order_by("id").values_list("order_id", flat=True):
            try:
                payment = reconcile_payment(order_id)
            except AppError as exc:
                self.message_user(request, exc.detail, level=messages.ERROR)
            else:
                self.message_user(
                    request, f"Order #{order_id}: {payment.get_status_display()}"
                )
