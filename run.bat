@echo off
REM One-command launcher for Windows:  run.bat   (or run.bat --empty for an empty database)
cd /d "%~dp0"
if not exist .venv ( python -m venv .venv )
call .venv\Scripts\activate.bat
pip install -q -r requirements.txt
if not exist foundit.db (
  if not "%1"=="--empty" (
    echo Loading demo data ^(flagged as demo; remove later with: python scripts\clear_demo.py^)
    python scripts\seed_demo_db.py >nul
  )
)
echo.
echo   FoundIt is starting -^>  http://127.0.0.1:8000   (Ctrl+C to stop)
echo.
uvicorn app.main:app --host 0.0.0.0 --port 8000
