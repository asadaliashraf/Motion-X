@echo off
setlocal enabledelayedexpansion

:: ============================================================================
::  GSD Analyzer - Automated Deployment Script for Windows Server
:: ============================================================================
::
::  PREREQUISITES (must be installed BEFORE running this script):
::    1. Python 3.10 or higher  (python.org)
::    2. Node.js 18 or higher   (nodejs.org)
::    3. MS SQL Server Express   (with Windows Authentication enabled)
::    4. ODBC Driver 17 for SQL Server
::    5. ffmpeg                  (added to system PATH)
::    6. NSSM                    (nssm.cc - extract to a folder)
::
::  USAGE:
::    Run as Administrator:  deploy.bat
::
:: ============================================================================

echo.
echo ============================================================
echo   GSD Analyzer - Automated Deployment
echo ============================================================
echo.

:: ---------------------------------------------------
:: Step 0: Check Admin Privileges
:: ---------------------------------------------------
net session >nul 2>&1
if %errorlevel% neq 0 (
    echo [ERROR] This script must be run as Administrator!
    echo         Right-click Command Prompt and select "Run as administrator"
    pause
    exit /b 1
)

:: ---------------------------------------------------
:: Step 1: Gather Configuration from User
:: ---------------------------------------------------
echo [STEP 1] Configuration
echo --------------------------------------------------------

:: Install Path
set "DEFAULT_INSTALL=C:\Apps\GSDAnalyzer"
set /p "INSTALL_DIR=Install directory [%DEFAULT_INSTALL%]: "
if "%INSTALL_DIR%"=="" set "INSTALL_DIR=%DEFAULT_INSTALL%"

:: App Port
set "DEFAULT_PORT=8000"
set /p "APP_PORT=Application port [%DEFAULT_PORT%]: "
if "%APP_PORT%"=="" set "APP_PORT=%DEFAULT_PORT%"

:: SQL Server Instance
set "DEFAULT_SQL=localhost\SQLEXPRESS"
set /p "SQL_SERVER=SQL Server instance [%DEFAULT_SQL%]: "
if "%SQL_SERVER%"=="" set "SQL_SERVER=%DEFAULT_SQL%"

:: Database Name
set "DEFAULT_DBNAME=GSDAnalyzer"
set /p "DB_NAME=Database name [%DEFAULT_DBNAME%]: "
if "%DB_NAME%"=="" set "DB_NAME=%DEFAULT_DBNAME%"

:: ODBC Driver
set "DEFAULT_DRIVER=ODBC Driver 17 for SQL Server"
set /p "DB_DRIVER=ODBC Driver [%DEFAULT_DRIVER%]: "
if "%DB_DRIVER%"=="" set "DB_DRIVER=%DEFAULT_DRIVER%"

:: Gemini API Key
set /p "GEMINI_KEY=Gemini API Key (required): "
if "%GEMINI_KEY%"=="" (
    echo [ERROR] Gemini API Key is required!
    pause
    exit /b 1
)

:: JWT Secret
set "DEFAULT_JWT=gsd-prod-%RANDOM%%RANDOM%%RANDOM%"
set /p "JWT_SECRET=JWT Secret Key [auto-generated]: "
if "%JWT_SECRET%"=="" set "JWT_SECRET=%DEFAULT_JWT%"

:: NSSM Path
set "DEFAULT_NSSM=C:\Tools\nssm\win64\nssm.exe"
set /p "NSSM_PATH=Path to nssm.exe [%DEFAULT_NSSM%]: "
if "%NSSM_PATH%"=="" set "NSSM_PATH=%DEFAULT_NSSM%"

:: Server IP (for CORS)
echo.
echo Finding server IP addresses:
ipconfig | findstr /C:"IPv4 Address"
echo.
set /p "SERVER_IP=Server IP address for network access (e.g. 192.168.1.100): "

echo.
echo --------------------------------------------------------
echo   Configuration Summary:
echo --------------------------------------------------------
echo   Install Dir  : %INSTALL_DIR%
echo   App Port     : %APP_PORT%
echo   SQL Server   : %SQL_SERVER%
echo   Database     : %DB_NAME%
echo   ODBC Driver  : %DB_DRIVER%
echo   Server IP    : %SERVER_IP%
echo   NSSM Path    : %NSSM_PATH%
echo --------------------------------------------------------
echo.
set /p "CONFIRM=Proceed with deployment? (Y/N): "
if /i not "%CONFIRM%"=="Y" (
    echo Deployment cancelled.
    pause
    exit /b 0
)

:: ---------------------------------------------------
:: Step 2: Verify Prerequisites
:: ---------------------------------------------------
echo.
echo [STEP 2] Verifying prerequisites...

python --version >nul 2>&1
if %errorlevel% neq 0 (
    echo [ERROR] Python is not installed or not in PATH!
    pause
    exit /b 1
)
echo   [OK] Python found
for /f "tokens=2" %%i in ('python --version 2^>^&1') do echo        Version: %%i

node --version >nul 2>&1
if %errorlevel% neq 0 (
    echo [ERROR] Node.js is not installed or not in PATH!
    pause
    exit /b 1
)
echo   [OK] Node.js found

