from django.contrib import admin
from unfold.admin import ModelAdmin, TabularInline

from .models import Category, Product, ProductImage, Variant
from .services import save_category, save_product, save_variant


class CatalogAdmin(ModelAdmin):
    actions = None
    list_per_page = 25

    def get_readonly_fields(self, request, obj=None):
        return (self.parent_field,) if obj and self.parent_field else ()

    def save_model(self, request, obj, form, change):
        self.save_catalog_object(obj)


@admin.register(Category)
class CategoryAdmin(CatalogAdmin):
    parent_field = None
    save_catalog_object = staticmethod(save_category)
    list_display = ("name", "slug", "is_active", "is_featured")
    search_fields = ("name", "slug")
    list_filter = ("is_active",)

    def has_delete_permission(self, request, obj=None):
        return super().has_delete_permission(request, obj) and (
            obj is None or not obj.products.exists()
        )


class ProductImageInline(TabularInline):
    model = ProductImage
    fields = ("image", "alt_text", "position")
    extra = 0


@admin.register(Product)
class ProductAdmin(CatalogAdmin):
    def has_delete_permission(self, request, obj=None):
        return False

    parent_field = "category"
    inlines = (ProductImageInline,)
    save_catalog_object = staticmethod(save_product)
    list_display = ("name", "category", "is_active", "is_featured")
    search_fields = ("name", "slug")
    list_filter = ("category", "is_active")
    list_select_related = ("category",)
    prepopulated_fields = {"slug": ("name",)}


@admin.register(Variant)
class VariantAdmin(CatalogAdmin):
    def has_delete_permission(self, request, obj=None):
        return False

    parent_field = "product"
    save_catalog_object = staticmethod(save_variant)
    list_display = ("product", "size", "color", "unit_price", "is_active")
    search_fields = ("product__name", "size", "color")
    list_filter = ("is_active", "product__category")
    list_select_related = ("product",)
