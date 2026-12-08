# Shared database Python project

## Deploy to app.done.fyi

Deploy the repository with the parent Django project's Python 3.13 environment and dependencies from `requirements-laptop.txt`. The academy uses the same MySQL tables and authentication backend as the parent project. Keep the parent project's `.env` at the repository root or supply those settings through the academy service environment.

1. Start a dedicated WSGI service with `shared-db-python` as its working directory and `wsgi:application` as its entry point. The service binds to the private address or socket configured in your WSGI server. The local launcher below is for development.
2. From the repository root, run `python manage.py collectstatic --settings=config.academy_settings --noinput` using the service environment. Serve the collected directory configured by `DJANGO_STATIC_ROOT` at `/static/`.
3. Point DNS for `app.done.fyi` to the live server and configure its HTTPS virtual host to forward requests to the academy service. Preserve the `Host` header and have the trusted proxy set `X-Forwarded-Proto` to the actual client scheme. Serve only the collected static directory directly and proxy `/assets/` to Django.

The academy opens at [https://app.done.fyi/](https://app.done.fyi/). Guests go to the existing DONE login screen. Active users with a user type other than `0` enter the academy. Type `0` users continue to use the existing superadmin site. The academy has its own secure session cookie and URL configuration.

Deploy the UI and Django code from the same repository revision, then restart the academy WSGI service. The Home, Brand, and session templates are under `accounts/templates/accounts/academy/`; the static fragments remain in `shared-db-python/ui/`. If you see literal Django tags or a temporary-unavailable message, verify the running service's checkout includes both directories and `accounts/done_ui.py`. After the restart, select a location and navigate away from Home to confirm that only the selected page is visible.

## Run the DONE UI

From `shared-db-python`, start the local server using the parent Django project's virtual environment and open the URL it prints. The default is [http://127.0.0.1:8765/app/](http://127.0.0.1:8765/app/).

```powershell
..\venv\Scripts\python.exe serve_ui.py
```

The UI uses the existing Django login and MySQL account checks. Active users with a user type other than `0` land on `/app/` after signing in. Users with type `0` continue to `/superadmin/`. The academy's Log Out button ends the Django session. The academy route also works when the parent Django server is already running.

If the default port is unavailable, the server picks a free port. Pass `--port 0` to request a free port directly, or pass a port number to use a fixed URL.

- `ui/views/` holds the main views, including Settings, Training, Live Training, and Checklists. Edit an individual Settings panel in `ui/views/settings/`.
- `ui/modals/` holds dialogs and drill-in panels. The navigation rail and shared overlay layout are in `ui/layout/`.
- `ui/scripts/` holds the JavaScript features. The server joins the numbered files in order for the prototype's shared runtime. The styles and storage adapter are in `ui/static/`.

After sign-in, users with multiple assigned brand locations start on Your Brands. Users with one assigned brand location go directly to Home. Home uses the legacy MySQL assignment and progress tables for its training summary, course filters, login streak, and profile counts. Use Change location on Home to switch. The authenticated Home API is `GET /api/home/` in production and `GET /app/api/home/` on the local launcher. It uses the location selected in the session and returns a conflict if a location still needs to be chosen.

The Home API uses the same stored user-progress snapshot and course checks as the CodeIgniter Home view, including MVV, Handbook, Job Description, and Franchise Manuals. Location changes update the template and location-specific manual assignments. The legacy progress snapshot itself is stored per user. Required courses must be complete before the remaining course links unlock. The legacy Home summary displays zero overdue courses.

Welcome to Done and My Learning open the live Orientation page at `/orientation/` in production and `/app/orientation/` in local development. Its landing and player use the selected location's real orientation and induction sessions, linked order, progress records, media, and resources. The player unlocks session quizzes after full playback for embedded YouTube and Spaces videos. Passing records that session's completion and updates the shared Home progress immediately. For live verification sessions, full playback unlocks the completion checkbox. Completing the session reveals a QR link for authorized staff who can rate the configured questions or confirm verification when there are none. Type-13 admins can open the verification link directly for learners in their own account. Other reviewers must also be assigned to the learner's location. First and Final Exams use the same timed quiz. They use configured exam limits and passing grades, with questions from the earlier sessions for the First Exam and the full assigned track for the Final Exam. Passing the Final Exam marks the parent course complete. Unsupported quiz formats still open in the legacy academy.

The prototype's in-page demo gates use `admin` / `local-demo` and run in the browser. The prototype loads fonts and JavaScript libraries from external CDNs. Its AI tools inherit the external service calls from the source prototype and have no API credentials configured.

The Onboarding Checklist opens from Home and My Learning. It uses the learner’s assigned checklists and session order from MySQL. Passing a session quiz or confirming self-completion updates Home progress. Staff can take the onboarding verification quiz in the academy. A passing result records the reviewer on the learner’s session.

## Check the MySQL connection

This standalone Python project connects to the same MySQL database as the parent Django project. The connection check reads the parent project’s `.env` and runs `SELECT DATABASE()` to show which database MySQL selected.

From the repository root in PowerShell, using Python 3.13:

```powershell
cd shared-db-python
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe check_connection.py
```

If you move this folder, pass `--env-file` with the path to the original `.env`, or set `DB_DATABASE`, `DB_USERNAME`, `DB_PASSWORD`, `DB_HOST`, and `DB_PORT` in the environment. Environment variables take precedence over settings in the file. The host defaults to `127.0.0.1` and the port to `3306`.
