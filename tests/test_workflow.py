from io import StringIO

import pytest
from django.core.management import call_command
from django.test import Client
from django.urls import reverse

from shop.models import Order, Product

pytestmark = pytest.mark.django_db


def test_demo_data_is_repeatable(django_user_model):
    call_command("seed_demo", stdout=StringIO())
    stock = dict(Product.objects.values_list("pk", "stock"))
    call_command("seed_demo", stdout=StringIO())
    assert django_user_model.objects.count() == 3
    assert django_user_model.objects.filter(is_staff=True).count() == 1
    assert Product.objects.count() == 6
    assert set(Product.objects.values_list("category", flat=True)) == set(Product.Category.values)
    assert Product.objects.filter(stock__lt=5).count() >= 2
    assert dict(Product.objects.values_list("pk", "stock")) == stock
    assert list(Order.objects.order_by("pk").values_list("status", flat=True)) == Order.Status.values
    assert Order.objects.filter(items__isnull=False).count() == 5
    assert Order.objects.values("pickup_passcode").distinct().count() == 5


def test_customer_order_workflow_with_csrf_and_staff_pickup(django_user_model):
    staff = Client()
    staff.force_login(django_user_model.objects.create_user("clerk", is_staff=True))
    customer = Client(enforce_csrf_checks=True)
    password = "Magazine-Buy-615!Demo"
    customer.get(reverse("register"))
    csrf = customer.cookies["csrftoken"].value
    result = customer.post(reverse("register"), {
        "username": "student", "password1": password, "password2": password,
        "csrfmiddlewaretoken": csrf,
    })
    assert result.url == reverse("login")
    assert customer.post(reverse("login"), {
        "username": "student", "password": password, "csrfmiddlewaretoken": csrf,
    }).status_code == 302
    csrf = customer.cookies["csrftoken"].value
    product = Product.objects.create(name="Course notes", category="textbooks", stock=3, price="12.75")
    assert b"Course notes" in customer.get(reverse("catalog"), {"q": "notes"}).content
    add_url = reverse("cart_add", args=[product.pk])
    assert customer.post(add_url, {"quantity": 1}).status_code == 403
    assert customer.post(add_url, {"quantity": 1, "csrfmiddlewaretoken": csrf}).status_code == 302
    update_url = reverse("cart_change", args=[product.pk])
    result = customer.post(
        update_url, {"quantity": 2, "csrfmiddlewaretoken": csrf}, HTTP_HX_REQUEST="true",
    )
    assert b"Cart subtotal $25.50" in result.content
    cart_page = customer.get(reverse("cart"))
    assert b"Payment is due at pickup" in cart_page.content
    confirmation = customer.post(reverse("checkout"), {
        "checkout_key": cart_page.context["cart"].checkout_key, "csrfmiddlewaretoken": csrf,
    }, follow=True)
    order = Order.objects.get()
    assert b"Order #" in confirmation.content and order.pickup_passcode.encode() in confirmation.content
    assert b"Your cart is empty" in customer.get(reverse("cart")).content
    product.refresh_from_db()
    assert product.stock == 1

    detail = reverse("dashboard_order", args=[order.pk])
    change = reverse("dashboard_order_change", args=[order.pk])
    assert order.pickup_passcode.encode() not in staff.get(detail).content
    for status in (Order.Status.PREPARING, Order.Status.READY):
        assert staff.post(change, {"status": status}).url == detail
    ready = customer.get(reverse("order_history"))
    assert b"Ready for Pick Up" in ready.content
    wrong = staff.post(change, {"status": Order.Status.PICKED_UP, "passcode": "bad"}, follow=True)
    assert b"The pickup passcode is incorrect" in wrong.content
    order.refresh_from_db()
    assert order.status == Order.Status.READY
    assert staff.post(change, {"status": Order.Status.PICKED_UP, "passcode": order.pickup_passcode}).url == detail
    receipt = customer.get(reverse("order_detail", args=[order.pk]))
    for value in (b"Picked Up", b"Itemized receipt", b"Course notes", b"$25.50"):
        assert value in receipt.content

