@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  where py >nul 2>nul
  if errorlevel 1 (
    python -m venv .venv
  ) else (
    py -3 -m venv .venv
  )
)
if not exist ".venv\Scripts\python.exe" goto fail
set "PYEXE=.venv\Scripts\python.exe"
set "DATABASE_URL=sqlite:///db.sqlite3"
"%PYEXE%" -m pip install -r requirements.txt || goto fail
"%PYEXE%" manage.py migrate || goto fail
if not exist ".demo-seeded" (
  "%PYEXE%" manage.py seed_demo || goto fail
  echo initialized>".demo-seeded"
)
"%PYEXE%" manage.py check || goto fail
"%PYEXE%" manage.py test market || goto fail
echo Open http://127.0.0.1:8000 in your browser. Press Ctrl+C to stop.
"%PYEXE%" manage.py runserver
exit /b
:fail
echo Setup stopped. Read the error above. Python 3.12 and an internet connection are needed for first setup.
pause
exit /b 1
