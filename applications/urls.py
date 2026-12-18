from django.urls import path

from .views import (
    ApplyView,
    MyApplicationDetailView,
    MyApplicationListView,
    ReceivedApplicationDetailView,
    ReceivedApplicationListView,
    WithdrawView,
)

urlpatterns = [
    path("", ApplyView.as_view(), name="apply"),
    path("mine/", MyApplicationListView.as_view(), name="my-application-list"),
    path("mine/<int:pk>/", MyApplicationDetailView.as_view(), name="my-application-detail"),
    path("mine/<int:pk>/withdraw/", WithdrawView.as_view(), name="my-application-withdraw"),
    path("received/", ReceivedApplicationListView.as_view(), name="received-list"),
    path("received/<int:pk>/", ReceivedApplicationDetailView.as_view(), name="received-detail"),
]
