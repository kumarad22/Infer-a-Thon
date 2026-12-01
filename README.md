# Group Expense Agent

A conversational group expense management MVP. The application uses a Next.js frontend, a modular FastAPI backend, and PostgreSQL. Financial calculations and approval rules will be enforced by the backend.

## Current implementation

The frontend has an interactive, local-first trip dashboard with group creation, member management, invitation acceptance, and a shared text conversation. Demo data is stored in the browser on the current device. The FastAPI backend currently exposes a health endpoint; expense extraction, approvals, and ledger workflows are not implemented yet.

## Requirements

- Python 3.11 or newer
- Node.js 20 or newer with npm
- Docker Desktop / Docker Compose, or a local PostgreSQL 16 instance

## Local setup

1. Copy `.env.example` to `.env` if you need to change the local defaults. The committed scaffold includes a local-only `.env`; it is ignored by Git.
2. Start PostgreSQL: `docker compose up -d db`
3. Start the backend:

   ```powershell
   cd backend
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   uvicorn app.main:app --reload
   ```

   API docs: <http://localhost:8000/docs>; health check: <http://localhost:8000/health>.

4. Start the frontend in another terminal:

   ```powershell
   cd frontend
   npm install
   npm run dev
   ```

   Web app: <http://localhost:3000>.

## Project layout

- `frontend/` — Next.js app, reusable UI, and API client.
- `backend/app/api/` — FastAPI route modules.
- `backend/app/models/` — database models.
- `backend/app/schemas/` — typed API and AI schemas.
- `backend/app/services/` — business logic and external service adapters.
- `storage/` — local development media (ignored by Git).
- `docs/` — project and API design notes.

## Configuration and secrets

Use `.env.example` as the configuration template. Never commit credentials. AI provider and SIE keys are not required for this initial scaffold and should be added only in the relevant implementation milestone.
