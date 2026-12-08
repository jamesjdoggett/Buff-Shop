from django.db.models import Q

from .models import Product


def catalog_products(query="", category=""):
    products = Product.objects.filter(active=True)
    if query:
        products = products.filter(Q(name__icontains=query) | Q(description__icontains=query))
    if category:
        products = products.filter(category=category)
    return products

