@echo off
setlocal
cd /d "%~dp0"

echo ==============================================
echo Build GrandContentHubV3.exe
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
        echo Python was not found. Install Python 3.11 or newer first.
        pause
        exit /b 1
    )
)

if not exist .venv (
    %PYTHON_CMD% -m venv .venv
)

.venv\Scripts\python.exe -m pip install --upgrade pip
.venv\Scripts\python.exe -m pip install -r requirements.txt pyinstaller

rmdir /s /q build 2>nul
rmdir /s /q dist 2>nul

.venv\Scripts\pyinstaller.exe ^
  --noconfirm ^
  --clean ^
  --onefile ^
  --name GrandContentHubV3 ^
  --collect-all streamlit ^
  --collect-all altair ^
  --collect-all pydeck ^
  --collect-all pandas ^
  --collect-all openpyxl ^
  --collect-all dotenv ^
  --collect-all PIL ^
  --hidden-import=streamlit.web.cli ^
  --hidden-import=src.providers.local_catalog ^
  --add-data "app.py;." ^
  --add-data "src;src" ^
  --add-data "assets;assets" ^
  --add-data "data;data" ^
  --add-data ".streamlit;.streamlit" ^
  --add-data "sample_input.csv;." ^
  --add-data "input_template.xlsx;." ^
  desktop_launcher.py

if %ERRORLEVEL% NEQ 0 (
    echo.
    echo Build failed.
    pause
    exit /b 1
)

echo.
echo Done. Your EXE is here:
echo dist\GrandContentHubV3.exe
echo.
pause
