from django.db import migrations, models


def preserve_legacy_service_names(apps, schema_editor):
    Appointment = apps.get_model("appointments", "Appointment")
    database = schema_editor.connection.alias
    valid_services = {
        "consultation",
        "cleaning",
        "filling",
        "extraction",
        "root_canal",
        "braces",
        "other",
    }

    for appointment in Appointment.objects.using(database).all().iterator():
        old_service = appointment.service.strip()
        if old_service.lower() in valid_services:
            appointment.service = old_service.lower()
        else:
            appointment.service = "other"
            if old_service:
                previous_description = appointment.description.strip()
                appointment.description = (
                    f"Previous appointment title: {old_service}\n{previous_description}"
                    if previous_description
                    else f"Previous appointment title: {old_service}"
                )
        appointment.save(
            using=database,
            update_fields=("service", "description"),
        )


class Migration(migrations.Migration):
    dependencies = [
        ("appointments", "0001_initial"),
    ]

    operations = [
        migrations.RenameField(
            model_name="appointment",
            old_name="title",
            new_name="service",
        ),
        migrations.RunPython(
            preserve_legacy_service_names,
            migrations.RunPython.noop,
        ),
        migrations.AddField(
            model_name="appointment",
            name="patient_phone",
            field=models.CharField(blank=True, max_length=30),
        ),
        migrations.AlterField(
            model_name="appointment",
            name="service",
            field=models.CharField(
                choices=[
                    ("consultation", "Dental consultation"),
                    ("cleaning", "Teeth cleaning"),
                    ("filling", "Dental filling"),
                    ("extraction", "Tooth extraction"),
                    ("root_canal", "Root canal treatment"),
                    ("braces", "Braces consultation"),
                    ("other", "Other dental service"),
                ],
                default="consultation",
                max_length=24,
            ),
        ),
    ]
