from django.urls import path

from . import views

urlpatterns = [
    path("", views.meu_dia, name="central_meu_dia"),
    path("carteira/", views.carteira, name="central_carteira"),
]
