@echo off
echo =======================================================
echo Starting Web Portal on http://0.0.0.0...
echo =======================================================
echo.
echo Portal Web is launching. Press Ctrl+C in this window to stop.
echo.
"%~dp0venv\Scripts\python.exe" manage.py runserver 0.0.0.0:8000
pause
