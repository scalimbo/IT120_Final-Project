# Bright Smile Dental Clinic

A dentist appointment booking system built with Django. Patients can book and manage dental visits, while clinic staff have a protected dashboard for reviewing and updating every booking. The app, PostgreSQL database, Redis broker, Celery worker, and Celery Beat scheduler run as Docker Compose services.

## Features

- Patients can sign up, sign in, and book dental appointments in a browser.
- Choose from dental consultations, cleanings, fillings, extractions, root canal treatment, braces consultations, or another service.
- Patients can view and update their own scheduled visits; they cannot view other patients' records or change appointment statuses.
- Staff accounts can see all bookings and set their status to scheduled, cancelled, or completed.
- Patients and staff have a month-view calendar: patients see only their own appointments, while staff see all bookings with patient names.
- Collect a patient contact number and optional visit notes.
- Send one email reminder while a scheduled appointment is within the next 24 hours.
- Use Mailjet SMTP for delivery; a console email backend is available for local development without Mailjet credentials.
- Persist database records in a named Docker volume.

## First-time setup after cloning (Windows)

Each group member can run a separate local copy. Prerequisites: Git, Docker Desktop for Windows, and Docker Compose. Start Docker Desktop and wait for its engine to finish starting before using these steps.

1. Open PowerShell and clone the GitHub repository:

   ```powershell
   git clone https://github.com/scalimbo/IT120_Final-Project.git
   cd IT120_Final-Project
   ```

2. Confirm Docker is available:

   ```powershell
   docker --version
   docker compose version
   ```

   If PowerShell says `docker` is not recognized, restart Docker Desktop and open a new terminal. If the command is still missing, repair/reinstall Docker Desktop and restart Windows.

3. Create a private environment file from the example:

   ```powershell
   Copy-Item .env.example .env
   notepad .env
   ```

   Set your own random `DJANGO_SECRET_KEY` and `POSTGRES_PASSWORD`. Mailjet is optional: without credentials, reminders are printed to the worker logs instead of emailed. Never commit or share `.env`; it is excluded by `.gitignore`.

4. Build and start the web app, database, and reminder services:

   ```powershell
   docker compose up --build -d
   docker compose ps
   ```

   Wait until the `db` and `redis` services are healthy and the other services show `Up`. The web container automatically applies migrations and collects static files.

5. Create a clinic staff/admin account in this local database:

   ```powershell
   docker compose exec web python manage.py createsuperuser
   ```

   Follow the prompts to choose a username, email, and password. This account is a Django superuser, so it can access the clinic calendar and Django admin.

6. Open [http://localhost:8000](http://localhost:8000). Sign in with the staff account to see all patients' appointments, or select **Create account** to register as a patient and see only that patient's appointments.

7. To stop the app while preserving its database, run:

   ```powershell
   docker compose down
   ```

   Start it again later from the project directory with `docker compose up -d`. Avoid `docker compose down --volumes` unless you intend to erase this local database.

### Sharing work with group members

Each clone has its own `.env`, Docker containers, and PostgreSQL volume. Accounts and appointments created on one member's computer are not automatically copied to another member's computer. Each person should create their own local staff account using `createsuperuser`; patients can register on that local copy. Do not send `.env` or Mailjet credentials in chat or commit them. For a shared live schedule, the group needs to deploy one common server/database rather than run separate local clones.

## Mailjet setup

1. Sign in to Mailjet and open **Account settings → SMTP and SEND API settings** (SMTP credentials are also available from the SMTP/Relay section).
2. Use the SMTP username (Mailjet API key) and SMTP password (Mailjet Secret Key). Never paste these credentials into source code, commit them, or send them to patients.
3. Make sure the sender address/domain is authorized in your Mailjet account.
4. Put the credentials and authorized sender address in the ignored `.env` file:

```dotenv
EMAIL_BACKEND=django.core.mail.backends.smtp.EmailBackend
MAILJET_API_KEY=your-mailjet-smtp-username
MAILJET_SECRET_KEY=your-mailjet-smtp-password
DEFAULT_FROM_EMAIL=Bright Smile Dental Clinic <verified-sender@example.com>
```

The app is configured for Mailjet's SMTP host `in-v3.mailjet.com` on port `587` with TLS. Mailjet's SMTP username and password are the API key and Secret Key, respectively. See [Mailjet's SMTP relay configuration](https://dev.mailjet.com/docs/smtp-relay/configuration) and [SMTP credentials help](https://documentation.mailjet.com/hc/en-us/articles/360043229473-How-can-I-configure-my-SMTP-parameters). Save `.env`, then recreate the app and mail worker so they load the new environment:

```powershell
docker compose up -d --force-recreate web worker beat
```

Test SMTP delivery with a one-off message:

```powershell
docker compose exec web python manage.py shell -c "from django.core.mail import send_mail; send_mail('Mailjet test', 'SMTP is configured.', None, ['your-address@example.com'], fail_silently=False)"
```

Check the inbox/spam folder and `docker compose logs web` for an SMTP error if it does not arrive. The `None` sender uses `DEFAULT_FROM_EMAIL`. To test the actual appointment reminder, book a visit within the next 24 hours, then watch `docker compose logs -f worker`; Celery Beat checks for reminders every five minutes.

Without Mailjet credentials, the default console backend prints reminder messages in the worker logs; it does not deliver email.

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

The test suite covers patient sign-up, appointment ownership and CRUD access, staff-only access to the clinic dashboard, staff status updates, reminder email construction, reminder timing, and duplicate-send prevention. Run it in the application container with `docker compose exec web python manage.py test`.

For a project demonstration, show the web and database services, create and edit an appointment, inspect container status/logs, explain the Factory implementation above, and show how the database volume and Mailjet environment variables are configured. The assignment's presentation/video submission is prepared separately.
