import calendar
from collections import defaultdict
from datetime import date, datetime, timedelta

from django.contrib import messages
from django.contrib.admin.views.decorators import staff_member_required
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import LoginView
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from .forms import AppointmentForm, AppointmentStatusForm, SignUpForm
from .models import Appointment


class AppointmentLoginView(LoginView):
    template_name = "registration/login.html"
    redirect_authenticated_user = True


def _calendar_context(request, appointments):
    month_value = request.GET.get("month", "")
    try:
        month_date = datetime.strptime(month_value, "%Y-%m").date().replace(day=1)
        if not 1900 <= month_date.year < 9999:
            raise ValueError
    except ValueError:
        month_date = timezone.localtime(timezone.now()).date().replace(day=1)

    next_month = (
        date(month_date.year + 1, 1, 1)
        if month_date.month == 12
        else date(month_date.year, month_date.month + 1, 1)
    )
    previous_month = (month_date - timedelta(days=1)).replace(day=1)
    start_at = timezone.make_aware(datetime.combine(month_date, datetime.min.time()))
    end_at = timezone.make_aware(datetime.combine(next_month, datetime.min.time()))

    appointments_by_day = defaultdict(list)
    for appointment in appointments.filter(
        start_at__gte=start_at,
        start_at__lt=end_at,
    ):
        appointment_day = timezone.localtime(appointment.start_at).date()
        appointments_by_day[appointment_day].append(appointment)

    weeks = [
        [
            {
                "date": day,
                "is_current_month": day.month == month_date.month,
                "appointments": appointments_by_day[day],
            }
            for day in week
        ]
        for week in calendar.Calendar(firstweekday=calendar.MONDAY).monthdatescalendar(
            month_date.year,
            month_date.month,
        )
    ]

    return {
        "today": timezone.localtime(timezone.now()).date(),
        "TIME_ZONE": timezone.get_current_timezone_name(),
        "calendar_month": month_date,
        "calendar_previous_month": previous_month,
        "calendar_next_month": next_month,
        "calendar_weekdays": ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"),
        "calendar_weeks": weeks,
    }


def sign_up(request):
    if request.user.is_authenticated:
        return redirect("appointment-list")
    form = SignUpForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        login(request, user)
        messages.success(request, "Your patient account is ready. You can book a dental visit.")
        return redirect("appointment-list")
    return render(request, "registration/signup.html", {"form": form})


@login_required
def appointment_list(request):
    if request.user.is_staff:
        return redirect("staff-appointment-list")
    appointments = Appointment.objects.filter(user=request.user)
    calendar_context = _calendar_context(request, appointments)
    return render(
        request,
        "appointments/appointment_list.html",
        {
            "appointments": appointments,
            "now": timezone.now(),
            **calendar_context,
        },
    )


@login_required
def appointment_create(request):
    form = AppointmentForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        appointment = form.save(commit=False)
        appointment.user = request.user
        appointment.save()
        messages.success(request, "Appointment created.")
        return redirect("appointment-list")
    return render(
        request,
        "appointments/appointment_form.html",
        {"form": form, "page_title": "New appointment"},
    )


@login_required
def appointment_update(request, pk):
    appointment = get_object_or_404(
        Appointment,
        pk=pk,
        user=request.user,
        status=Appointment.Status.SCHEDULED,
    )
    form = AppointmentForm(request.POST or None, instance=appointment)
    if request.method == "POST" and form.is_valid():
        changed_start = form.cleaned_data["start_at"] != appointment.start_at
        updated_appointment = form.save(commit=False)
        if changed_start:
            updated_appointment.reminder_sent_at = None
        updated_appointment.save()
        messages.success(request, "Appointment updated.")
        return redirect("appointment-list")
    return render(
        request,
        "appointments/appointment_form.html",
        {"form": form, "page_title": "Edit appointment"},
    )


@login_required
def appointment_delete(request, pk):
    appointment = get_object_or_404(
        Appointment,
        pk=pk,
        user=request.user,
        status=Appointment.Status.SCHEDULED,
    )
    if request.method == "POST":
        appointment.delete()
        messages.success(request, "Appointment deleted.")
        return redirect("appointment-list")
    return render(
        request,
        "appointments/appointment_confirm_delete.html",
        {"appointment": appointment},
    )


@staff_member_required
def staff_appointment_list(request):
    appointments = Appointment.objects.select_related("user").all()
    calendar_context = _calendar_context(request, appointments)
    return render(
        request,
        "appointments/staff_appointment_list.html",
        {
            "appointments": appointments,
            "status_choices": Appointment.Status.choices,
            **calendar_context,
        },
    )


@staff_member_required
def staff_appointment_status(request, pk):
    appointment = get_object_or_404(Appointment, pk=pk)
    if request.method != "POST":
        return redirect("staff-appointment-list")

    previous_status = appointment.status
    form = AppointmentStatusForm(request.POST, instance=appointment)
    if form.is_valid():
        updated_appointment = form.save(commit=False)
        if (
            updated_appointment.status == Appointment.Status.SCHEDULED
            and previous_status != Appointment.Status.SCHEDULED
        ):
            updated_appointment.reminder_sent_at = None
        updated_appointment.save()
        messages.success(request, "Appointment status updated.")
    else:
        messages.error(request, "Choose a valid appointment status.")
    return redirect("staff-appointment-list")
