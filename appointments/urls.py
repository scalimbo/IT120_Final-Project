from django.contrib.auth.views import LogoutView
from django.urls import path

from .views import (
    AppointmentLoginView,
    appointment_create,
    appointment_delete,
    appointment_list,
    appointment_update,
    sign_up,
    staff_appointment_list,
    staff_appointment_status,
)

urlpatterns = [
    path("", appointment_list, name="appointment-list"),
    path("accounts/login/", AppointmentLoginView.as_view(), name="login"),
    path("accounts/logout/", LogoutView.as_view(), name="logout"),
    path("accounts/signup/", sign_up, name="signup"),
    path("clinic/appointments/", staff_appointment_list, name="staff-appointment-list"),
    path(
        "clinic/appointments/<int:pk>/status/",
        staff_appointment_status,
        name="staff-appointment-status",
    ),
    path("appointments/new/", appointment_create, name="appointment-create"),
    path("appointments/<int:pk>/edit/", appointment_update, name="appointment-update"),
    path(
        "appointments/<int:pk>/delete/",
        appointment_delete,
        name="appointment-delete",
    ),
]
