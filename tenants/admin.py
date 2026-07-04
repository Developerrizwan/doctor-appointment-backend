from django.contrib import admin

from .models import Hospital


@admin.register(Hospital)
class HospitalAdmin(admin.ModelAdmin):
    list_display = ["id", "name", "slug", "status", "is_active", "plan", "created_at"]
    list_filter = ["status", "is_active", "plan"]
    search_fields = ["name", "slug", "custom_domain"]
    prepopulated_fields = {"slug": ("name",)}
    readonly_fields = ["public_id", "created_at"]
