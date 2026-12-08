import json
import os
import re
from urllib.request import Request, urlopen

from django import forms
from django.shortcuts import render
from django.views.decorators.http import require_http_methods

from .access import has_role
from .catalog import catalog_products
from .models import Order, Product

ORDER_QUESTION = re.compile(r"(?:what is the )?(?:status (?:of )?(?:my )?)?order\s+#?([0-9]{1,18})(?: status)?[?.]?", re.I)
CATALOG_QUESTION = re.compile(r"(?:search(?: for)?|find|show(?: me)?|do you sell)\s+(.+?)[?.]?", re.I)


class QuestionForm(forms.Form):
    question = forms.CharField(
        max_length=200,
        widget=forms.TextInput(attrs={"placeholder": "Find Buff hoodie or Order #1 status"}),
    )


def recommend_product(query, products):
    key = os.getenv("OPENAI_API_KEY")
    model = os.getenv("OPENAI_MODEL")
    if not key or not model or len(products) < 2:
        return None
    data = {
        "model": model,
        "messages": [
            {"role": "system", "content": "Select the best matching product. Output only its ID as an integer."},
            {"role": "user", "content": json.dumps({
                "search": query,
                "products": [{"id": product.pk, "name": product.name} for product in products],
            })},
        ],
        "max_completion_tokens": 64,
    }
    try:
        request = Request(
            "https://api.openai.com/v1/chat/completions",
            data=json.dumps(data).encode(),
            headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
        )
        with urlopen(request, timeout=5) as response:
            result = json.load(response)
        selected = int(result["choices"][0]["message"]["content"].strip())
    except (OSError, KeyError, IndexError, TypeError, ValueError, AttributeError):
        return None
    return next((product.pk for product in products if product.pk == selected), None)


def answer(question, user):
    order_match = ORDER_QUESTION.fullmatch(question)
    if order_match:
        if not has_role(user, staff=False):
            return {"reply": "Log in with your customer account to look up an order."}
        order = Order.objects.filter(pk=int(order_match[1]), customer=user).first()
        if order is None:
            return {"reply": "That order could not be found in your account."}
        return {"reply": f"Order #{order.pk} is {order.get_status_display()}.", "order": order}

    catalog_match = CATALOG_QUESTION.fullmatch(question)
    if catalog_match:
        query = catalog_match[1].strip()
        category = next(
            (value for value, label in Product.Category.choices if query.casefold() == label.casefold()),
            "",
        )
        products = list(catalog_products("" if category else query, category)[:8])
        if products:
            return {
                "reply": "Here are the matching Buff Shop products.",
                "products": products,
                "recommended_id": recommend_product(query, products),
            }
        return {"reply": "No Buff Shop products match that search."}
    return {"reply": "I can search the Buff Shop catalog or check the status of an order in your account."}


@require_http_methods(["GET", "HEAD", "POST"])
def chat(request):
    form = QuestionForm(request.POST if request.method == "POST" else None)
    result = answer(form.cleaned_data["question"], request.user) if form.is_valid() else {}
    return render(request, "shop/assistant.html", {"form": form, **result})

