POST-FESTIVAL URBAN RECOVERY SYSTEM
Flask + SQLite project with public issue reporting, admin and department staff roles.

INSTALL / RUN (Windows PowerShell)
1. Open this folder in VS Code.
2. Create/activate a virtual environment if needed:
   py -m venv .venv
   .\.venv\Scripts\Activate.ps1
3. Install dependencies:
   python -m pip install -r requirements.txt
4. Create the first admin account:
   flask --app app create-admin
   Enter an admin username, email and password (minimum 12 characters).
5. Start the application:
   python app.py
6. Open http://127.0.0.1:5000

PAGES
/             Public home page
/report       Public issue submission (no login required)
/track        Public issue tracking (ticket ID + reporter email)
/login        Admin / staff login
/admin        Admin-only complaint management and staff account creation
/staff        Staff-only assigned issues and progress updates
/dashboard    Existing sensor dashboard (admin or staff)
/api/zones, /api/history, /api/health, /api/sensor-data, /api/sensor-latest
/logout       Sign out

ROLES
- Public users: submit issues and track their own report using ticket ID + email.
- Admin: review all issues, assign department staff, change status, create staff accounts.
- Department staff: view only issues assigned to their account and update to In Progress or Resolved.

NOTIFICATIONS
Notifications are attempted when a public issue is submitted (email to active admins),
when an issue is assigned (email and WhatsApp to staff), and when staff updates progress
(email to active admins). Delivery attempts and errors are stored in the notifications table.
No credentials are included in this project.

Configure email using environment variables before starting Flask:
  SMTP_HOST, SMTP_PORT (usually 587), SMTP_USERNAME, SMTP_PASSWORD, SMTP_FROM

Configure WhatsApp using Twilio WhatsApp credentials:
  TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN, TWILIO_WHATSAPP_FROM
Staff phone numbers must include country code, e.g. +91XXXXXXXXXX.
WhatsApp sandbox / approved sender and recipient opt-in requirements depend on your Twilio setup.
Without these environment variables, notifications are recorded as failed attempts; the application
still works and admins can see the reason in Recent notification attempts.

SECURITY NOTES
- Passwords are stored as Werkzeug password hashes, not plain text.
- Admin accounts are created through the Flask CLI; public registration is intentionally disabled.
- Admin creates department staff accounts from the admin workspace.
- Set FLASK_SECRET_KEY to a long random secret in your environment for stable secure sessions.
- For HTTPS deployment set COOKIE_SECURE=1. Do not expose Flask's debug server directly to the internet.
- Uploads are limited to 5 MB and image extensions PNG/JPG/JPEG/WEBP.
- This is a local academic project starter. Before public production deployment, add CSRF protection,
  HTTPS, rate limiting, malware scanning for uploads, stronger audit controls and a production WSGI server.

EXISTING SENSOR DASHBOARD
The existing dashboard HTML, CSS, JavaScript, zone APIs and SQLite sensor tables are retained.
Dashboard sensor readings remain simulated unless an ESP32 actually posts to /api/sensor-data.


GPS LOCATION PICKER UPDATE
- Public reporters must select an exact map pin before submitting a complaint.
- They can use the browser's current-location permission or click the map and drag the pin.
- GPS coordinates are stored in the issues table as latitude and longitude.
- Admin can open each complaint's exact pin from the admin dashboard.
- A reporter can also view the saved pin after tracking a complaint.
- Browser geolocation generally requires HTTPS on a deployed website (localhost is also treated as secure).
- If GPS permission is denied or unavailable, the user can manually click the map.
- Existing SQLite databases are migrated automatically when the app starts.
- Leaflet and OpenStreetMap tiles require an internet connection in the browser.
