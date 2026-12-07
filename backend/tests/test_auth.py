import pytest
from django.contrib.auth import get_user_model

User = get_user_model()


@pytest.mark.django_db
def test_signup_login_me(api_client):
    signup = api_client.post(
        "/api/auth/signup/",
        {"email": "new@example.com", "password": "secret123"},
        format="json",
    )
    assert signup.status_code == 201
    assert "access" in signup.data
    assert signup.data["user"]["email"] == "new@example.com"

    login = api_client.post(
        "/api/auth/login/",
        {"email": "new@example.com", "password": "secret123"},
        format="json",
    )
    assert login.status_code == 200
    assert "access" in login.data

    api_client.credentials(HTTP_AUTHORIZATION=f"Bearer {login.data['access']}")
    me = api_client.get("/api/auth/me/")
    assert me.status_code == 200
    assert me.data["email"] == "new@example.com"


@pytest.mark.django_db
def test_login_rejects_bad_password(api_client, user):
    response = api_client.post(
        "/api/auth/login/",
        {"email": user.email, "password": "wrong"},
        format="json",
    )
    assert response.status_code == 401
