from decimal import Decimal

import pytest
from django.urls import reverse

from shop.models import Cart, Order, Product
from shop.services import checkout, transition_order, update_cart

pytestmark = pytest.mark.django_db


@pytest.fixture
def staff(django_user_model):
    return django_user_model.objects.create_user("manager", is_staff=True)


def test_dashboard_rejects_customers_and_manages_account(client, staff, django_user_model):
    buyer = django_user_model.objects.create_user("buyer")
    change = reverse("dashboard_customer_change", args=[buyer.pk])
    assert client.get(reverse("dashboard")).status_code == 302
    client.force_login(buyer)
    for route in ("dashboard", "dashboard_products", "dashboard_orders", "dashboard_customers"):
        assert client.get(reverse(route)).status_code == 403
    assert client.post(change, {"active": "0"}).status_code == 403
    client.force_login(staff)
    assert client.post(reverse("dashboard_customer_change", args=[staff.pk]), {"active": "0"}).status_code == 404
    assert client.post(change, {"active": "0"}).status_code == 302
    buyer.refresh_from_db()
    assert not buyer.is_active
    client.post(change, {"active": "1"})
    buyer.refresh_from_db()
    assert buyer.is_active


def test_admin_product_updates_analytics_and_retirement(client, staff, django_user_model):
    client.force_login(staff)
    data = {"name": "Notebook", "description": "Bound", "category": "textbooks", "price": "12.50", "stock": 9}
    assert client.post(reverse("dashboard_product_new"), data).status_code == 302
    product = Product.objects.get()
    buyer = django_user_model.objects.create_user("buyer")
    for qty in (2, 1):
        update_cart(buyer, product.pk, qty)
        order = checkout(buyer, Cart.objects.get(customer=buyer).checkout_key)
    transition_order(order.pk, Order.Status.CANCELLED)
    edit = reverse("dashboard_product_edit", args=[product.pk])
    assert client.get(edit).context["form"].initial["original_stock"] == 7
    assert client.post(edit, {**data, "stock": -1, "original_stock": 7}).status_code == 200
    stale = client.post(edit, {**data, "stock": 3, "original_stock": 9})
    assert b"Stock changed while you were editing" in stale.content
    result = client.post(edit, {
        **data, "stock": 3, "original_stock": 7, "price": "19.00", "category": "devices",
    })
    assert result.status_code == 302
    product.refresh_from_db()
    assert (product.stock, product.price, product.category) == (3, Decimal("19"), "devices")
    dashboard = client.get(reverse("dashboard"))
    assert dashboard.context["revenue"] == Decimal("25")
    assert dashboard.context["order_count"] == 2 and dashboard.context["placed_count"] == 1
    assert dashboard.context["top_products"][0]["sold"] == 2
    assert list(dashboard.context["low_stock"]) == [product]
    listed = client.get(reverse("dashboard_orders"), {"status": "cancelled"})
    assert list(listed.context["orders"]) == [order]
    assert client.post(reverse("dashboard_product_retire", args=[product.pk])).status_code == 302
    product.refresh_from_db()
    assert not product.active and order.items.get().unit_price == Decimal("12.50")

