@echo off
setlocal enabledelayedexpansion

:: ============================================================================
::  GSD Analyzer - Package Builder
::  Creates a clean deployment ZIP ready for server installation
:: ============================================================================

echo.
echo ============================================================
echo   GSD Analyzer - Building Deployment Package
echo ============================================================
echo.

:: Get paths
set "SCRIPT_DIR=%~dp0"
set "PROJECT_ROOT=%SCRIPT_DIR%.."
set "STAGING=C:\Temp\GSD-Analyzer-Deploy"
set "OUTPUT=%PROJECT_ROOT%\GSD-Analyzer-Deploy.zip"

:: Clean staging area
echo [1/6] Cleaning staging area...
if exist "%STAGING%" rmdir /s /q "%STAGING%"
mkdir "%STAGING%"
mkdir "%STAGING%\backend"
mkdir "%STAGING%\backend\core"
mkdir "%STAGING%\backend\data"
mkdir "%STAGING%\backend\models"
mkdir "%STAGING%\backend\routers"
mkdir "%STAGING%\backend\services"
mkdir "%STAGING%\backend\uploads"
mkdir "%STAGING%\backend\outputs"
mkdir "%STAGING%\frontend"
mkdir "%STAGING%\deploy"

:: Copy backend (excluding venv, __pycache__, uploads content, outputs content)
echo [2/6] Copying backend files...
copy "%PROJECT_ROOT%\backend\main.py" "%STAGING%\backend\" >nul
copy "%PROJECT_ROOT%\backend\config.py" "%STAGING%\backend\" >nul
copy "%PROJECT_ROOT%\backend\database.py" "%STAGING%\backend\" >nul
copy "%PROJECT_ROOT%\backend\requirements.txt" "%STAGING%\backend\" >nul
copy "%PROJECT_ROOT%\backend\learned_corrections.json" "%STAGING%\backend\" >nul 2>&1

:: Copy backend subdirectories
xcopy "%PROJECT_ROOT%\backend\core" "%STAGING%\backend\core\" /E /Y /Q >nul
xcopy "%PROJECT_ROOT%\backend\data" "%STAGING%\backend\data\" /E /Y /Q >nul
xcopy "%PROJECT_ROOT%\backend\models" "%STAGING%\backend\models\" /E /Y /Q >nul
xcopy "%PROJECT_ROOT%\backend\routers" "%STAGING%\backend\routers\" /E /Y /Q >nul
xcopy "%PROJECT_ROOT%\backend\services" "%STAGING%\backend\services\" /E /Y /Q >nul

:: Remove __pycache__ from all backend dirs
for /d /r "%STAGING%\backend" %%d in (__pycache__) do (
    if exist "%%d" rmdir /s /q "%%d"
)

:: Create empty .env template (no real keys)
(
    echo # GSD Analyzer - Environment Configuration
    echo # These values will be set by the deploy.bat script
    echo GEMINI_API_KEY=your-key-here
    echo JWT_SECRET_KEY=change-me
    echo DB_SERVER=localhost\SQLEXPRESS
    echo DB_NAME=GSDAnalyzer
    echo DB_DRIVER=ODBC Driver 17 for SQL Server
) > "%STAGING%\backend\.env.template"

:: Copy frontend (excluding node_modules, dist)
echo [3/6] Copying frontend files...
xcopy "%PROJECT_ROOT%\frontend\src" "%STAGING%\frontend\src\" /E /Y /Q >nul
xcopy "%PROJECT_ROOT%\frontend\public" "%STAGING%\frontend\public\" /E /Y /Q >nul
copy "%PROJECT_ROOT%\frontend\package.json" "%STAGING%\frontend\" >nul
copy "%PROJECT_ROOT%\frontend\package-lock.json" "%STAGING%\frontend\" >nul 2>&1
copy "%PROJECT_ROOT%\frontend\vite.config.ts" "%STAGING%\frontend\" >nul
copy "%PROJECT_ROOT%\frontend\tsconfig.json" "%STAGING%\frontend\" >nul
copy "%PROJECT_ROOT%\frontend\tsconfig.app.json" "%STAGING%\frontend\" >nul 2>&1
copy "%PROJECT_ROOT%\frontend\tsconfig.node.json" "%STAGING%\frontend\" >nul 2>&1
copy "%PROJECT_ROOT%\frontend\eslint.config.js" "%STAGING%\frontend\" >nul 2>&1
copy "%PROJECT_ROOT%\frontend\index.html" "%STAGING%\frontend\" >nul
copy "%PROJECT_ROOT%\frontend\postcss.config.js" "%STAGING%\frontend\" >nul 2>&1
copy "%PROJECT_ROOT%\frontend\tailwind.config.js" "%STAGING%\frontend\" >nul 2>&1
copy "%PROJECT_ROOT%\frontend\components.json" "%STAGING%\frontend\" >nul 2>&1

:: Copy deploy scripts
echo [4/6] Copying deployment scripts...
copy "%PROJECT_ROOT%\deploy\deploy.bat" "%STAGING%\deploy\" >nul
copy "%PROJECT_ROOT%\deploy\uninstall.bat" "%STAGING%\deploy\" >nul
copy "%PROJECT_ROOT%\deploy\DEPLOYMENT_GUIDE.html" "%STAGING%\deploy\" >nul
copy "%PROJECT_ROOT%\deploy\DEPLOYMENT_GUIDE.txt" "%STAGING%\deploy\" >nul

:: Create a README in the root
echo [5/6] Creating README...
(
    echo ===========================================================
    echo   GSD Analyzer - Deployment Package
    echo ===========================================================
    echo.
    echo   QUICK START:
    echo.
    echo   1. Install prerequisites ^(see deploy\DEPLOYMENT_GUIDE.html^)
    echo      - Python 3.10+
    echo      - Node.js 18+
    echo      - MS SQL Server Express
    echo      - ODBC Driver 17 for SQL Server
    echo      - ffmpeg
    echo      - NSSM ^(nssm.cc^)
    echo.
    echo   2. Open Command Prompt as Administrator
    echo.
    echo   3. Run:  deploy\deploy.bat
    echo.
    echo   4. Answer the prompts and wait ~5-10 minutes
    echo.
    echo   5. Open http://SERVER_IP:8000 in a browser
    echo.
    echo   For detailed instructions, open:
    echo     deploy\DEPLOYMENT_GUIDE.html ^(in a web browser^)
    echo.
    echo ===========================================================
) > "%STAGING%\README.txt"

:: Create ZIP using PowerShell
echo [6/6] Creating ZIP file...
if exist "%OUTPUT%" del "%OUTPUT%"
powershell -Command "Compress-Archive -Path '%STAGING%\*' -DestinationPath '%OUTPUT%' -Force"

if exist "%OUTPUT%" (
    echo.
    echo ============================================================
    echo   Package created successfully!
    echo ============================================================
    echo.
    echo   ZIP file: %OUTPUT%
    echo.
    for %%F in ("%OUTPUT%") do echo   Size: %%~zF bytes
    echo.
    echo   Transfer this ZIP to the server, extract it,
    echo   and run deploy\deploy.bat as Administrator.
    echo ============================================================
) else (
    echo.
    echo [ERROR] Failed to create ZIP file!
    echo         Make sure PowerShell is available.
)

:: Clean up staging
rmdir /s /q "%STAGING%" >nul 2>&1

echo.
pause
