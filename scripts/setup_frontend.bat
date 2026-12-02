@echo off
cd /d "%~dp0..\frontend"
if not exist .env.local copy .env.example .env.local >nul
call npm install
if errorlevel 1 (
  echo npm install FAILED - see docs\SETUP_WINDOWS.md
  exit /b 1
)
echo Frontend dependencies installed. Start it with scripts\run_frontend.bat
