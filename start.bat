@echo off
setlocal EnableExtensions

set "ROOT_DIR=%~dp0"
if "%ROOT_DIR:~-1%"=="\" set "ROOT_DIR=%ROOT_DIR:~0,-1%"
set "BACKEND_DIR=%ROOT_DIR%\backend"
set "FRONTEND_DIR=%ROOT_DIR%\frontend"

echo ==========================================
echo   Blanket Run - Project Launcher
echo ==========================================
echo.

:: Verify project directories exist
if not exist "%BACKEND_DIR%\app\main.py" (
    echo [ERROR] Backend directory not found at "%BACKEND_DIR%"
    pause
    exit /b 1
)
if not exist "%FRONTEND_DIR%\package.json" (
    echo [ERROR] Frontend directory not found at "%FRONTEND_DIR%"
    pause
    exit /b 1
)

:: Resolve Python executable (prefer backend\.venv if present)
set "PYTHON_EXE="
if exist "%BACKEND_DIR%\.venv\Scripts\python.exe" (
    set "PYTHON_EXE=%BACKEND_DIR%\.venv\Scripts\python.exe"
) else (
    where python >nul 2>&1
    if errorlevel 1 (
        echo [ERROR] Python is not installed or not on PATH.
        pause
        exit /b 1
    )
    set "PYTHON_EXE=python"
)

:: Verify Node.js / npm are available
where npm >nul 2>&1
if errorlevel 1 (
    echo [ERROR] npm / Node.js is not installed or not on PATH.
    pause
    exit /b 1
)

:: Ensure frontend dependencies are installed
if not exist "%FRONTEND_DIR%\node_modules" (
    echo [INFO] Installing frontend dependencies...
    pushd "%FRONTEND_DIR%"
    call npm install --legacy-peer-deps
    if errorlevel 1 (
        popd
        echo [ERROR] Failed to install frontend dependencies.
        pause
        exit /b 1
    )
    popd
)

:: Run database migrations
echo [INFO] Running database migrations...
pushd "%BACKEND_DIR%"
if "%PYTHON_EXE%"=="python" (
    python -m alembic upgrade head
) else (
    "%PYTHON_EXE%" -m alembic upgrade head
)
if errorlevel 1 (
    echo [WARN] Database migration failed. Check that PostgreSQL is running and DATABASE_URL is valid.
)
popd

echo.
echo [INFO] Starting Backend API on http://localhost:8000 ...
if "%PYTHON_EXE%"=="python" (
    start "Blanket Run - Backend" /D "%BACKEND_DIR%" cmd /k python -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
) else (
    start "Blanket Run - Backend" /D "%BACKEND_DIR%" cmd /k call "%PYTHON_EXE%" -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
)

echo [INFO] Starting Frontend Dev Server on http://localhost:5173 ...
start "Blanket Run - Frontend" /D "%FRONTEND_DIR%" cmd /k npm run dev

echo.
echo Services launching:
echo   Frontend : http://localhost:5173
echo   API      : http://localhost:8000
echo   API Docs : http://localhost:8000/docs
echo.

:: Wait briefly and open the frontend in the default browser
ping -n 4 127.0.0.1 >nul
start "" "http://localhost:5173"

endlocal
