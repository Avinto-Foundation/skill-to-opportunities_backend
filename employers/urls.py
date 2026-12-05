from django.urls import path

from .views import EmployerListView, EmployerStatusView, MyEmployerProfileView

urlpatterns = [
    path("", EmployerListView.as_view(), name="employer-list"),
    path("me/", MyEmployerProfileView.as_view(), name="employer-me"),
    path("<int:pk>/", EmployerStatusView.as_view(), name="employer-detail"),
]
