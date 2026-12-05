from django.urls import path

from .views import (
    MyProfileView,
    MyProjectDetailView,
    MyProjectListCreateView,
    PublicProfileDetailView,
    PublicProfileListView,
)

urlpatterns = [
    path("", PublicProfileListView.as_view(), name="profile-list"),
    path("me/", MyProfileView.as_view(), name="profile-me"),
    path("me/projects/", MyProjectListCreateView.as_view(), name="project-list"),
    path("me/projects/<int:pk>/", MyProjectDetailView.as_view(), name="project-detail"),
    path("<int:pk>/", PublicProfileDetailView.as_view(), name="profile-detail"),
]
