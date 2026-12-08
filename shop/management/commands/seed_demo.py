import uuid
from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.db.models import F
from django.utils import timezone

from shop.models import Order, OrderItem, Product
from shop.services import NEXT_STATUS, new_passcode, transition_order

ACCOUNTS = [
    ("demo_admin", "BuffDemo-Admin4360!", True),
    ("demo_alex", "BuffDemo-Alex4360!", False),
    ("demo_jordan", "BuffDemo-Jordan4360!", False),
]
PRODUCTS = [
    ("Principles of Management", "Management concepts and case studies.", "textbooks", "64.99", 9),
    ("Introduction to Data Analytics", "An introductory guide with practical exercises.", "textbooks", "79.00", 3),
    ("Buff Campus Hoodie", "Maroon fleece hoodie with a campus wordmark.", "apparel", "42.00", 14),
    ("Buff Classic Cap", "Adjustable maroon cap.", "apparel", "18.50", 4),
    ("USB-C Charger", "Compact 30-watt wall charger.", "devices", "24.99", 10),
    ("Scientific Calculator", "Handheld calculator for campus coursework.", "devices", "31.50", 8),
]


class Command(BaseCommand):
    help = "Create local demonstration accounts, products, and historical orders."

    @transaction.atomic
    def handle(self, *args, **options):
        users = []
        user_model = get_user_model()
        for username, password, staff in ACCOUNTS:
            user, created = user_model.objects.get_or_create(
                username=username, defaults={"is_staff": staff},
            )
            if created:
                user.set_password(password)
                user.save(update_fields=["password"])
            elif user.is_staff != staff or not user.check_password(password):
                raise CommandError(f"Demo username is already in use: {username}")
            users.append(user)

        products = []
        for name, description, category, price, stock in PRODUCTS:
            product = Product.objects.filter(name=name, category=category).first()
            if product is None:
                product = Product.objects.create(
                    name=name, description=description, category=category,
                    price=Decimal(price), stock=stock,
                )
            products.append(product)

        for index, target in enumerate(Order.Status.values):
            key = uuid.uuid5(uuid.NAMESPACE_URL, f"buff-shop-cidm4360-demo-order-{index}")
            if Order.objects.filter(checkout_key=key).exists():
                continue
            product = products[index]
            updated = Product.objects.filter(pk=product.pk, stock__gte=1).update(stock=F("stock") - 1)
            if not updated:
                raise CommandError(f"Insufficient stock to seed an order for {product.name}.")
            order = Order.objects.create(
                customer=users[1 + index % 2], checkout_key=key, pickup_passcode=new_passcode(),
            )
            OrderItem.objects.create(
                order=order, product=product, product_name=product.name,
                unit_price=product.price, quantity=1,
            )
            Order.objects.filter(pk=order.pk).update(
                created_at=timezone.now() - timedelta(days=index + 1),
            )
            status = Order.Status.PLACED
            while status != target:
                status = Order.Status.CANCELLED if target == Order.Status.CANCELLED else NEXT_STATUS[status]
                transition_order(order.pk, status, order.pickup_passcode)

        self.stdout.write(self.style.SUCCESS("Buff Shop demonstration data is ready."))

