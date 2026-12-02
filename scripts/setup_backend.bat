@echo off
setlocal
cd /d "%~dp0..\backend"

if not exist .venv (
  echo Creating virtual environment...
  py -3 -m venv .venv || goto :err
)
call .venv\Scripts\activate.bat

if not exist .env (
  copy .env.example .env >nul
  echo.
  echo Created backend\.env from the template.
  echo EDIT backend\.env now: set DB_PASSWORD to match scripts\create_database.sql,
  echo then run this script again.
  pause
  exit /b 0
)

python -m pip install --upgrade pip || goto :err
pip install -r requirements.txt || goto :err
python manage.py makemigrations || goto :err
python manage.py migrate || goto :err
python manage.py create_initial_accounts || goto :err
echo.
echo Backend setup finished. Start it with scripts\run_backend.bat
exit /b 0

:err
echo.
echo SETUP FAILED - read the error above (see docs\SETUP_WINDOWS.md, Troubleshooting).
exit /b 1
