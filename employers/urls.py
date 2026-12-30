from django.urls import path

from .views import (
    EmployerListView,
    EmployerStatusView,
    MyEmployerProfileView,
    VerifiedEmployerPublicDetailView,
)

urlpatterns = [
    path("", EmployerListView.as_view(), name="employer-list"),
    path("me/", MyEmployerProfileView.as_view(), name="employer-me"),
    path("verified/<int:pk>/", VerifiedEmployerPublicDetailView.as_view(), name="verified-employer-public"),
    path("<int:pk>/", EmployerStatusView.as_view(), name="employer-detail"),
]
