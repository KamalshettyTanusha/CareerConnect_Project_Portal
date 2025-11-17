# Job Portal (Flask + MySQL) — Run Instructions

## Prerequisites
- Python 3.10+ installed
- MySQL server installed and running locally (or accessible remotely)
- VS Code (recommended)

## 1) Clone / copy project and open VS Code
Open the folder `job_portal` in VS Code.

## 2) Create & activate Python virtual environment
PowerShell (Windows):
```powershell
python -m venv venv
.\venv\Scripts\activate
macOS / Linux:

bash
Copy code
python3 -m venv venv
source venv/bin/activate
3) Install dependencies
bash
Copy code
pip install --upgrade pip
pip install -r requirements.txt
4) Create MySQL database & user (example)
Log into MySQL:

sql
Copy code
-- Example SQL (run in MySQL client)
CREATE DATABASE job_portal_db CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER 'jobuser'@'localhost' IDENTIFIED BY 'jobpass';
GRANT ALL PRIVILEGES ON job_portal_db.* TO 'jobuser'@'localhost';
FLUSH PRIVILEGES;
Update .env (or set environment variable) with:

ini
Copy code
DATABASE_URL=mysql+pymysql://jobuser:jobpass@localhost:3306/job_portal_db
SECRET_KEY=change_this_secret
UPLOAD_FOLDER=uploads
ALLOWED_EXTENSIONS=pdf,doc,docx
5) Initialize database (creates tables & default admin)
Set FLASK_APP and run init:
PowerShell:

powershell
Copy code
set FLASK_APP=app.py
python -m flask init-db
macOS/Linux:

bash
Copy code
export FLASK_APP=app.py
python3 -m flask init-db
This creates a default admin:

username: admin

password: admin

6) Run the application
bash
Copy code
python app.py
Open http://127.0.0.1:5000 in your browser.

7) Admin workflow
Login at /admin/login using admin/admin.

Post jobs at /admin/post_job.

View applicants and download Resumes from the admin dashboard.