from rest_framework import generics, permissions, serializers

from .access import has_role
from .catalog import catalog_products
from .customer import customer_orders
from .models import Order, Product


class ProductSerializer(serializers.ModelSerializer):
    class Meta:
        model = Product
        fields = ["id", "name", "description", "category", "price", "stock"]


class ProductList(generics.ListAPIView):
    serializer_class = ProductSerializer

    def get_queryset(self):
        return catalog_products(
            self.request.query_params.get("q", "").strip(),
            self.request.query_params.get("category", ""),
        )


class IsCustomer(permissions.BasePermission):
    def has_permission(self, request, view):
        return has_role(request.user, staff=False)


class OrderSerializer(serializers.ModelSerializer):
    status_label = serializers.CharField(source="get_status_display")

    class Meta:
        model = Order
        fields = ["id", "status", "status_label", "created_at"]


class OrderDetail(generics.RetrieveAPIView):
    permission_classes = [IsCustomer]
    serializer_class = OrderSerializer

    def get_queryset(self):
        return customer_orders(self.request.user)

