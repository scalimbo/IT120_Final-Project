# Appointment Desk

A Django appointment planner with per-user appointment management and scheduled email reminders. The app, PostgreSQL database, Redis broker, Celery worker, and Celery Beat scheduler run as Docker Compose services.

## Features

- Sign up, sign in, and manage appointments in a browser.
- Create, view, update, and delete appointments. Each account can access only its own records.
- Keep appointment status and notes, with future dates validated by the application.
- Send one email reminder while a scheduled appointment is within the next 24 hours.
- Use Mailjet SMTP for delivery; a console email backend is available for local development without Mailjet credentials.
- Persist database records in a named Docker volume.

## Run with Docker Compose

Prerequisites: Docker Desktop (or Docker Engine) with the Compose plugin.

1. Copy `.env.example` to `.env`.
2. Set `DJANGO_SECRET_KEY` and `POSTGRES_PASSWORD` to private, random values. Do not commit `.env`.
3. Configure the Mailjet values described in [Mailjet setup](#mailjet-setup) when real email delivery is needed.
4. Build and start all services:

   ```powershell
   docker compose up --build -d
   ```

5. Open [http://localhost:8000](http://localhost:8000) and create an account.
6. Review service health and logs:

   ```powershell
   docker compose ps
   docker compose logs -f web worker beat
   ```

The web container applies database migrations and collects static files when it starts. Celery Beat checks for reminders every five minutes; the worker sends the emails. The database is stored in the `postgres_data` named volume and survives container recreation.

### Mailjet setup

In the Mailjet account, create SMTP credentials and verify the sender address/domain. Set these values in `.env`:

```dotenv
EMAIL_BACKEND=django.core.mail.backends.smtp.EmailBackend
MAILJET_API_KEY=your-mailjet-smtp-username
MAILJET_SECRET_KEY=your-mailjet-smtp-password
DEFAULT_FROM_EMAIL=Appointment Desk <verified-sender@example.com>
```

Mailjet's SMTP username and password are the API key and secret key, respectively. Restart the services after editing `.env`:

```powershell
docker compose up -d --force-recreate web worker beat
```

Without those settings, the default console backend prints reminder messages in the worker logs; it does not deliver email.

### Useful Docker lifecycle commands

```powershell
docker compose build
docker compose up -d
docker compose ps
docker compose logs -f worker
docker compose exec web python manage.py test
docker compose stop
docker compose start
docker compose down
```

`docker compose down` removes the containers and network but keeps `postgres_data`. To permanently remove the database volume as well, use `docker compose down --volumes`; this deletes stored appointment data.

## Local development

Python 3.12 is recommended. Create a virtual environment, install dependencies, and run migrations:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python manage.py migrate
python manage.py runserver
```

SQLite is used when `POSTGRES_HOST` is not set. For immediate local email preview, leave the console email backend configured. Run the tests with:

```powershell
python manage.py test
```

## Software Design Pattern Implementation

### Selected pattern: Factory

`AppointmentReminderFactory` in `appointments/factories.py` centralizes construction of reminder email messages. It takes an appointment and produces a fully populated Django email message with the owner's address, a localized appointment time, and the appointment details. `appointments/tasks.py` uses that factory before sending through Django's configured email backend, which is Mailjet SMTP when enabled.

This keeps email formatting and required fields out of the scheduler and makes reminder creation reusable and testable. Additional reminder formats or message types can be added behind the factory without duplicating setup in views or background tasks. The trade-off is an extra construction layer that is not necessary for a one-off message; it is useful here because the reminder is a reusable application feature.

```text
Celery Beat
    |
    v
send_due_reminders task
    |
    v
AppointmentReminderFactory.create(appointment)
    |
    v
Django EmailMultiAlternatives
    |
    v
Django SMTP backend ---> Mailjet
```

### Application and container architecture

```text
Browser
   | HTTP :8000
   v
Django/Gunicorn web service ------> PostgreSQL database
   |                                     |
   |                                  postgres_data
   |
   +----> Redis broker <---- Celery worker <---- Celery Beat
                                  |
                                  +---- SMTP / Mailjet
```

The browser reaches the web container through the mapped host port. Django accesses PostgreSQL over the private Compose network. Celery Beat queues scheduled work through Redis; the worker reads due appointments and sends reminders. PostgreSQL data is persisted independently of container lifecycle.

## Tests and demonstration

The test suite covers appointment ownership and CRUD access, reminder email construction, reminder timing, and duplicate-send prevention. Run it in the application container with `docker compose exec web python manage.py test`.

For a project demonstration, show the web and database services, create and edit an appointment, inspect container status/logs, explain the Factory implementation above, and show how the database volume and Mailjet environment variables are configured. The assignment's presentation/video submission is prepared separately.
