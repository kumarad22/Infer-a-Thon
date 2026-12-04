# Group Expense Agent

A conversational group expense management MVP. The application uses a Next.js frontend, a modular FastAPI backend, and PostgreSQL. Financial calculations and approval rules will be enforced by the backend.

## Current implementation

The Stage 1 frontend supports group creation, member management, simulated invitations, and shared text chat. It can use browser storage for a local demo or the FastAPI/PostgreSQL API for persistent group data. Expense extraction, approvals, media processing, and ledger workflows are later milestones.

## Requirements

- Python 3.11 or newer
- Node.js 20 or newer with npm
- Docker Desktop / Docker Compose, or a local PostgreSQL 16 instance

## Local setup

1. Copy `.env.example` to `.env` if you need to change backend/PostgreSQL defaults. The local `.env` is ignored by Git.
2. Start PostgreSQL from the project root: `docker compose up -d db`
3. Set up and start the backend:

   ```powershell
   cd backend
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   alembic upgrade head
   uvicorn app.main:app --reload
   ```

   API docs: <http://localhost:8000/docs>; health check: <http://localhost:8000/health>.

4. In `frontend`, copy `.env.example` to `.env.local`. Keep `NEXT_PUBLIC_DATA_SOURCE=api` to use the backend, or set it to `local` for browser-only demo data. Then start the frontend:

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

Use the root `.env.example` for backend/PostgreSQL settings and `frontend/.env.example` for browser-visible frontend settings. Never put secrets in `NEXT_PUBLIC_*` variables or commit credentials. AI provider and SIE keys are not required until their integration milestone.

## Permission to Reuse This Project

**Superlinked** has permission to republish this project as an example.
