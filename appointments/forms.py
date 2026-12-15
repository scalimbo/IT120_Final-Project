from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User
from django.utils import timezone

from .models import Appointment


class SignUpForm(UserCreationForm):
    email = forms.EmailField(required=True)

    class Meta(UserCreationForm.Meta):
        model = User
        fields = ("username", "email")


class AppointmentForm(forms.ModelForm):
    start_at = forms.DateTimeField(
        input_formats=("%Y-%m-%dT%H:%M",),
        widget=forms.DateTimeInput(
            attrs={"type": "datetime-local"},
            format="%Y-%m-%dT%H:%M",
        ),
    )

    class Meta:
        model = Appointment
        fields = ("service", "patient_phone", "description", "start_at")
        widgets = {
            "description": forms.Textarea(attrs={"rows": 4}),
            "patient_phone": forms.TextInput(
                attrs={"autocomplete": "tel", "placeholder": "+63 912 345 6789"}
            ),
        }

    def clean_start_at(self):
        start_at = self.cleaned_data["start_at"]
        if start_at <= timezone.now():
            raise forms.ValidationError("Choose a date and time in the future.")
        return start_at


class AppointmentStatusForm(forms.ModelForm):
    class Meta:
        model = Appointment
        fields = ("status",)
