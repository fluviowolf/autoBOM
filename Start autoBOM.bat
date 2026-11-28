@echo off
setlocal
set "APP_DIR=%~dp0"

if exist "%APP_DIR%.venv\Scripts\pythonw.exe" (
    start "" "%APP_DIR%.venv\Scripts\pythonw.exe" "%APP_DIR%autoBOM_launcher.pyw"
    exit /b
)
if exist "%APP_DIR%Archive\.venv\Scripts\pythonw.exe" (
    start "" "%APP_DIR%Archive\.venv\Scripts\pythonw.exe" "%APP_DIR%autoBOM_launcher.pyw"
    exit /b
)

where py.exe >nul 2>&1
if not errorlevel 1 (
    for /f "delims=" %%P in ('py -3 -c "import sys; print(sys.executable)" 2^>nul') do set "PYTHON=%%P"
)
if defined PYTHON (
    for %%P in ("%PYTHON%") do (
        if exist "%%~dpPpythonw.exe" (
            start "" "%%~dpPpythonw.exe" "%APP_DIR%autoBOM_launcher.pyw"
            exit /b
        )
    )
)

where pythonw.exe >nul 2>&1
if not errorlevel 1 (
    start "" pythonw.exe "%APP_DIR%autoBOM_launcher.pyw"
    exit /b
)

powershell.exe -NoProfile -Command "Add-Type -AssemblyName System.Windows.Forms; [System.Windows.Forms.MessageBox]::Show('Python 3 with tkinter is required to run autoBOM. Install Python and open this launcher again.', 'autoBOM', 'OK', 'Error') | Out-Null"
exit /b 1
