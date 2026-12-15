from datetime import timedelta
import logging
from smtplib import SMTPException

from celery import shared_task
from django.db import transaction
from django.utils import timezone

from .factories import AppointmentReminderFactory
from .models import Appointment

logger = logging.getLogger(__name__)


@shared_task
def send_due_reminders():
    now = timezone.now()
    due_ids = list(
        Appointment.objects.filter(
            status=Appointment.Status.SCHEDULED,
            start_at__gt=now,
            start_at__lte=now + timedelta(hours=24),
            reminder_sent_at__isnull=True,
        )
        .order_by("start_at")
        .values_list("id", flat=True)[:100]
    )
    sent_count = 0

    for appointment_id in due_ids:
        try:
            with transaction.atomic():
                appointment = (
                    Appointment.objects.select_for_update()
                    .filter(pk=appointment_id)
                    .first()
                )
                if (
                    appointment is None
                    or appointment.status != Appointment.Status.SCHEDULED
                    or appointment.reminder_sent_at is not None
                    or appointment.start_at <= now
                    or appointment.start_at > now + timedelta(hours=24)
                ):
                    continue

                message = AppointmentReminderFactory.create(appointment)
                message.send(fail_silently=False)
                appointment.reminder_sent_at = timezone.now()
                appointment.save(update_fields=("reminder_sent_at", "updated_at"))
                sent_count += 1
        except (OSError, SMTPException):
            logger.exception(
                "Could not send reminder for appointment %s; it will be retried.",
                appointment_id,
            )

    return sent_count
