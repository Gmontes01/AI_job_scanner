# AI Job Scanner

Local-first job application tracker with a 3-layer Python backend (FastAPI + Gemini) and React dashboard.

## Architecture
- `backend/src/models/` — Shared Pydantic schemas
- `backend/src/config.py` — Resolves CSV storage path for local vs. Docker runs
- `backend/src/data/` — Storage interface + thread-safe CSV repository (atomic writes)
- `backend/src/agent/` — Provider-agnostic AI agents + pluggable model adapters (`agent/providers/`)
- `backend/src/services/` — Coordinates agent, data, and dashboard metrics
- `backend/src/api/` — FastAPI HTTP endpoints + static React serving
- `frontend/` — React + Vite dashboard

## CSV Visibility & Git Safety
- `.env` and all real CSV files in `local_data/` are excluded by `.gitignore` and `.dockerignore`.
- Only `local_data/applications.example.csv` (headers only) and `.env.example` are tracked in Git.
- **Single configurable location:** set `HOST_DATA_DIR` (defaults to `./local_data`) and `CSV_FILENAME` (`applications.csv`) in `.env`. Docker mounts `HOST_DATA_DIR` to `/data` inside the container, and non-Docker Python runs read `HOST_DATA_DIR` directly—both use the exact same CSV file on your laptop.

## Running Locally (Dev Mode)
1. Backend (in your `ai_env` conda environment):
   ```powershell
   pip install -r backend/requirements.txt
   uvicorn src.api.main:app --app-dir backend --reload --port 8000
   ```
2. Frontend (second terminal):
   ```powershell
   cd frontend
   npm install
   npm run dev
   ```
   Open `http://localhost:5173`.

## Running in Docker (Single Container)
```powershell
docker compose up --build
```
Open `http://localhost:8000`.
