# ITI Digital Attendance Tracking System

A starter production-style web application for managing ITI trainees and recording daily attendance.

## Features
- Admin and instructor login with hashed passwords
- Role-based access (admin can manage accounts and deactivate trainees)
- Trainee create, edit and list
- Attendance by date and trade; Present, Absent, Leave
- Monthly/date-range reports and CSV export
- MySQL storage, parameterized SQL queries and CSRF token checks

## Requirements
- Python 3.10+
- MySQL Server 8+
- A modern browser

## Setup (Windows)
1. Install Python and MySQL Server. Start the MySQL service.
2. Open Command Prompt in this project folder.
3. Create and activate a virtual environment:
   ```bat
   python -m venv venv
   venv\Scripts\activate
   ```
4. Install dependencies:
   ```bat
   pip install -r requirements.txt
   ```
5. Copy `.env.example` to `.env` and edit the MySQL username/password. Set a long random `SECRET_KEY`.
6. Import the database:
   ```bat
   mysql -u root -p < schema.sql
   ```
   Alternatively, open `schema.sql` in MySQL Workbench and execute it.
7. Create the first administrator:
   ```bat
   python seed_admin.py
   ```
   Enter a username and password when prompted.
8. Start the website:
   ```bat
   python app.py
   ```
9. Open http://127.0.0.1:5000 and sign in with the administrator credentials.

## First-use workflow
1. Sign in as administrator.
2. Add instructors under **Users**.
3. Add trainees under **Trainees**. Roll number must be unique.
4. Open **Mark Attendance**, choose a date and optionally a trade, set each trainee's status and save.
5. Use **Reports** to choose a date range and export a CSV.

## Database tables
- `users`: administrator/instructor accounts
- `trainees`: roll number, name, trade, batch and phone
- `attendance`: one status per trainee per date

## Important deployment notes
This is an educational starter application. Before exposing it to the public internet:
- Use HTTPS and a production WSGI server (for example Waitress on Windows or Gunicorn on Linux); do not use Flask's development server.
- Set a strong random `SECRET_KEY`; keep `.env` private and out of source control.
- Configure secure session cookies, database backups, least-privilege MySQL credentials and firewall rules.
- Add institute-specific privacy, retention and access policies. Do not collect unnecessary personal data.
- Review and test the application for your institute's requirements before live use.
