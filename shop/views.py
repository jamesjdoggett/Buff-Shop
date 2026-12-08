from django.contrib.auth.forms import UserCreationForm
from django.shortcuts import redirect, render
from django.views.decorators.http import require_http_methods, require_safe

from .catalog import catalog_products
from .models import Product


@require_safe
def catalog(request):
    query = request.GET.get("q", "").strip()
    category = request.GET.get("category", "")
    return render(request, "shop/catalog.html", {
        "products": catalog_products(query, category),
        "categories": Product.Category.choices,
        "query": query,
        "category": category,
    })


@require_http_methods(["GET", "HEAD", "POST"])
def register(request):
    if request.user.is_authenticated:
        return redirect("catalog")
    form = UserCreationForm(request.POST if request.method == "POST" else None)
    if form.is_valid():
        form.save()
        return redirect("login")
    return render(request, "registration/form.html", {"form": form, "registration": True})

