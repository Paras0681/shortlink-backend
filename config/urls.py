from django.contrib import admin
from django.urls import path, re_path
from shortlink import views

urlpatterns = [
    path("api/health", views.health),
    path("api/shortlink", views.create_shortlink),
    path("api/analytics/<str:code>", views.analytics),
    re_path(r"^(?P<code>[A-Za-z0-9]{4,16})$", views.redirect_to_original), 

]
