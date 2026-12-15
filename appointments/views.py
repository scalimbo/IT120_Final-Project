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
    return render(
        request,
        "appointments/appointment_list.html",
        {
            "appointments": appointments,
            "now": timezone.now(),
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
    return render(
        request,
        "appointments/staff_appointment_list.html",
        {
            "appointments": appointments,
            "status_choices": Appointment.Status.choices,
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
