from django.contrib import admin

from .models import Appointment


@admin.register(Appointment)
class AppointmentAdmin(admin.ModelAdmin):
    list_display = [
        "id", "patient", "doctor", "slot_date", "slot_time",
        "amount", "payment", "cancelled", "is_completed",
    ]
    list_filter = ["cancelled", "payment", "is_completed", "slot_date"]
    search_fields = ["patient__name", "doctor__user__name"]
    autocomplete_fields = ["patient", "doctor"]
