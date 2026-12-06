import logging
from unittest.mock import patch

import pytest
from django.db import OperationalError
from rest_framework.test import APIClient

pytestmark = pytest.mark.django_db


def test_health_and_schema(client):
    assert client.get("/health/").json() == {"status": "ok"}
    with patch(
        "common.http.connection.cursor",
        side_effect=OperationalError("private DB details"),
    ):
        response = client.get("/health/")
    assert response.status_code == 503
    assert response.json() == {"status": "unavailable"}
    schema = client.get("/api/schema/", HTTP_ACCEPT="application/vnd.oai.openapi+json")
    assert schema.status_code == 200
    assert "/api/v1/orders/checkout/" in schema.json()["paths"]
    assert client.get("/api/docs/").status_code == 200


def test_registration_login_refresh_and_me(django_user_model, caplog):
    api = APIClient()
    password = "Cr0chet-owl-clover!"
    credentials = {"username": "new-customer", "password": password}
    with caplog.at_level(logging.INFO, logger="clothing"):
        response = api.post("/api/v1/auth/register/", credentials, format="json")
        assert response.status_code == 201
        user = django_user_model.objects.get(pk=response.data["id"])
        assert user.check_password(password)
        assert not user.is_staff and not user.is_superuser
        assert api.get("/api/v1/auth/me/").json()["code"] == "not_authenticated"
        assert (
            api.post("/api/v1/auth/register/", credentials, format="json").status_code
            == 400
        )
        invalid = api.post(
            "/api/v1/auth/token/", {**credentials, "password": "wrong"}, format="json"
        )
        assert invalid.status_code == 401
        assert invalid.json()["code"] == "invalid_credentials"
        pair = api.post("/api/v1/auth/token/", credentials, format="json").json()
        refreshed = api.post(
            "/api/v1/auth/token/refresh/", {"refresh": pair["refresh"]}, format="json"
        )
        assert refreshed.status_code == 200
        api.credentials(HTTP_AUTHORIZATION=f"Bearer {refreshed.json()['access']}")
        assert api.get("/api/v1/auth/me/").json() == response.json()
    assert caplog.records
    for record in caplog.records:
        assert password not in str(record.__dict__)
        assert pair["refresh"] not in str(record.__dict__)
        assert pair["access"] not in str(record.__dict__)


@pytest.mark.parametrize(
    "extra", [{"is_staff": True}, {"is_superuser": True}, {"bogus": True}]
)
def test_registration_rejects_privilege_and_unknown_fields(client, extra):
    response = client.post(
        "/api/v1/auth/register/",
        {
            "username": "customer",
            "password": "Cr0chet-owl-clover!",
            **extra,
        },
        content_type="application/json",
    )
    assert response.status_code == 400
    assert response.json()["code"] == "validation_error"
    assert set(response.json()["fields"]) == extra.keys()


def test_registration_rejects_weak_password(client):
    response = client.post(
        "/api/v1/auth/register/",
        {
            "username": "customer",
            "password": "password",
        },
        content_type="application/json",
    )
    assert response.status_code == 400
    assert response.json()["fields"]["password"]


def test_invalid_jwt_and_extra_token_fields():
    api = APIClient()
    assert (
        api.post(
            "/api/v1/auth/token/refresh/", {"refresh": "invalid"}, format="json"
        ).json()["code"]
        == "invalid_token"
    )
    assert (
        api.post(
            "/api/v1/auth/token/refresh/",
            {"refresh": "invalid", "user_id": 1},
            format="json",
        ).status_code
        == 400
    )
    assert (
        api.get("/api/v1/auth/me/", HTTP_AUTHORIZATION="Bearer invalid").json()["code"]
        == "invalid_token"
    )
