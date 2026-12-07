from django.contrib import admin
from django.contrib.auth.views import LoginView, LogoutView
from django.urls import include, path
from market.forms import EmailLogin
from market import views

urlpatterns = [
    path("admin/", admin.site.urls),
    path("login/", LoginView.as_view(authentication_form=EmailLogin), name="login"),
    path("logout/", LogoutView.as_view(), name="logout"),
    path("healthz/", views.health, name="health"),
    path("media/evidence/<str:name>", views.evidence),
    path("media/items/<str:name>", views.item_photo),
    path("media/profiles/<str:name>", views.profile_photo),
    path("", include("market.urls")),
]
