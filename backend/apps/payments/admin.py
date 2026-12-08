from django.contrib import admin
from unfold.admin import ModelAdmin

from .models import Payment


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
    search_fields = ("=order__id", "=transaction_id")
    list_select_related = ("order",)
    readonly_fields = (
        "order",
        "status",
        "amount",
        "currency",
        "transaction_id",
        "created_at",
        "updated_at",
    )
    fields = readonly_fields
    actions = None

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def has_change_permission(self, request, obj=None):
        return False
