from datetime import timedelta

from django.contrib.auth.models import User
from django.core import mail
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from .factories import AppointmentReminderFactory
from .models import Appointment
from .tasks import send_due_reminders


class AppointmentViewTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="alex",
            email="alex@example.com",
            password="test-password-123",
        )
        self.client.force_login(self.user)

    def test_user_can_sign_up_with_an_email_address(self):
        self.client.logout()
        response = self.client.post(
            reverse("signup"),
            {
                "username": "new-user",
                "email": "new-user@example.com",
                "password1": "a-strong-password-123",
                "password2": "a-strong-password-123",
            },
        )

        self.assertRedirects(response, reverse("appointment-list"))
        self.assertTrue(User.objects.filter(username="new-user").exists())

    def test_user_can_create_and_view_an_appointment(self):
        start_at = timezone.localtime(timezone.now() + timedelta(days=2))
        response = self.client.post(
            reverse("appointment-create"),
            {
                "title": "Consultation",
                "description": "Bring the intake form",
                "start_at": start_at.strftime("%Y-%m-%dT%H:%M"),
                "status": Appointment.Status.SCHEDULED,
            },
        )

        self.assertRedirects(response, reverse("appointment-list"))
        appointment = Appointment.objects.get()
        self.assertEqual(appointment.user, self.user)
        self.assertContains(self.client.get(reverse("appointment-list")), "Consultation")

    def test_user_can_update_and_delete_an_appointment(self):
        appointment = Appointment.objects.create(
            user=self.user,
            title="Initial title",
            start_at=timezone.now() + timedelta(days=2),
        )
        new_start = timezone.localtime(timezone.now() + timedelta(days=3))

        update_response = self.client.post(
            reverse("appointment-update", args=(appointment.pk,)),
            {
                "title": "Updated title",
                "description": "",
                "start_at": new_start.strftime("%Y-%m-%dT%H:%M"),
                "status": Appointment.Status.SCHEDULED,
            },
        )

        self.assertRedirects(update_response, reverse("appointment-list"))
        appointment.refresh_from_db()
        self.assertEqual(appointment.title, "Updated title")

        delete_response = self.client.post(
            reverse("appointment-delete", args=(appointment.pk,))
        )

        self.assertRedirects(delete_response, reverse("appointment-list"))
        self.assertFalse(Appointment.objects.filter(pk=appointment.pk).exists())

    def test_users_cannot_view_or_change_another_users_appointment(self):
        other_user = User.objects.create_user(
            username="sam",
            email="sam@example.com",
            password="test-password-123",
        )
        appointment = Appointment.objects.create(
            user=other_user,
            title="Private appointment",
            start_at=timezone.now() + timedelta(days=1),
        )

        response = self.client.get(
            reverse("appointment-update", args=(appointment.pk,))
        )

        self.assertEqual(response.status_code, 404)

    def test_appointment_pages_require_authentication(self):
        self.client.logout()

        response = self.client.get(reverse("appointment-list"))

        self.assertRedirects(
            response,
            f"{reverse('login')}?next={reverse('appointment-list')}",
        )


@override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
class AppointmentReminderTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="alex",
            email="alex@example.com",
            password="test-password-123",
        )

    def make_appointment(self, *, status=Appointment.Status.SCHEDULED, **overrides):
        values = {
            "user": self.user,
            "title": "Dental check-up",
            "description": "Bring insurance card",
            "start_at": timezone.now() + timedelta(hours=12),
            "status": status,
        }
        values.update(overrides)
        return Appointment.objects.create(**values)

    def test_factory_builds_a_personalized_email_message(self):
        appointment = self.make_appointment()

        message = AppointmentReminderFactory.create(appointment)

        self.assertEqual(message.to, ["alex@example.com"])
        self.assertIn("Dental check-up", message.subject)
        self.assertIn("Bring insurance card", message.body)

    def test_due_reminder_is_sent_and_recorded_once(self):
        appointment = self.make_appointment()

        sent_count = send_due_reminders()
        repeated_count = send_due_reminders()
        appointment.refresh_from_db()

        self.assertEqual(sent_count, 1)
        self.assertEqual(repeated_count, 0)
        self.assertEqual(len(mail.outbox), 1)
        self.assertIsNotNone(appointment.reminder_sent_at)

    def test_cancelled_and_out_of_window_appointments_are_not_sent(self):
        self.make_appointment(status=Appointment.Status.CANCELLED)
        self.make_appointment(start_at=timezone.now() + timedelta(days=3))

        sent_count = send_due_reminders()

        self.assertEqual(sent_count, 0)
        self.assertEqual(len(mail.outbox), 0)
