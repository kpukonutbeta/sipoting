@echo off
echo =======================================================
echo Starting Web Portal on http://localhost:8000...
echo =======================================================
echo.
echo Portal Web is launching. Press Ctrl+C in this window to stop.
echo.
"%~dp0venv\Scripts\python.exe" manage.py runserver localhost:8000
pause
