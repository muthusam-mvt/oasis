# GeoShield-Energy Unified Backend

This is the consolidated backend repository for GeoShield-Energy. It contains the data pipeline, risk prediction engine, and the multi-agent command center API, all structured cleanly so they can run side-by-side.

## For the Frontend Developer
This root folder acts as your **Frontend Workspace**. You'll find standard frontend configuration files (`package.json`, `vite.config.js`, etc.) and the `src/` directory here. 

### How to Start the Backend
You do **not** need to worry about starting the 3 python servers manually. 
1. Make sure you have python installed.
2. Install the backend dependencies once:
   ```bash
   pip install -r requirements.txt
   ```
3. Just double-click (or run from terminal) the `start_backend.bat` script.

This script will automatically open 3 terminal windows and run:
- **Backend 1 (Data Pipeline)**: Background task populating Neo4j.
- **Backend 2 (Risk Engine)**: Runs on `http://localhost:8001`
- **Backend 3 (Command Center API)**: Runs on `http://localhost:8000`

### Connecting the Frontend
The primary API you will communicate with is **Backend 3**.
Base URL: `http://localhost:8000`

Available Endpoints:
- `GET /api/alerts`: Fetches the latest threat alerts.
- `POST /api/simulate-reroute`: Triggers the agentic workflow to calculate a safer route and generate a purchase order.

### Environment Variables
Check the `.env.example` file. To run this against live data, copy it to `.env` and fill in the missing API keys (like `GEMINI_API_KEY`). The `start_backend.bat` script handles passing this `.env` to all 3 internal processes.
