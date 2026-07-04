"""Global (non-tenant) speciality routes, mounted at /api/specialities/."""

from rest_framework.routers import DefaultRouter

from .views import SpecialityViewSet

router = DefaultRouter()
router.register("specialities", SpecialityViewSet, basename="speciality")

urlpatterns = router.urls
