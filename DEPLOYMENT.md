# GeoShield // Energy — Deployment Guide

> **Production deployment guide for the GeoShield autonomous risk orchestration platform.**

---

## Table of Contents

1. [Architecture Overview](#architecture-overview)
2. [Environment Variables](#environment-variables)
3. [Docker (One-Command Deployment)](#docker-one-command-deployment)
4. [Frontend Deployment](#frontend-deployment)
   - [Vercel](#vercel)
   - [Netlify](#netlify)
5. [Backend Deployment](#backend-deployment)
   - [Render](#render)
   - [Railway](#railway)
   - [Google Cloud Run](#google-cloud-run)
6. [Post-Deployment Verification](#post-deployment-verification)
7. [Security Checklist](#security-checklist)

---

## Architecture Overview

```
┌──────────────────────────────────────────────────────────────┐
│                    GeoShield // Energy                       │
│                                                              │
│  ┌─────────────────┐        ┌───────────────────────────┐   │
│  │   Frontend      │◄──────►│   backend-command         │   │
│  │  React SPA      │        │   FastAPI :8000           │   │
│  │  (Vite/TSX)     │        │   LangGraph + Gemini      │   │
│  │  Vercel/Netlify │        │   + ChromaDB RAG          │   │
│  └─────────────────┘        └────────────┬──────────────┘   │
│                                           │                  │
│                              ┌────────────▼──────────────┐   │
│                              │   backend-risk            │   │
│                              │   FastAPI :8001           │   │
│                              │   XGBoost + NetworkX      │   │
│                              └────────────┬──────────────┘   │
│                                           │                  │
│                              ┌────────────▼──────────────┐   │
│                              │   Neo4j AuraDB            │   │
│                              │   Graph Database          │   │
│                              └───────────────────────────┘   │
└──────────────────────────────────────────────────────────────┘
```

| Service | Port | Technology |
|---|---|---|
| Frontend | 80 / 443 | React + Vite + TanStack Router |
| backend-command | 8000 | FastAPI + LangGraph + Gemini |
| backend-risk | 8001 | FastAPI + XGBoost + NetworkX |
| Neo4j | External | Neo4j AuraDB (cloud) |

---

## Environment Variables

### Complete Variable Reference

| Variable | Required | Service | Description |
|---|---|---|---|
| `VITE_API_URL` | ✅ | Frontend | Full URL of backend-command API. No trailing slash. |
| `NEO4J_URI` | ✅ | Backend | Neo4j connection string (e.g. `neo4j+s://xxxx.databases.neo4j.io`) |
| `NEO4J_USER` | ✅ | Backend | Neo4j username |
| `NEO4J_PASSWORD` | ✅ | Backend | Neo4j password |
| `GEMINI_API_KEY` | ✅ | Backend | Google Gemini API key from [AI Studio](https://aistudio.google.com/apikey) |
| `ALLOWED_ORIGINS` | ⚠️ | Backend | Comma-separated frontend URLs for CORS. Defaults to `*` (all). In production, restrict to your frontend domain. |

### Getting Your Credentials

**Neo4j AuraDB (free tier available):**
1. Go to [console.neo4j.io](https://console.neo4j.io)
2. Create a free AuraDB instance
3. Copy the connection URI, username, and password

**Gemini API Key:**
1. Go to [aistudio.google.com/apikey](https://aistudio.google.com/apikey)
2. Create a new API key
3. Copy the key value

---

## Docker (One-Command Deployment)

> **Prerequisites:** Docker Desktop installed and running.

### Setup

```bash
# 1. Clone / navigate to the project root
cd FINAL_OASIS

# 2. Create your .env file from the example
copy .env.example .env   # Windows
# cp .env.example .env   # Mac/Linux

# 3. Fill in your real credentials in .env
notepad .env   # Windows
# nano .env    # Mac/Linux
```

### Start Everything

```bash
docker-compose up --build
```

The dashboard will be available at **http://localhost** after ~30–60 seconds.

### Access Points

| Service | URL |
|---|---|
| Frontend Dashboard | http://localhost |
| Backend Command API | http://localhost:8000 |
| Backend Risk API | http://localhost:8001 |
| API Health Check | http://localhost:8000/api/health |
| API Docs (Swagger) | http://localhost:8000/docs |

### Stop

```bash
docker-compose down
```

### Rebuild After Code Changes

```bash
docker-compose up --build --force-recreate
```

---

## Frontend Deployment

The frontend is a static SPA that can be deployed to any static hosting platform. It needs exactly one environment variable: `VITE_API_URL`.

### Vercel

1. **Import your repository** at [vercel.com/new](https://vercel.com/new)

2. **Set the root directory** to:
   ```
   oasis_frontend/geoshield-orchestrator
   ```

3. **Configure build settings:**
   | Setting | Value |
   |---|---|
   | Framework Preset | Vite |
   | Build Command | `npm run build` |
   | Output Directory | `dist` |
   | Install Command | `npm install` |

4. **Add environment variable:**
   - Go to **Settings → Environment Variables**
   - Add: `VITE_API_URL` = `https://your-backend-on-render.onrender.com`

5. **Click Deploy**

> **Note:** After deploying the backend first (below), come back and update `VITE_API_URL` with the real backend URL, then re-deploy.

**Vercel `vercel.json` (optional — for SPA routing):**
```json
{
  "rewrites": [{ "source": "/(.*)", "destination": "/" }]
}
```

---

### Netlify

1. **Connect your repository** at [app.netlify.com](https://app.netlify.com)

2. **Configure build settings:**
   | Setting | Value |
   |---|---|
   | Base directory | `oasis_frontend/geoshield-orchestrator` |
   | Build command | `npm run build` |
   | Publish directory | `oasis_frontend/geoshield-orchestrator/dist` |

3. **Add environment variable:**
   - Go to **Site Settings → Build & deploy → Environment**
   - Add: `VITE_API_URL` = `https://your-backend.onrender.com`

4. **Add SPA redirect rule** — create `oasis_frontend/geoshield-orchestrator/public/_redirects`:
   ```
   /*  /index.html  200
   ```

5. **Click Deploy site**

---

## Backend Deployment

The primary backend (`backend-command`) is the only service the frontend directly calls. The `backend-risk` service is optional — `backend-command` can function without it.

### Render

> Recommended — free tier available, automatic deploys from GitHub.

#### backend-command (Primary)

1. Go to [dashboard.render.com](https://dashboard.render.com) → **New Web Service**

2. **Connect your GitHub repository**

3. **Configure:**
   | Setting | Value |
   |---|---|
   | Name | `geoshield-backend-command` |
   | Root Directory | `OASIS_Unified_Backend/OASIS_Unified_Backend` |
   | Runtime | Python 3 |
   | Build Command | `pip install -r requirements.txt` |
   | Start Command | `cd backend_command && uvicorn main:app --host 0.0.0.0 --port $PORT` |

4. **Add Environment Variables:**
   ```
   NEO4J_URI=neo4j+s://your-instance.databases.neo4j.io
   NEO4J_USER=neo4j
   NEO4J_PASSWORD=your_password
   GEMINI_API_KEY=your_gemini_key
   ALLOWED_ORIGINS=https://your-frontend.vercel.app
   ```

5. **Deploy** — copy the service URL (e.g. `https://geoshield-backend-command.onrender.com`)

6. **Update VITE_API_URL** in your Vercel/Netlify frontend deployment with this URL.

#### backend-risk (Optional)

Repeat the steps above with:
| Setting | Value |
|---|---|
| Root Directory | `OASIS_Unified_Backend/OASIS_Unified_Backend` |
| Start Command | `cd backend_risk && uvicorn main_quant:app --host 0.0.0.0 --port $PORT` |

---

### Railway

1. Go to [railway.app](https://railway.app) → **New Project → Deploy from GitHub repo**

2. Select your repo and set **Root Directory** to `OASIS_Unified_Backend/OASIS_Unified_Backend`

3. Set **Start Command:**
   ```bash
   cd backend_command && uvicorn main:app --host 0.0.0.0 --port $PORT
   ```

4. Add environment variables in the **Variables** tab:
   ```
   NEO4J_URI=neo4j+s://your-instance.databases.neo4j.io
   NEO4J_USER=neo4j
   NEO4J_PASSWORD=your_password
   GEMINI_API_KEY=your_gemini_key
   ALLOWED_ORIGINS=https://your-frontend.vercel.app
   ```

5. Railway auto-detects Python and runs `pip install -r requirements.txt`.

---

### Google Cloud Run

> Best option for production scale. Requires Docker.

```bash
# 1. Build and push the image
cd OASIS_Unified_Backend/OASIS_Unified_Backend

docker build -f Dockerfile.backend_command \
  -t gcr.io/YOUR_PROJECT_ID/geoshield-backend:latest .

docker push gcr.io/YOUR_PROJECT_ID/geoshield-backend:latest

# 2. Deploy to Cloud Run
gcloud run deploy geoshield-backend \
  --image gcr.io/YOUR_PROJECT_ID/geoshield-backend:latest \
  --platform managed \
  --region us-central1 \
  --allow-unauthenticated \
  --port 8000 \
  --set-env-vars "NEO4J_URI=neo4j+s://your-instance.databases.neo4j.io" \
  --set-env-vars "NEO4J_USER=neo4j" \
  --set-env-vars "NEO4J_PASSWORD=your_password" \
  --set-env-vars "GEMINI_API_KEY=your_gemini_key" \
  --set-env-vars "ALLOWED_ORIGINS=https://your-frontend.vercel.app"
```

> **Tip:** Use [Google Secret Manager](https://cloud.google.com/secret-manager) instead of `--set-env-vars` for production secrets.

---

## Post-Deployment Verification

Run these checks after deployment:

### 1. Backend Health Check
```bash
curl https://your-backend.onrender.com/api/health
# Expected: {"status": "ok", "service": "geoshield-command-center-api"}
```

### 2. Alerts Endpoint
```bash
curl https://your-backend.onrender.com/api/alerts
# Expected: JSON array of threat alerts
```

### 3. Frontend Connectivity
- Open the dashboard URL
- Check the top bar — the **Backend API** indicator should show **CONNECTED**

### 4. Execute Risk Assessment
- Select origin, destination, vessel type
- Paste an intel feed or use the default
- Click **Execute Risk Assessment**
- Verify all 4 agent steps complete
- Verify the map shows an updated route
- Verify metrics (Baseline Risk, Optimized Reroute) populate

### 5. No Localhost URLs
Confirm no `localhost` references remain in the built frontend:
```bash
cd oasis_frontend/geoshield-orchestrator
npm run build
grep -r "localhost" dist/
# Should return no results
```

---

## Security Checklist

- [ ] `.env` files are in `.gitignore` and never committed
- [ ] No API keys in source code (check `git log --all -p | grep -i "api_key"`)
- [ ] `ALLOWED_ORIGINS` set to your exact frontend URL (not `*`) in production
- [ ] Backend services run without `--reload` flag in production (uvicorn)
- [ ] Gemini API key restricted to necessary permissions in Google AI Studio
- [ ] Neo4j password is strong (> 20 characters, mixed case + symbols)
- [ ] No hardcoded credentials in any Dockerfile
- [ ] Docker images built with `--no-cache` for clean production builds

---

## Troubleshooting

### "Backend API: STANDBY" on dashboard
- Verify `VITE_API_URL` is set correctly in the frontend deployment
- Check the backend service is running: `curl YOUR_BACKEND_URL/api/health`
- Check CORS: `ALLOWED_ORIGINS` must include your frontend domain

### "CORS error" in browser console
- Set `ALLOWED_ORIGINS=https://your-frontend.vercel.app` in backend env vars
- Redeploy the backend after changing env vars

### Gemini API timeout / agent failure
- Verify `GEMINI_API_KEY` is correct and not expired
- Check [Google AI Studio](https://aistudio.google.com) for quota limits
- The pipeline has a 120-second timeout — Gemini calls can take 10–30s

### Neo4j connection errors
- Backend falls back to mock data if Neo4j is unavailable — this is expected behavior
- To connect live: ensure `NEO4J_URI`, `NEO4J_USER`, `NEO4J_PASSWORD` are all set

### Docker build fails on Windows
- Ensure Docker Desktop is running with WSL2 backend enabled
- Run PowerShell as Administrator
- If port 80 is in use: change `"80:80"` to `"8080:80"` in `docker-compose.yml`
