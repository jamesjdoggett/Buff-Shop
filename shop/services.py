import secrets
import uuid

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import F

from .models import Cart, CartItem, Order, OrderItem, Product


@transaction.atomic
def update_cart(customer, product_id, quantity, *, add=False):
    cart, _ = Cart.objects.get_or_create(customer=customer)
    item = cart.items.filter(product_id=product_id).first()
    if quantity == 0 and not add:
        if item:
            item.delete()
    else:
        product = Product.objects.filter(pk=product_id, active=True).first()
        if add and item:
            quantity += item.quantity
        if not product or not 1 <= quantity <= product.stock:
            raise ValidationError("That quantity is unavailable. Check the current stock.")
        CartItem.objects.update_or_create(cart=cart, product=product, defaults={"quantity": quantity})
    cart.checkout_key = uuid.uuid4()
    cart.save(update_fields=["checkout_key"])


def new_passcode():
    code = secrets.token_hex(6).upper()
    while Order.objects.filter(pickup_passcode=code).exists():
        code = secrets.token_hex(6).upper()
    return code


@transaction.atomic
def checkout(customer, checkout_key):
    previous = Order.objects.filter(customer=customer, checkout_key=checkout_key).first()
    if previous:
        return previous
    cart = Cart.objects.filter(customer=customer, checkout_key=checkout_key).first()
    if cart is None:
        raise ValidationError("Your cart changed. Review it and try again.")
    items = list(cart.items.select_related("product").order_by("product_id"))
    if not items:
        raise ValidationError("Your cart is empty.")
    order = Order.objects.create(
        customer=customer, checkout_key=checkout_key, pickup_passcode=new_passcode(),
    )
    lines = []
    for item in items:
        updated = Product.objects.filter(
            pk=item.product_id, active=True, stock__gte=item.quantity,
        ).update(stock=F("stock") - item.quantity)
        if not updated:
            raise ValidationError(f"Insufficient stock for {item.product.name}. Update your cart.")
        lines.append(OrderItem(
            order=order, product=item.product, product_name=item.product.name,
            unit_price=item.product.price, quantity=item.quantity,
        ))
    OrderItem.objects.bulk_create(lines)
    cart.items.all().delete()
    cart.checkout_key = uuid.uuid4()
    cart.save(update_fields=["checkout_key"])
    return order


NEXT_STATUS = {
    Order.Status.PLACED: Order.Status.PREPARING,
    Order.Status.PREPARING: Order.Status.READY,
    Order.Status.READY: Order.Status.PICKED_UP,
}


@transaction.atomic
def transition_order(order_id, new_status, passcode=""):
    order = Order.objects.get(pk=order_id)
    if new_status == Order.Status.CANCELLED:
        if order.status not in NEXT_STATUS:
            raise ValidationError("Only orders awaiting pickup can be cancelled.")
    elif NEXT_STATUS.get(order.status) != new_status:
        raise ValidationError("This status change is unavailable.")
    if new_status == Order.Status.PICKED_UP:
        submitted = passcode.strip().upper().encode("utf-8")
        if not secrets.compare_digest(submitted, order.pickup_passcode.encode("utf-8")):
            raise ValidationError("The pickup passcode is incorrect.")
    updated = Order.objects.filter(pk=order.pk, status=order.status).update(status=new_status)
    if not updated:
        raise ValidationError("The order changed. Refresh and try again.")
    if new_status == Order.Status.CANCELLED:
        for line in order.items.all():
            Product.objects.filter(pk=line.product_id).update(stock=F("stock") + line.quantity)

