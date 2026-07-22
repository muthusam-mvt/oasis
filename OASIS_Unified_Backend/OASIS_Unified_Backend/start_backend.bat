@echo off
echo ====================================================
echo Starting GeoShield-Energy Unified Backend
echo ====================================================

REM Copy the unified .env to the subfolders so python-dotenv finds it locally
copy /Y .env backend_pipeline\.env >nul
copy /Y .env backend_risk\.env >nul
copy /Y .env backend_command\.env >nul

echo Starting Data Pipeline (Backend 1)...
start "Backend 1: Data Pipeline" cmd /k "cd backend_pipeline && python main.py"

echo Starting Risk Engine API (Backend 2)...
start "Backend 2: Risk Engine" cmd /k "cd backend_risk && uvicorn main_quant:app --port 8001"

echo Starting Command Center API (Backend 3)...
start "Backend 3: Command Center" cmd /k "cd backend_command && uvicorn main:app --port 8000"

echo All backend services have been started in separate windows!
echo Frontend developer: You can now run "npm run dev" to start the UI.
pause
