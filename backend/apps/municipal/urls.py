from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import DepartmentViewSet, WardViewSet

router = DefaultRouter()
router.register("departments", DepartmentViewSet, basename="department")
router.register("wards", WardViewSet, basename="ward")

urlpatterns = [
    path("", include(router.urls)),
]
