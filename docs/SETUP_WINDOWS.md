# Windows setup (Stage 1)

## 1. Install prerequisites
* **Python 3.12** (3.11 also fine) from python.org - tick "Add python.exe to PATH" and keep the `py` launcher.
* **Node.js 20 LTS** from nodejs.org.
* **MySQL 8.x** (MySQL Installer). Remember the root password.

## 2. Create the database
Open *MySQL 8.0 Command Line Client* (or Workbench), edit the password in `scripts\create_database.sql`, then run:

```
mysql -u root -p < scripts\create_database.sql
```

## 3. Backend
Double-click `scripts\setup_backend.bat`.
* First run: it creates `backend\.env`, then stops. Open `backend\.env` in Notepad and set `DB_PASSWORD`
  to the password you used in step 2. (Leave `DJANGO_DEBUG=True` for development.)
* Run `scripts\setup_backend.bat` again. It installs packages, **generates migrations**
  (`makemigrations` for every app), applies them, and creates the three initial accounts.
* Commit the generated `backend\apps\*\migrations\0001_initial.py` files to Git afterwards.

Start the API: `scripts\run_backend.bat` (http://127.0.0.1:8000, health check at `/api/health/`).

Optional demo products: `scripts\seed_demo_catalogue.bat` (328 demo products, flagged DEMO, no barcodes).

### Thermal printer (optional)
* Browser printing: choose the printer's driver in the browser print dialog; the receipt sets `@page` size 80mm/58mm.
* ESC/POS from the server PC: in *Settings* enter the Windows printer name (needs `pip install pywin32` inside `backend\.venv`) **or** the printer's network IP (port 9100).

## 4. Frontend
Double-click `scripts\setup_frontend.bat`, then `scripts\run_frontend.bat`.
Open http://localhost:5173/cashier-login (or `/admin-login`, `/inspector-login`).

## 5. Run the automated tests
`scripts\run_backend_tests.bat`. Needs the `test_nisha_pos` grant from `create_database.sql`.
To test without MySQL: in a Command Prompt run `set DB_ENGINE=sqlite` and then the script.

## Troubleshooting
* **`mysqlclient` fails to install** - use Python 3.11/3.12 64-bit (wheels exist), upgrade pip, or temporarily set
  `DB_ENGINE=sqlite` in `.env` to try the app without MySQL.
* **`Access denied for user`** - the `DB_USER`/`DB_PASSWORD` in `.env` differ from the SQL script.
* **Login page shows "Cannot reach the server"** - the backend is not running on port 8000.
* **`create_initial_accounts` says "Refusing to run"** - `DJANGO_DEBUG` is not `True`.
* **Too many login attempts** - the login page is throttled to 10 attempts/minute per address.
