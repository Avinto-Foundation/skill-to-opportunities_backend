from django.urls import path

from .views import MyOpeningDetailView, MyOpeningListCreateView, OpeningDetailView, OpeningListView, OpeningMatchView

urlpatterns = [
    path("", OpeningListView.as_view(), name="opening-list"),
    path("mine/", MyOpeningListCreateView.as_view(), name="my-opening-list"),
    path("mine/<int:pk>/", MyOpeningDetailView.as_view(), name="my-opening-detail"),
    path("<int:pk>/", OpeningDetailView.as_view(), name="opening-detail"),
    path("<int:pk>/match/", OpeningMatchView.as_view(), name="opening-match"),
]
