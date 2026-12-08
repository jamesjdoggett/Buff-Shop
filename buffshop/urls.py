from django.contrib.auth import views as auth_views
from django.urls import path

from shop import api, assistant, customer, dashboard, views
from shop.access import staff_required

urlpatterns = [
    path("", views.catalog, name="catalog"),
    path("register/", views.register, name="register"),
    path("login/", auth_views.LoginView.as_view(template_name="registration/form.html"), name="login"),
    path("logout/", auth_views.LogoutView.as_view(), name="logout"),
    path("api/products/", api.ProductList.as_view(), name="api_products"),
    path("cart/", customer.cart_page, name="cart"),
    path("cart/add/<int:product_id>/", customer.cart_change, {"add": True}, name="cart_add"),
    path("cart/item/<int:product_id>/", customer.cart_change, name="cart_change"),
    path("cart/checkout/", customer.place_order, name="checkout"),
    path("orders/", customer.order_history, name="order_history"),
    path("orders/<int:order_id>/", customer.order_detail, name="order_detail"),
    path("api/orders/<int:pk>/", api.OrderDetail.as_view(), name="api_order"),
    path("assistant/", assistant.chat, name="assistant"),
    path("dashboard/", staff_required(dashboard.home), name="dashboard"),
    path("dashboard/products/", staff_required(dashboard.products), name="dashboard_products"),
    path("dashboard/products/new/", staff_required(dashboard.edit_product), name="dashboard_product_new"),
    path("dashboard/products/<int:product_id>/", staff_required(dashboard.edit_product), name="dashboard_product_edit"),
    path("dashboard/products/<int:product_id>/retire/", staff_required(dashboard.retire_product), name="dashboard_product_retire"),
    path("dashboard/orders/", staff_required(dashboard.orders), name="dashboard_orders"),
    path("dashboard/orders/<int:order_id>/", staff_required(dashboard.order_page), name="dashboard_order"),
    path("dashboard/orders/<int:order_id>/status/", staff_required(dashboard.change_order), name="dashboard_order_change"),
    path("dashboard/customers/", staff_required(dashboard.customers), name="dashboard_customers"),
    path("dashboard/customers/<int:customer_id>/status/", staff_required(dashboard.change_customer), name="dashboard_customer_change"),
]