ffmpeg -version >nul 2>&1
if %errorlevel% neq 0 (
    echo [ERROR] ffmpeg is not installed or not in PATH!
    pause
    exit /b 1
)
echo   [OK] ffmpeg found

if not exist "%NSSM_PATH%" (
    echo [ERROR] NSSM not found at: %NSSM_PATH%
    echo         Download from nssm.cc and provide the correct path.
    pause
    exit /b 1
)
echo   [OK] NSSM found

sqlcmd -S "%SQL_SERVER%" -Q "SELECT 1" -C -l 5 >nul 2>&1
if %errorlevel% neq 0 (
    echo [ERROR] Cannot connect to SQL Server at: %SQL_SERVER%
    echo         Make sure SQL Server is running and accessible.
    pause
    exit /b 1
)
echo   [OK] SQL Server accessible

echo.
echo   All prerequisites verified!

:: ---------------------------------------------------
:: Step 3: Copy Application Files
:: ---------------------------------------------------
echo.
echo [STEP 3] Copying application files to %INSTALL_DIR%...

:: Get the directory where this deploy.bat script is located
set "SCRIPT_DIR=%~dp0"
:: Go one level up to get the project root
set "PROJECT_ROOT=%SCRIPT_DIR%.."

if not exist "%INSTALL_DIR%" mkdir "%INSTALL_DIR%"
if not exist "%INSTALL_DIR%\logs" mkdir "%INSTALL_DIR%\logs"

:: Copy backend and frontend
xcopy "%PROJECT_ROOT%\backend" "%INSTALL_DIR%\backend\" /E /I /Y /Q >nul
xcopy "%PROJECT_ROOT%\frontend" "%INSTALL_DIR%\frontend\" /E /I /Y /Q >nul

:: Skip node_modules and venv if they exist (will be recreated)
if exist "%INSTALL_DIR%\frontend\node_modules" rmdir /s /q "%INSTALL_DIR%\frontend\node_modules"
if exist "%INSTALL_DIR%\backend\venv" rmdir /s /q "%INSTALL_DIR%\backend\venv"

echo   [OK] Files copied

:: ---------------------------------------------------
:: Step 4: Create .env File
:: ---------------------------------------------------
echo.
echo [STEP 4] Creating environment configuration...

(
    echo # GSD Analyzer - Production Environment
    echo GEMINI_API_KEY=%GEMINI_KEY%
    echo JWT_SECRET_KEY=%JWT_SECRET%
    echo DB_SERVER=%SQL_SERVER%
    echo DB_NAME=%DB_NAME%
    echo DB_DRIVER=%DB_DRIVER%
    echo ACCESS_TOKEN_EXPIRE_MINUTES=480
    echo REFRESH_TOKEN_EXPIRE_DAYS=30
) > "%INSTALL_DIR%\backend\.env"

echo   [OK] .env file created

:: ---------------------------------------------------
:: Step 5: Update CORS Origins
:: ---------------------------------------------------
echo.
echo [STEP 5] Updating CORS configuration...

:: Use PowerShell to update CORS in config.py (handles complex string replacement)
powershell -Command "(Get-Content '%INSTALL_DIR%\backend\config.py') -replace 'CORS_ORIGINS = \[.*\]', 'CORS_ORIGINS = [\"http://localhost:%APP_PORT%\", \"http://127.0.0.1:%APP_PORT%\", \"http://%SERVER_IP%:%APP_PORT%\", \"http://%SERVER_IP%\"]' | Set-Content '%INSTALL_DIR%\backend\config.py'"

:: Update port if not default
if not "%APP_PORT%"=="8000" (
    powershell -Command "(Get-Content '%INSTALL_DIR%\backend\config.py') -replace 'BACKEND_PORT = 8000', 'BACKEND_PORT = %APP_PORT%' | Set-Content '%INSTALL_DIR%\backend\config.py'"
)

echo   [OK] CORS and port configured

:: ---------------------------------------------------
:: Step 6: Set Up Python Virtual Environment
:: ---------------------------------------------------
echo.
echo [STEP 6] Setting up Python virtual environment...

cd /d "%INSTALL_DIR%\backend"
python -m venv venv
if %errorlevel% neq 0 (
    echo [ERROR] Failed to create virtual environment!
    pause
    exit /b 1
)

call venv\Scripts\activate.bat

echo   Installing Python dependencies (this may take a few minutes)...
pip install -r requirements.txt --quiet --disable-pip-version-check
if %errorlevel% neq 0 (
    echo [ERROR] Failed to install Python dependencies!
    echo         Check the output above for errors.
    pause
    exit /b 1
)

echo   [OK] Python environment ready

:: ---------------------------------------------------
:: Step 7: Build Frontend
:: ---------------------------------------------------
echo.
echo [STEP 7] Building React frontend...

cd /d "%INSTALL_DIR%\frontend"
call npm install --silent 2>nul
if %errorlevel% neq 0 (
    echo [ERROR] npm install failed!
    pause
    exit /b 1
)

call npm run build 2>nul
if %errorlevel% neq 0 (
    echo [ERROR] Frontend build failed!
    pause
    exit /b 1
)

