from decimal import Decimal

from django import forms
from django.contrib import messages
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import DecimalField, ExpressionWrapper, F, Sum
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import (
    require_http_methods,
    require_POST,
    require_safe,
)

from .models import Order, OrderItem, Product
from .services import NEXT_STATUS, transition_order


class ProductForm(forms.ModelForm):
    original_stock = forms.IntegerField(widget=forms.HiddenInput, required=False)

    class Meta:
        model = Product
        fields = ["name", "description", "category", "price", "stock"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance.pk:
            self.fields["original_stock"].required = True
            self.initial["original_stock"] = self.instance.stock

    def clean_original_stock(self):
        original_stock = self.cleaned_data["original_stock"]
        if self.instance.pk and original_stock != self.instance.stock:
            raise forms.ValidationError("Stock changed while you were editing. Reload and try again.")
        return original_stock


class StatusForm(forms.Form):
    status = forms.ChoiceField(choices=Order.Status.choices)
    passcode = forms.CharField(max_length=12, required=False)


class AccountStatusForm(forms.Form):
    active = forms.TypedChoiceField(choices=[("1", "Enable"), ("0", "Disable")], coerce=lambda value: value == "1")


@require_safe
def home(request):
    sold = OrderItem.objects.exclude(order__status=Order.Status.CANCELLED)
    line_total = ExpressionWrapper(F("unit_price") * F("quantity"), output_field=DecimalField())
    return render(request, "dashboard/home.html", {
        "revenue": sold.aggregate(total=Sum(line_total, default=Decimal("0")))["total"],
        "order_count": Order.objects.count(),
        "placed_count": Order.objects.filter(status=Order.Status.PLACED).count(),
        "top_products": sold.values("product_id", "product__name").annotate(
            sold=Sum("quantity"),
        ).order_by("-sold", "product__name", "product_id")[:5],
        "low_stock": Product.objects.filter(active=True, stock__lt=5).order_by("stock", "name", "pk"),
    })


@require_safe
def products(request):
    return render(request, "dashboard/products.html", {"products": Product.objects.all()})


@require_http_methods(["GET", "HEAD", "POST"])
@transaction.atomic
def edit_product(request, product_id=None):
    product = get_object_or_404(Product, pk=product_id) if product_id is not None else None
    form = ProductForm(request.POST if request.method == "POST" else None, instance=product)
    if form.is_valid():
        if product is None:
            form.save()
        else:
            product.save(update_fields=[field for field in form.changed_data if field in form.Meta.fields])
        messages.success(request, "Product saved.")
        return redirect("dashboard_products")
    return render(request, "dashboard/product_form.html", {"form": form, "product": product})


@require_POST
def retire_product(request, product_id):
    product = get_object_or_404(Product, pk=product_id)
    Product.objects.filter(pk=product.pk).update(active=False)
    messages.success(request, "Product retired.")
    return redirect("dashboard_products")


@require_safe
def orders(request):
    records = Order.objects.select_related("customer").prefetch_related("items")
    status = request.GET.get("status", "")
    if status in Order.Status.values:
        records = records.filter(status=status)
    return render(request, "dashboard/orders.html", {
        "orders": records, "statuses": Order.Status.choices, "status": status,
    })


@require_safe
def order_page(request, order_id):
    order = get_object_or_404(
        Order.objects.select_related("customer").prefetch_related("items"), pk=order_id,
    )
    next_status = NEXT_STATUS.get(order.status)
    return render(request, "dashboard/order.html", {
        "order": order, "next_status": next_status, "pickup": next_status == Order.Status.PICKED_UP,
    })


@require_POST
def change_order(request, order_id):
    get_object_or_404(Order, pk=order_id)
    form = StatusForm(request.POST)
    if form.is_valid():
        try:
            transition_order(order_id, form.cleaned_data["status"], form.cleaned_data["passcode"])
        except ValidationError as exc:
            messages.error(request, exc.messages[0])
        else:
            messages.success(request, "Order status updated.")
    else:
        messages.error(request, "Enter a valid status and pickup passcode.")
    return redirect("dashboard_order", order_id=order_id)


@require_safe
def customers(request):
    people = get_user_model().objects.filter(is_staff=False).order_by("username")
    return render(request, "dashboard/customers.html", {"customers": people})


@require_POST
def change_customer(request, customer_id):
    customer = get_object_or_404(get_user_model(), pk=customer_id, is_staff=False)
    form = AccountStatusForm(request.POST)
    if form.is_valid():
        get_user_model().objects.filter(pk=customer.pk, is_staff=False).update(
            is_active=form.cleaned_data["active"],
        )
        messages.success(request, "Customer account updated.")
    else:
        messages.error(request, "Choose a valid account status.")
    return redirect("dashboard_customers")

