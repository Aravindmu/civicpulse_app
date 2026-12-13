from django.urls import path

from .views import (
    ComplaintAssignView,
    ComplaintDetailView,
    ComplaintListCreateView,
    ComplaintStatusUpdateView,
)

urlpatterns = [
    path("", ComplaintListCreateView.as_view(), name="complaint-list-create"),
    path("<int:pk>/", ComplaintDetailView.as_view(), name="complaint-detail"),
    path("<int:pk>/assign/", ComplaintAssignView.as_view(), name="complaint-assign"),
    path("<int:pk>/status/", ComplaintStatusUpdateView.as_view(), name="complaint-status"),
]
