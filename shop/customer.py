from django import forms
from django.contrib import messages
from django.core.exceptions import ValidationError
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST, require_safe

from . import services
from .access import customer_required
from .models import Cart, Order, Product


class CartQuantityForm(forms.Form):
    quantity = forms.IntegerField(min_value=0, max_value=2_147_483_647)


class CheckoutForm(forms.Form):
    checkout_key = forms.UUIDField()


def cart_context(customer):
    cart = Cart.objects.filter(customer=customer).first()
    items = list(cart.items.select_related("product").order_by("pk")) if cart else []
    return {"cart": cart, "items": items, "total": sum(item.subtotal for item in items)}


@customer_required
@require_safe
def cart_page(request):
    return render(request, "shop/cart.html", cart_context(request.user))


@customer_required
@require_POST
def cart_change(request, product_id, *, add=False):
    get_object_or_404(Product, pk=product_id)
    form = CartQuantityForm(request.POST)
    feedback = "Cart updated."
    error = False
    try:
        if not form.is_valid() or (add and form.cleaned_data["quantity"] == 0):
            raise ValidationError("Enter a valid quantity.")
        services.update_cart(request.user, product_id, form.cleaned_data["quantity"], add=add)
    except ValidationError as exc:
        feedback = exc.messages[0]
        error = True
    if request.headers.get("HX-Request") == "true" and not add:
        context = cart_context(request.user)
        return render(request, "shop/cart_items.html", {**context, "feedback": feedback, "error": error})
    (messages.error if error else messages.success)(request, feedback)
    return redirect("catalog" if add else "cart")


@customer_required
@require_POST
def place_order(request):
    form = CheckoutForm(request.POST)
    if not form.is_valid():
        messages.error(request, "Review your cart and try again.")
        return redirect("cart")
    try:
        order = services.checkout(request.user, form.cleaned_data["checkout_key"])
    except ValidationError as exc:
        messages.error(request, exc.messages[0])
        return redirect("cart")
    messages.success(request, f"Order #{order.pk} placed. Pay when you pick it up.")
    return redirect("order_detail", order_id=order.pk)


def customer_orders(customer):
    return Order.objects.filter(customer=customer).prefetch_related("items")


@customer_required
@require_safe
def order_history(request):
    return render(request, "shop/order_history.html", {"orders": customer_orders(request.user)})


@customer_required
@require_safe
def order_detail(request, order_id):
    order = get_object_or_404(customer_orders(request.user), pk=order_id)
    return render(request, "shop/order_detail.html", {"order": order})

