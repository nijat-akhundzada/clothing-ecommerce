from django import forms
from django.contrib import admin, messages
from django.core.exceptions import PermissionDenied
from django.shortcuts import get_object_or_404, redirect
from django.template.response import TemplateResponse
from django.urls import path, reverse
from django.utils.html import format_html
from unfold.admin import ModelAdmin
from unfold.widgets import UnfoldAdminIntegerFieldWidget

from common.errors import AppError

from .models import Stock
from .services import MAX_STOCK, adjust_stock


class AdjustmentForm(forms.Form):
    delta = forms.IntegerField(
        label="Quantity change",
        min_value=-MAX_STOCK,
        max_value=MAX_STOCK,
        help_text="Use a positive number to add units or a negative number to remove them.",
        widget=UnfoldAdminIntegerFieldWidget,
    )


@admin.register(Stock)
class StockAdmin(ModelAdmin):
    list_display = ("variant", "quantity", "updated_at", "adjustment")
    list_select_related = ("variant__product",)
    search_fields = ("variant__product__name", "variant__size", "variant__color")
    list_filter = ("variant__product__category",)
    readonly_fields = ("variant", "quantity", "updated_at", "adjustment")
    list_per_page = 25
    actions = None

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    @admin.display(description="Stock adjustment")
    def adjustment(self, stock):
        url = reverse("admin:inventory_stock_adjust", args=[stock.pk])
        return format_html('<a href="{}">Adjust stock</a>', url)

    def get_urls(self):
        return [
            path(
                "<int:stock_id>/adjust/",
                self.admin_site.admin_view(self.adjust_view),
                name="inventory_stock_adjust",
            ),
            *super().get_urls(),
        ]

    def adjust_view(self, request, stock_id):
        if not request.user.has_perm("inventory.change_stock"):
            raise PermissionDenied
        stock = get_object_or_404(self.get_queryset(request), pk=stock_id)
        form = AdjustmentForm(request.POST if request.method == "POST" else None)
        if request.method == "POST" and form.is_valid():
            try:
                updated = adjust_stock(stock.variant_id, form.cleaned_data["delta"])
            except AppError as exc:
                form.add_error("delta", exc.detail)
            else:
                self.message_user(
                    request,
                    f"Stock adjusted to {updated.quantity} units.",
                    messages.SUCCESS,
                )
                return redirect("admin:inventory_stock_changelist")
        return TemplateResponse(
            request,
            "admin/inventory/stock/adjust.html",
            {
                **self.admin_site.each_context(request),
                "opts": self.model._meta,
                "title": "Adjust stock",
                "stock": stock,
                "form": form,
            },
        )
