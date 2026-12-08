import io
import json
from urllib.error import URLError

import pytest
from django.test import Client
from django.urls import reverse

from shop.models import Order, Product

pytestmark = pytest.mark.django_db


def ask(client, question):
    return client.post(reverse("assistant"), {"question": question}).content


def test_customer_can_open_assistant_from_navigation_and_use_form(django_user_model, monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    customer = django_user_model.objects.create_user("student")
    product = Product.objects.create(name="Scientific Calculator", category="devices", price="31.50", stock=4)
    order = Order.objects.create(
        customer=customer, status=Order.Status.READY, pickup_passcode="DEMO12345678",
    )
    client = Client(enforce_csrf_checks=True)
    client.force_login(customer)

    assistant_url = reverse("assistant")
    catalog = client.get(reverse("catalog"))
    assert f'<a href="{assistant_url}">Shop assistant</a>' in catalog.text
    assistant = client.get(assistant_url)
    assert assistant.status_code == 200
    assert '<h1>Shop assistant</h1>' in assistant.text
    assert 'name="question"' in assistant.text
    assert client.post(assistant_url, {"question": "Find calculator"}).status_code == 403

    csrf = client.cookies["csrftoken"].value
    search = client.post(assistant_url, {"question": "Find calculator", "csrfmiddlewaretoken": csrf})
    assert search.status_code == 200
    assert product.name in search.text
    assert "$31.50" in search.text and "4 available" in search.text
    assert '?q=Scientific%20Calculator' in search.text
    natural_search = client.post(assistant_url, {
        "question": "Do you have calculators in stock?", "csrfmiddlewaretoken": csrf,
    })
    assert product.name in natural_search.text

    status = client.post(assistant_url, {
        "question": f"Is my order #{order.pk} ready?", "csrfmiddlewaretoken": csrf,
    })
    assert status.status_code == 200
    assert f"Order #{order.pk} is Ready for Pick Up." in status.text
    assert reverse("order_detail", args=[order.pk]) in status.text


def test_assistant_catalog_fallback_and_scope(client, monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    Product.objects.create(name="Buff Hat", category="apparel", price=20)
    Product.objects.create(name="Buff Shirt", category="apparel", price=24)
    Product.objects.create(name="Buff Old Shirt", category="apparel", price=15, active=False)
    result = ask(client, "Find Buff Apparel")
    assert b"Buff Hat" in result and b"Buff Old Shirt" not in result
    assert b"I can search the Buff Shop catalog" in ask(client, "Write a poem")


def test_assistant_order_status_is_private(client, django_user_model):
    owner = django_user_model.objects.create_user("owner")
    order = Order.objects.create(customer=owner, pickup_passcode="DEMO12345678")
    question = f"Order #{order.pk} status"
    assert b"Log in" in ask(client, question)
    client.force_login(django_user_model.objects.create_user("other"))
    assert b"could not be found" in ask(client, question)
    client.force_login(owner)
    result = ask(client, question)
    assert b"is Placed" in result and order.pickup_passcode.encode() not in result
    assert b"Include the order number" in ask(client, "Where is my order?")


def test_assistant_provider_returns_only_catalog_selection(client, monkeypatch):
    product = Product.objects.create(name="Buff Hat", category="apparel", price=20)
    Product.objects.create(name="Buff Shirt", category="apparel", price=24)
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    monkeypatch.setenv("OPENAI_MODEL", "test-model")

    def success(request, timeout):
        payload = json.loads(request.data)
        assert payload["model"] == "test-model"
        return io.BytesIO(json.dumps({
            "choices": [{"message": {"content": str(product.pk)}}],
        }).encode())

    def failure(request, timeout):
        raise URLError("offline")

    monkeypatch.setattr("shop.assistant.urlopen", success)
    assert b"Suggested match" in ask(client, "Find Buff Apparel")
    monkeypatch.setattr("shop.assistant.urlopen", failure)
    result = ask(client, "Find Buff Apparel")
    assert b"Buff Hat" in result and b"Suggested match" not in result

