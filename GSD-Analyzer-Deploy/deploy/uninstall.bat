@echo off
setlocal

:: ============================================================================
::  GSD Analyzer - Uninstall Script
:: ============================================================================

echo.
echo ============================================================
echo   GSD Analyzer - Uninstall
echo ============================================================
echo.

net session >nul 2>&1
if %errorlevel% neq 0 (
    echo [ERROR] This script must be run as Administrator!
    pause
    exit /b 1
)

set "DEFAULT_INSTALL=C:\Apps\GSDAnalyzer"
set /p "INSTALL_DIR=Install directory to remove [%DEFAULT_INSTALL%]: "
if "%INSTALL_DIR%"=="" set "INSTALL_DIR=%DEFAULT_INSTALL%"

set "DEFAULT_NSSM=C:\Tools\nssm\win64\nssm.exe"
set /p "NSSM_PATH=Path to nssm.exe [%DEFAULT_NSSM%]: "
if "%NSSM_PATH%"=="" set "NSSM_PATH=%DEFAULT_NSSM%"

echo.
set /p "CONFIRM=This will stop and remove the GSD Analyzer service. Continue? (Y/N): "
if /i not "%CONFIRM%"=="Y" (
    echo Cancelled.
    pause
    exit /b 0
)

echo.
echo Stopping service...
"%NSSM_PATH%" stop GSDAnalyzer >nul 2>&1

echo Removing service...
"%NSSM_PATH%" remove GSDAnalyzer confirm >nul 2>&1

echo Removing firewall rule...
netsh advfirewall firewall delete rule name="GSD Analyzer" >nul 2>&1

echo.
set /p "DELETE_FILES=Delete application files at %INSTALL_DIR%? (Y/N): "
if /i "%DELETE_FILES%"=="Y" (
    echo Deleting files...
    rmdir /s /q "%INSTALL_DIR%" 2>nul
    echo   [OK] Files deleted
)

echo.
set /p "DELETE_DB=Delete the GSDAnalyzer database from SQL Server? (Y/N): "
if /i "%DELETE_DB%"=="Y" (
    set "DEFAULT_SQL=localhost\SQLEXPRESS"
    set /p "SQL_SERVER=SQL Server instance [!DEFAULT_SQL!]: "
    if "!SQL_SERVER!"=="" set "SQL_SERVER=!DEFAULT_SQL!"
    sqlcmd -S "!SQL_SERVER!" -Q "DROP DATABASE IF EXISTS [GSDAnalyzer];" -C >nul 2>&1
    echo   [OK] Database deleted
)

echo.
echo ============================================================
echo   Uninstall complete.
echo ============================================================
echo.
pause
