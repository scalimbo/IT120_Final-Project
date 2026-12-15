from django.contrib import admin

from .models import Appointment


@admin.register(Appointment)
class AppointmentAdmin(admin.ModelAdmin):
    list_display = ("service", "user", "patient_phone", "start_at", "status", "reminder_sent_at")
    list_filter = ("status", "start_at")
    search_fields = ("service", "user__username", "user__email", "patient_phone")
    readonly_fields = ("reminder_sent_at", "created_at", "updated_at")
