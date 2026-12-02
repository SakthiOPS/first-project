@echo off
REM Loads the DEMONSTRATION catalogue (328 products, no barcodes). Safe to run twice.
cd /d "%~dp0..\backend"
call .venv\Scripts\activate.bat
python manage.py seed_demo_catalogue
