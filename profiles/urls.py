from django.urls import path

from .views import (
    CandidateCVView,
    CandidateDirectoryDetailView,
    CandidateDirectoryListView,
    CandidatePhotoView,
    MyProfileCVView,
    MyProfilePhotoView,
    MyProfileView,
    MyProjectDetailView,
    MyProjectListCreateView,
)

urlpatterns = [
    path("", CandidateDirectoryListView.as_view(), name="profile-list"),
    path("me/", MyProfileView.as_view(), name="profile-me"),
    path("me/photo/", MyProfilePhotoView.as_view(), name="profile-photo-upload"),
    path("me/cv/", MyProfileCVView.as_view(), name="profile-cv-upload"),
    path("me/projects/", MyProjectListCreateView.as_view(), name="project-list"),
    path("me/projects/<int:pk>/", MyProjectDetailView.as_view(), name="project-detail"),
    path("<int:pk>/photo/", CandidatePhotoView.as_view(), name="candidate-photo"),
    path("<int:pk>/cv/", CandidateCVView.as_view(), name="candidate-cv"),
    path("<int:pk>/", CandidateDirectoryDetailView.as_view(), name="profile-detail"),
]
