from django.contrib import admin

from .models import Appointment


@admin.register(Appointment)
class AppointmentAdmin(admin.ModelAdmin):
    list_display = ("title", "user", "start_at", "status", "reminder_sent_at")
    list_filter = ("status", "start_at")
    search_fields = ("title", "user__username", "user__email")
    readonly_fields = ("reminder_sent_at", "created_at", "updated_at")
