import pytest
from django.db import IntegrityError

from shop.models import Product


@pytest.mark.django_db
def test_product_rejects_negative_price():
    with pytest.raises(IntegrityError):
        Product.objects.create(name="Cable", category="devices", price=-1)

