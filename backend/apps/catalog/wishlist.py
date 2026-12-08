from django.urls import path
from drf_spectacular.utils import extend_schema
from rest_framework import generics
from rest_framework.response import Response

from .api import ProductSerializer
from .services import add_wish, list_wishes, remove_wish


class WishlistView(generics.ListAPIView):
    serializer_class = ProductSerializer
    pagination_class = None

    def get_queryset(self):
        return list_wishes(self.request.user)


class WishlistItemView(generics.GenericAPIView):
    @extend_schema(request=None, responses={204: None})
    def put(self, request, product_id: int):
        add_wish(request.user, product_id)
        return Response(status=204)

    @extend_schema(responses={204: None})
    def delete(self, request, product_id: int):
        remove_wish(request.user, product_id)
        return Response(status=204)


urlpatterns = [
    path("wishlist/", WishlistView.as_view()),
    path("wishlist/<int:product_id>/", WishlistItemView.as_view()),
]
