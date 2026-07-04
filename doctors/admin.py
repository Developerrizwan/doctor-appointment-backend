from django.contrib import admin

from .models import Doctor, Speciality


@admin.register(Speciality)
class SpecialityAdmin(admin.ModelAdmin):
    list_display = ["id", "name", "slug"]
    prepopulated_fields = {"slug": ("name",)}
    search_fields = ["name"]


@admin.register(Doctor)
class DoctorAdmin(admin.ModelAdmin):
    list_display = ["id", "name", "speciality", "fees", "available"]
    list_filter = ["speciality", "available"]
    search_fields = ["user__name", "user__email"]
    autocomplete_fields = ["user", "speciality"]
