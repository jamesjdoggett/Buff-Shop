from decimal import Decimal

import pytest
from django.core.exceptions import ValidationError
from django.urls import reverse

from shop.models import Cart, Order, Product
from shop.services import checkout, transition_order, update_cart

pytestmark = pytest.mark.django_db


@pytest.fixture
def customer(django_user_model):
    return django_user_model.objects.create_user("buyer")


@pytest.fixture
def product():
    return Product.objects.create(name="Buff Hat", category="apparel", price=20, stock=3)


def test_cart_access_and_quantity_validation(client, customer, product, django_user_model):
    url = reverse("cart_add", args=[product.pk])
    assert client.post(url, {"quantity": 1}).status_code == 302
    assert client.post(reverse("checkout")).url.startswith("/login/")
    assert not Cart.objects.exists()
    client.force_login(django_user_model.objects.create_user("staff", is_staff=True))
    assert client.post(url, {"quantity": 1}).status_code == 403
    client.force_login(customer)
    assert client.post(url, {"quantity": 0}).status_code == 302
    assert not Cart.objects.exists()
    client.post(url, {"quantity": 2})
    client.post(url, {"quantity": 2})
    assert Cart.objects.get().items.get().quantity == 2
    response = client.post(reverse("cart_change", args=[product.pk]), {"quantity": 4}, HTTP_HX_REQUEST="true")
    assert b"That quantity is unavailable" in response.content
    assert Cart.objects.get().items.get().quantity == 2
    client.post(reverse("cart_change", args=[product.pk]), {"quantity": 0})
    assert not Cart.objects.get().items.exists()


def test_checkout_is_atomic_when_stock_falls(customer, product):
    other = Product.objects.create(name="Cable", category="devices", price=5, stock=1)
    update_cart(customer, product.pk, 2)
    update_cart(customer, other.pk, 1)
    Product.objects.filter(pk=other.pk).update(stock=0)
    cart = Cart.objects.get(customer=customer)
    with pytest.raises(ValidationError, match="Insufficient stock"):
        checkout(customer, cart.checkout_key)
    product.refresh_from_db()
    assert product.stock == 3 and not Order.objects.exists() and cart.items.count() == 2


def test_checkout_retry_price_preservation_and_cancel(customer, product):
    update_cart(customer, product.pk, 2)
    key = Cart.objects.get(customer=customer).checkout_key
    order = checkout(customer, key)
    assert checkout(customer, key).pk == order.pk
    assert Order.objects.count() == 1 and order.status == Order.Status.PLACED
    product.refresh_from_db()
    assert product.stock == 1
    product.price = Decimal("25")
    product.active = False
    product.save()
    assert order.total == Decimal("40")
    transition_order(order.pk, Order.Status.CANCELLED)
    with pytest.raises(ValidationError):
        transition_order(order.pk, Order.Status.CANCELLED)
    product.refresh_from_db()
    assert product.stock == 3


def test_private_order_route_and_api(client, customer, product, django_user_model):
    update_cart(customer, product.pk, 1)
    order = checkout(customer, Cart.objects.get(customer=customer).checkout_key)
    private = reverse("order_detail", args=[order.pk])
    api = reverse("api_order", args=[order.pk])
    assert client.get(private).status_code == 302
    assert client.get(api).status_code == 403
    client.force_login(django_user_model.objects.create_user("other"))
    assert client.get(private).status_code == client.get(api).status_code == 404
    client.force_login(customer)
    assert order.pickup_passcode.encode() in client.get(private).content
    assert client.get(api).json()["status"] == Order.Status.PLACED


def test_pickup_requires_ready_order_and_matching_passcode(customer, product):
    update_cart(customer, product.pk, 1)
    order = checkout(customer, Cart.objects.get(customer=customer).checkout_key)
    with pytest.raises(ValidationError):
        transition_order(order.pk, Order.Status.PICKED_UP, order.pickup_passcode)
    transition_order(order.pk, Order.Status.PREPARING)
    transition_order(order.pk, Order.Status.READY)
    with pytest.raises(ValidationError, match="incorrect"):
        transition_order(order.pk, Order.Status.PICKED_UP, "wrong")
    transition_order(order.pk, Order.Status.PICKED_UP, order.pickup_passcode)
    order.refresh_from_db()
    assert order.status == Order.Status.PICKED_UP
    with pytest.raises(ValidationError):
        transition_order(order.pk, Order.Status.CANCELLED)

