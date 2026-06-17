@echo off
setlocal
cd /d "%~dp0"

echo ==============================================
echo Grand Content Hub V3 - Web App Launcher
echo ==============================================
echo.

where py >nul 2>nul
if %ERRORLEVEL% EQU 0 (
    set PYTHON_CMD=py -3
) else (
    where python >nul 2>nul
    if %ERRORLEVEL% EQU 0 (
        set PYTHON_CMD=python
    ) else (
        echo Python was not found.
        echo Install Python 3.11 or newer from https://www.python.org/downloads/windows/
        echo During installation tick: Add Python to PATH
        pause
        exit /b 1
    )
)

if not exist .venv (
    echo Creating local Python environment...
    %PYTHON_CMD% -m venv .venv
    if %ERRORLEVEL% NEQ 0 (
        echo Failed to create environment.
        pause
        exit /b 1
    )
)

echo Installing/updating requirements...
.venv\Scripts\python.exe -m pip install --upgrade pip
.venv\Scripts\python.exe -m pip install -r requirements.txt
if %ERRORLEVEL% NEQ 0 (
    echo Failed to install requirements.
    pause
    exit /b 1
)

echo.
echo Opening Grand Content Hub V3 in your browser...
start "" http://localhost:8501
.venv\Scripts\python.exe -m streamlit run app.py --server.port 8501 --server.address 127.0.0.1

echo.
echo App stopped.
pause
