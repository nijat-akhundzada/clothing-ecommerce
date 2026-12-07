from django.contrib import admin, messages
from unfold.admin import ModelAdmin, TabularInline

from common.errors import AppError

from .models import Order, OrderItem, OrderStatus
from .services import can_fulfill, cancel_order, transition_order


class ReadOnlyAdmin(ModelAdmin):
    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


class OrderItemInline(TabularInline):
    model = OrderItem
    fields = readonly_fields = (
        "product_name",
        "size",
        "color",
        "unit_price",
        "quantity",
        "line_total",
    )
    extra = 0
    can_delete = False

    def has_add_permission(self, request, obj=None):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_view_permission(self, request, obj=None):
        return request.user.has_perm("orders.view_orderitem")


@admin.register(Order)
class OrderAdmin(ReadOnlyAdmin):
    list_display = (
        "id",
        "user",
        "status",
        "payment_method",
        "total",
        "currency",
        "created_at",
    )
    list_filter = ("status", "payment_method")
    search_fields = ("=id", "user__username", "recipient_name")
    list_select_related = ("user",)
    list_per_page = 25
    inlines = (OrderItemInline,)
    actions = ("confirm", "ship", "deliver", "cancel")

    def has_fulfill_permission(self, request):
        return self.has_view_permission(request) and can_fulfill(request.user)

    def _apply(self, request, queryset, target):
        for order_id in queryset.order_by("pk").values_list("pk", flat=True):
            try:
                if target == OrderStatus.CANCELLED:
                    cancel_order(request.user, order_id, customer_scope=False)
                else:
                    transition_order(request.user, order_id, target)
            except AppError as exc:
                self.message_user(
                    request, f"Order #{order_id} · {exc.detail}", messages.ERROR
                )
            else:
                self.message_user(
                    request, f"Order #{order_id} · {target.label}", messages.SUCCESS
                )

    @admin.action(permissions=["fulfill"], description="Confirm selected orders")
    def confirm(self, request, queryset):
        self._apply(request, queryset, OrderStatus.CONFIRMED)

    @admin.action(permissions=["fulfill"], description="Ship selected orders")
    def ship(self, request, queryset):
        self._apply(request, queryset, OrderStatus.SHIPPED)

    @admin.action(permissions=["fulfill"], description="Mark selected orders delivered")
    def deliver(self, request, queryset):
        self._apply(request, queryset, OrderStatus.DELIVERED)

    @admin.action(
        permissions=["fulfill"], description="Cancel selected orders and restore stock"
    )
    def cancel(self, request, queryset):
        self._apply(request, queryset, OrderStatus.CANCELLED)


@admin.register(OrderItem)
class OrderItemAdmin(ReadOnlyAdmin):
    list_display = ("order", "product_name", "size", "color", "quantity", "line_total")
    list_select_related = ("order",)
    search_fields = ("=order__id", "product_name")
    list_per_page = 25
