from django.contrib.auth.validators import UnicodeUsernameValidator
from django.core.exceptions import ValidationError
from django.urls import path
from drf_spectacular.utils import extend_schema
from rest_framework import generics, serializers, status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework_simplejwt.serializers import (
    TokenObtainPairSerializer,
    TokenRefreshSerializer,
)
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

from common.serializers import StrictSerializer

from .models import User
from .services import register_customer


class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ("id", "username", "email")


class RegistrationSerializer(StrictSerializer):
    username = serializers.CharField(
        max_length=150, validators=[UnicodeUsernameValidator()]
    )
    email = serializers.EmailField(required=False, allow_blank=True)
    password = serializers.CharField(
        write_only=True, trim_whitespace=False, max_length=128
    )

    def create(self, validated_data):
        try:
            return register_customer(**validated_data)
        except ValidationError as exc:
            raise serializers.ValidationError({"password": exc.messages}) from None


class RegisterView(generics.GenericAPIView):
    authentication_classes = ()
    permission_classes = (AllowAny,)
    serializer_class = RegistrationSerializer

    @extend_schema(responses={201: UserSerializer})
    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        return Response(
            UserSerializer(serializer.save()).data, status=status.HTTP_201_CREATED
        )


class MeView(generics.RetrieveAPIView):
    serializer_class = UserSerializer

    def get_object(self):
        return self.request.user


class StrictTokenPair(TokenObtainPairSerializer, StrictSerializer):
    pass


class StrictTokenRefresh(TokenRefreshSerializer, StrictSerializer):
    pass


class LoginView(TokenObtainPairView):
    serializer_class = StrictTokenPair

    @extend_schema(
        request=TokenObtainPairSerializer, responses={200: TokenObtainPairSerializer}
    )
    def post(self, request, *args, **kwargs):
        return super().post(request, *args, **kwargs)


class RefreshView(TokenRefreshView):
    serializer_class = StrictTokenRefresh

    @extend_schema(
        request=TokenRefreshSerializer, responses={200: TokenRefreshSerializer}
    )
    def post(self, request, *args, **kwargs):
        return super().post(request, *args, **kwargs)


urlpatterns = [
    path("register/", RegisterView.as_view()),
    path("token/", LoginView.as_view()),
    path("token/refresh/", RefreshView.as_view()),
    path("me/", MeView.as_view()),
]
