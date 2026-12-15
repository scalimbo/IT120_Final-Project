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

    def test_staff_landing_page_opens_clinic_dashboard(self):
        staff_user = User.objects.create_user(
            username="clinic-admin",
            email="admin@example.com",
            password="test-password-123",
            is_staff=True,
        )
        self.client.force_login(staff_user)

        response = self.client.get(reverse("appointment-list"))

        self.assertRedirects(response, reverse("staff-appointment-list"))

    def test_user_can_create_and_view_an_appointment(self):
        start_at = timezone.localtime(timezone.now() + timedelta(days=2))
        response = self.client.post(
            reverse("appointment-create"),
            {
                "service": Appointment.Service.CONSULTATION,
                "patient_phone": "+63 912 345 6789",
                "description": "Bring the intake form",
                "start_at": start_at.strftime("%Y-%m-%dT%H:%M"),
            },
        )

        self.assertRedirects(response, reverse("appointment-list"))
        appointment = Appointment.objects.get()
        self.assertEqual(appointment.user, self.user)
        self.assertEqual(appointment.patient_phone, "+63 912 345 6789")
        self.assertContains(
            self.client.get(reverse("appointment-list")), "Dental consultation"
        )

    def test_patient_calendar_contains_only_their_appointments(self):
        own_appointment = Appointment.objects.create(
            user=self.user,
            service=Appointment.Service.CLEANING,
            description="My appointment details",
            start_at=timezone.now() + timedelta(days=2),
        )
        other_user = User.objects.create_user(
            username="sam",
            email="sam@example.com",
            password="test-password-123",
        )
        Appointment.objects.create(
            user=other_user,
            service=Appointment.Service.EXTRACTION,
            description="Another patient's private details",
            start_at=timezone.now() + timedelta(days=3),
        )

        response = self.client.get(reverse("appointment-list"))
        calendar_appointments = [
            appointment
            for week in response.context["calendar_weeks"]
            for day in week
            for appointment in day["appointments"]
        ]

        self.assertEqual(
            [appointment.pk for appointment in calendar_appointments],
            [own_appointment.pk],
        )
        self.assertContains(response, "My appointment details")
        self.assertNotContains(response, "Another patient's private details")

    def test_calendar_query_selects_the_requested_month(self):
        january_appointment = Appointment.objects.create(
            user=self.user,
            service=Appointment.Service.CONSULTATION,
            start_at=timezone.now() + timedelta(days=40),
        )

        response = self.client.get(
            reverse("appointment-list"),
            {"month": "2027-01"},
        )
        calendar_appointments = [
            appointment
            for week in response.context["calendar_weeks"]
            for day in week
            for appointment in day["appointments"]
        ]

        self.assertEqual(
            response.context["calendar_month"].strftime("%Y-%m"),
            "2027-01",
        )
        self.assertEqual(
            [appointment.pk for appointment in calendar_appointments],
            [january_appointment.pk],
        )

    def test_user_can_update_and_delete_an_appointment(self):
        appointment = Appointment.objects.create(
            user=self.user,
            service=Appointment.Service.CONSULTATION,
            start_at=timezone.now() + timedelta(days=2),
        )
        new_start = timezone.localtime(timezone.now() + timedelta(days=3))

        update_response = self.client.post(
            reverse("appointment-update", args=(appointment.pk,)),
            {
                "service": Appointment.Service.CLEANING,
                "patient_phone": "",
                "description": "",
                "start_at": new_start.strftime("%Y-%m-%dT%H:%M"),
            },
        )

        self.assertRedirects(update_response, reverse("appointment-list"))
        appointment.refresh_from_db()
        self.assertEqual(appointment.service, Appointment.Service.CLEANING)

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
            service=Appointment.Service.CONSULTATION,
            start_at=timezone.now() + timedelta(days=1),
        )

        response = self.client.get(
            reverse("appointment-update", args=(appointment.pk,))
        )

        self.assertEqual(response.status_code, 404)

    def test_patient_cannot_change_appointment_status(self):
        appointment = Appointment.objects.create(
            user=self.user,
            service=Appointment.Service.CONSULTATION,
            start_at=timezone.now() + timedelta(days=1),
        )

        self.client.post(
            reverse("appointment-update", args=(appointment.pk,)),
            {
                "service": Appointment.Service.CLEANING,
                "patient_phone": "",
                "description": "",
                "start_at": timezone.localtime(appointment.start_at).strftime(
                    "%Y-%m-%dT%H:%M"
                ),
                "status": Appointment.Status.COMPLETED,
            },
        )

        appointment.refresh_from_db()
        self.assertEqual(appointment.status, Appointment.Status.SCHEDULED)

    def test_staff_can_view_all_appointments_and_update_status(self):
        appointment = Appointment.objects.create(
            user=self.user,
            service=Appointment.Service.CONSULTATION,
            patient_phone="+63 912 345 6789",
            start_at=timezone.now() + timedelta(days=1),
            status=Appointment.Status.CANCELLED,
            reminder_sent_at=timezone.now(),
        )
        another_patient = User.objects.create_user(
            username="sam",
            email="sam@example.com",
            password="test-password-123",
        )
        another_appointment = Appointment.objects.create(
            user=another_patient,
            service=Appointment.Service.CLEANING,
            start_at=timezone.now() + timedelta(days=2),
        )
        staff_user = User.objects.create_user(
            username="clinic-admin",
            email="admin@example.com",
            password="test-password-123",
            is_staff=True,
        )
        self.client.force_login(staff_user)

        response = self.client.get(reverse("staff-appointment-list"))
        calendar_appointments = [
            item
            for week in response.context["calendar_weeks"]
            for day in week
            for item in day["appointments"]
        ]
        status_response = self.client.post(
            reverse("staff-appointment-status", args=(appointment.pk,)),
            {"status": Appointment.Status.COMPLETED},
        )

        self.assertContains(response, "alex@example.com")
        self.assertContains(response, "+63 912 345 6789")
        self.assertContains(response, "sam@example.com")
        self.assertCountEqual(
            [item.pk for item in calendar_appointments],
            [appointment.pk, another_appointment.pk],
        )
        self.assertRedirects(status_response, reverse("staff-appointment-list"))
        appointment.refresh_from_db()
        self.assertEqual(appointment.status, Appointment.Status.COMPLETED)

        self.client.post(
            reverse("staff-appointment-status", args=(appointment.pk,)),
            {"status": Appointment.Status.SCHEDULED},
        )
        appointment.refresh_from_db()
        self.assertEqual(appointment.status, Appointment.Status.SCHEDULED)
        self.assertIsNone(appointment.reminder_sent_at)

    def test_patient_cannot_access_staff_appointment_dashboard(self):
        response = self.client.get(reverse("staff-appointment-list"))

        self.assertRedirects(
            response,
            f"{reverse('admin:login')}?next={reverse('staff-appointment-list')}",
        )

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
            "service": Appointment.Service.CONSULTATION,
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
        self.assertIn("Dental consultation", message.subject)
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
