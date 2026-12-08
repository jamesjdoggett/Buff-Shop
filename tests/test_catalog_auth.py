import pytest
from django.urls import reverse

from shop.models import Product

pytestmark = pytest.mark.django_db


def test_register_login_logout_and_disabled_account(client, django_user_model):
    credentials = {"username": "student", "password": "Campus-Receipt-993!"}
    assert client.post(reverse("register"), {
        "username": credentials["username"],
        "password1": credentials["password"],
        "password2": credentials["password"],
        "is_staff": True,
    }).status_code == 302
    customer = django_user_model.objects.get(username="student")
    assert not customer.is_staff and customer.check_password(credentials["password"])
    assert client.post(reverse("login"), credentials).status_code == 302
    assert client.get(reverse("logout")).status_code == 405
    assert client.post(reverse("logout")).status_code == 302
    customer.is_active = False
    customer.save()
    assert client.post(reverse("login"), credentials).status_code == 200
    assert "_auth_user_id" not in client.session


def test_catalog_and_api_filter_active_products(client):
    Product.objects.create(name="USB Cable", category="devices", price=10)
    Product.objects.create(name="Old Cable", category="devices", price=5, active=False)
    Product.objects.create(name="Cable Design", category="textbooks", price=35)
    params = {"q": "cable", "category": "devices"}
    page = client.get(reverse("catalog"), params)
    assert b"USB Cable" in page.content
    assert b"Old Cable" not in page.content and b"Cable Design" not in page.content
    assert [product["name"] for product in client.get(reverse("api_products"), params).json()] == [
        "USB Cable",
    ]

