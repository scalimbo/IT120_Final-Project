from django.conf import settings
from django.db import models


class Appointment(models.Model):
    class Service(models.TextChoices):
        CONSULTATION = "consultation", "Dental consultation"
        CLEANING = "cleaning", "Teeth cleaning"
        FILLING = "filling", "Dental filling"
        EXTRACTION = "extraction", "Tooth extraction"
        ROOT_CANAL = "root_canal", "Root canal treatment"
        BRACES = "braces", "Braces consultation"
        OTHER = "other", "Other dental service"

    class Status(models.TextChoices):
        SCHEDULED = "scheduled", "Scheduled"
        CANCELLED = "cancelled", "Cancelled"
        COMPLETED = "completed", "Completed"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="appointments",
    )
    service = models.CharField(
        max_length=24,
        choices=Service.choices,
        default=Service.CONSULTATION,
    )
    patient_phone = models.CharField(max_length=30, blank=True)
    description = models.TextField(blank=True)
    start_at = models.DateTimeField()
    status = models.CharField(
        max_length=12,
        choices=Status.choices,
        default=Status.SCHEDULED,
    )
    reminder_sent_at = models.DateTimeField(null=True, blank=True, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("start_at",)
        indexes = [
            models.Index(fields=("status", "start_at", "reminder_sent_at")),
        ]

    def __str__(self):
        return f"{self.get_service_display()} ({self.start_at:%Y-%m-%d %H:%M})"
