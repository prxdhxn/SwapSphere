from django.urls import path, re_path
from . import views

urlpatterns = [
    path("", views.home, name="home"),
    path("trade/", views.marketplace, name="marketplace"),
    path("category/<slug:slug>/", views.marketplace, name="category"),
    path("join/", views.signup, name="signup"),
    path("members/<int:pk>/", views.member, name="member"),
    path("profile/edit/", views.profile_edit, name="profile_edit"),
    path("dashboard/", views.dashboard, name="dashboard"),
    path("notifications/summary/", views.notification_summary, name="notification_summary"),
    path("items/new/", views.listing_edit, name="new"),
    path("items/<int:pk>/", views.listing, name="listing"),
    path("items/<int:pk>/edit/", views.listing_edit, name="edit"),
    path("items/<int:pk>/save/", views.save_item, name="save"),
    path("items/<int:pk>/offer/", views.offer, name="offer"),
    path("exchanges/<int:pk>/", views.exchange, name="exchange"),
    re_path(r"^report/(?P<kind>listing|member|exchange)/(?P<pk>[0-9]+)/$", views.report, name="report"),
]
