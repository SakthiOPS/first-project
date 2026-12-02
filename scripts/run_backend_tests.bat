@echo off
REM Runs the automated tests against MySQL (needs the test_nisha_pos grant in create_database.sql).
REM For a quick run without MySQL:  set DB_ENGINE=sqlite   before running this script.
cd /d "%~dp0..\backend"
call .venv\Scripts\activate.bat
python manage.py test apps --verbosity 2