echo   [OK] Frontend built

:: ---------------------------------------------------
:: Step 8: Grant SQL Server Access to SYSTEM Account
:: ---------------------------------------------------
echo.
echo [STEP 8] Configuring SQL Server access...

sqlcmd -S "%SQL_SERVER%" -Q "IF NOT EXISTS (SELECT 1 FROM sys.server_principals WHERE name='NT AUTHORITY\SYSTEM') CREATE LOGIN [NT AUTHORITY\SYSTEM] FROM WINDOWS; IF IS_SRVROLEMEMBER('sysadmin', 'NT AUTHORITY\SYSTEM') = 0 ALTER SERVER ROLE sysadmin ADD MEMBER [NT AUTHORITY\SYSTEM];" -C >nul 2>&1

echo   [OK] SQL Server access configured for service account

:: ---------------------------------------------------
:: Step 9: Test Backend Startup
:: ---------------------------------------------------
echo.
echo [STEP 9] Testing backend startup...

cd /d "%INSTALL_DIR%\backend"
call venv\Scripts\activate.bat

:: Quick test: import the app to check for errors
python -c "import main; print('[OK] Application imports successfully')" 2>&1
if %errorlevel% neq 0 (
    echo [WARNING] Backend test had errors - check logs after service starts
)

:: ---------------------------------------------------
:: Step 10: Install Windows Service
:: ---------------------------------------------------
echo.
echo [STEP 10] Installing Windows service...

:: Remove existing service if present
"%NSSM_PATH%" stop GSDAnalyzer >nul 2>&1
"%NSSM_PATH%" remove GSDAnalyzer confirm >nul 2>&1

:: Install new service
"%NSSM_PATH%" install GSDAnalyzer "%INSTALL_DIR%\backend\venv\Scripts\python.exe"
"%NSSM_PATH%" set GSDAnalyzer AppParameters "-m uvicorn main:app --host 0.0.0.0 --port %APP_PORT%"
"%NSSM_PATH%" set GSDAnalyzer AppDirectory "%INSTALL_DIR%\backend"
"%NSSM_PATH%" set GSDAnalyzer AppStdout "%INSTALL_DIR%\logs\stdout.log"
"%NSSM_PATH%" set GSDAnalyzer AppStderr "%INSTALL_DIR%\logs\stderr.log"
"%NSSM_PATH%" set GSDAnalyzer AppStdoutCreationDisposition 4
"%NSSM_PATH%" set GSDAnalyzer AppStderrCreationDisposition 4
"%NSSM_PATH%" set GSDAnalyzer AppRotateFiles 1
"%NSSM_PATH%" set GSDAnalyzer AppRotateBytes 10485760
"%NSSM_PATH%" set GSDAnalyzer Description "GSD Analyzer - AI Motion Analysis"
"%NSSM_PATH%" set GSDAnalyzer Start SERVICE_AUTO_START

echo   [OK] Service installed

:: ---------------------------------------------------
:: Step 11: Open Firewall Port
:: ---------------------------------------------------
echo.
echo [STEP 11] Configuring firewall...

netsh advfirewall firewall delete rule name="GSD Analyzer" >nul 2>&1
netsh advfirewall firewall add rule name="GSD Analyzer" dir=in action=allow protocol=TCP localport=%APP_PORT% >nul

echo   [OK] Firewall port %APP_PORT% opened

:: ---------------------------------------------------
:: Step 12: Start the Service
:: ---------------------------------------------------
echo.
echo [STEP 12] Starting GSD Analyzer service...

"%NSSM_PATH%" start GSDAnalyzer

:: Wait a moment for startup
timeout /t 5 /nobreak >nul

"%NSSM_PATH%" status GSDAnalyzer | findstr "SERVICE_RUNNING" >nul
if %errorlevel% equ 0 (
    echo   [OK] Service is running!
) else (
    echo   [WARNING] Service may not have started. Check logs:
    echo             %INSTALL_DIR%\logs\stderr.log
)

:: ---------------------------------------------------
:: Done!
:: ---------------------------------------------------
echo.
echo ============================================================
echo   DEPLOYMENT COMPLETE!
echo ============================================================
echo.
echo   Application URL:  http://localhost:%APP_PORT%
echo   Network URL:      http://%SERVER_IP%:%APP_PORT%
echo.
echo   Log files:        %INSTALL_DIR%\logs\
echo   Config file:      %INSTALL_DIR%\backend\.env
echo.
echo   Service Commands (run as Admin):
echo     Start:    "%NSSM_PATH%" start GSDAnalyzer
echo     Stop:     "%NSSM_PATH%" stop GSDAnalyzer
echo     Restart:  "%NSSM_PATH%" restart GSDAnalyzer
echo     Status:   "%NSSM_PATH%" status GSDAnalyzer
echo     Remove:   "%NSSM_PATH%" remove GSDAnalyzer confirm
echo.
echo   IMPORTANT: Open http://%SERVER_IP%:%APP_PORT% and register
echo   the first user account. The first user will be the admin.
echo ============================================================
echo.
pause
