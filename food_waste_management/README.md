# Food Waste Reduction & Expiry Management System

A Flask + MySQL project for tracking food inventory, expiry dates, alerts, donations and reports.

## Requirements
- Python 3.10+
- MySQL Server
- A terminal / command prompt

## Setup (Windows)
1. Install Python and MySQL.
2. Create the database:
   ```sql
   CREATE DATABASE food_waste_db;
   ```
3. Open this project folder in VS Code.
4. Create and activate a virtual environment:
   ```bat
   py -m venv venv
   venv\Scripts\activate
   ```
5. Install packages:
   ```bat
   pip install -r requirements.txt
   ```
6. Copy `.env.example` to `.env` and edit the MySQL username/password.
7. Set the environment variable before running (or use `python-dotenv` by adding `from dotenv import load_dotenv; load_dotenv()` near the top of app.py):
   ```bat
   set DATABASE_URL=mysql+pymysql://root:YOUR_PASSWORD@localhost/food_waste_db
   set SECRET_KEY=replace-this-with-a-random-secret
   ```
8. Create tables:
   ```bat
   flask --app app init-db
   ```
9. Run:
   ```bat
   flask --app app run --debug
   ```
10. Open http://127.0.0.1:5000

## Create an administrator
After creating tables, run:
```bat
set ADMIN_EMAIL=admin@example.com
set ADMIN_PASSWORD=ChangeThisPassword123
flask --app app create-admin
```
Then sign in using those credentials and visit `/admin`.

## Features
- User registration, login and logout
- User-specific food inventory CRUD
- Expiry status calculated automatically:
  - Fresh: more than 3 days remaining
  - Near Expiry: 0–3 days remaining
  - Expired: expiry date has passed
- Near-expiry and expired alerts
- Donation recording (expired food cannot be donated; quantity is checked)
- Dashboard and summary reports
- Admin overview of users and inventory

## Notes / project limitations
- The sample notification system displays alerts in the web application; it does not send SMS or email.
- Donation entries are records for coordination. Always verify food safety, storage conditions, recipient acceptance and applicable local rules before donating.
- For real deployment, use HTTPS, a strong SECRET_KEY, CSRF protection, rate limiting, backups, and proper production hosting. Do not use Flask debug mode in production.
- The percentage reduction in food waste is a project target, not a guaranteed result. Measure it using baseline and follow-up weighing/records.
