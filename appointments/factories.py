from django.conf import settings
from django.core.mail import EmailMultiAlternatives
from django.utils import timezone


class AppointmentReminderFactory:
    """Create consistently formatted email messages for appointment reminders."""

    @classmethod
    def create(cls, appointment):
        recipient = appointment.user.email
        if not recipient:
            raise ValueError("The appointment owner must have an email address.")

        start_at = timezone.localtime(appointment.start_at)
        description = appointment.description.strip() or "No additional details."
        body = (
            f"Hello {appointment.user.get_username()},\n\n"
            "This is a reminder about your upcoming appointment.\n\n"
            f"Service: {appointment.get_service_display()}\n"
            f"When: {start_at:%A, %B %d, %Y at %I:%M %p %Z}\n"
            f"Details: {description}\n\n"
            "Sign in to your Bright Smile Dental Clinic patient account to view or update it."
        )
        return EmailMultiAlternatives(
            subject=f"Dental appointment reminder: {appointment.get_service_display()}",
            body=body,
            from_email=settings.DEFAULT_FROM_EMAIL,
            to=[recipient],
        )
