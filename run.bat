@echo off
echo ========================================
echo  GSD Motion Analyzer
echo  Starting Backend + Frontend...
echo ========================================
echo.

:: Start Backend
echo Starting FastAPI backend on port 8000...
start "GSD-Backend" cmd /k "cd /d "%~dp0backend" && python -m uvicorn main:app --reload --host 0.0.0.0 --port 8000"

:: Wait for backend to start
timeout /t 3 /nobreak > nul

:: Start Frontend
echo Starting React frontend on port 5173...
start "GSD-Frontend" cmd /k "cd /d "%~dp0frontend" && npm.cmd run dev"

echo.
echo ========================================
echo  Backend:  http://localhost:8000
echo  Frontend: http://localhost:5173
echo  API Docs: http://localhost:8000/docs
echo ========================================
echo.
echo Press any key to open the app in your browser...
pause > nul
start http://localhost:5173
