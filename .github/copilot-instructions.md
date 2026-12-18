# Mr.Agent – instructions for Copilot

## Layout

- `app/` – FastAPI + LangGraph backend (`api.py`, `graph.py`, `nodes.py`, `llm.py`, `sandbox.py`, `web_packager.py`).
- `frontend/` – Next.js 16 (App Router, Turbopack) + MUI chat UI. Replaced the old Vite app.
- `tests/` – pytest suite. `archive/` is reference only; do not edit it.
- `docs/` – architecture notes.

## Request path

Browser → `frontend/app/lib/api.ts` (relative `/api/...`) → Next route handlers in `frontend/app/api/**/route.ts` → FastAPI at `BACKEND_API_URL` (default `http://localhost:8000`).
Every backend endpoint the UI uses needs a matching route handler. Share the backend URL and relay logic through `frontend/app/lib/backend.ts`; do not redefine it in each route.

## Commands

- Run everything: `pnpm dev` from the repo root (backend on 8000, frontend on 3000).
- Backend tests: `.venv313/bin/python -m pytest`. Lint: `.venv313/bin/ruff check`.
- Frontend (run in `frontend/`): `pnpm test`, `pnpm lint`, `pnpm build`.
- Use **pnpm** only. Never use npm or yarn, and do not add a `vite` dependency to the frontend.
- The code sandbox needs Docker and the `python:3.13-slim` image (`make sandbox-image`).

## Next.js

- This Next.js version differs from what you may remember. Before writing frontend code, read the relevant guide in `frontend/node_modules/next/dist/docs/`, and follow `frontend/AGENTS.md`.
- Add `"use client"` to any component that uses hooks or browser APIs.
- Route handlers belong in `app/api/<path>/route.ts`, and one file can export several HTTP verbs.
- Keep `cacheComponents` and `partialPrefetching` out of `next.config.ts`. In dev they caused "multiple renderers" errors that made the chat input untypeable, and nothing here uses cache components.
- MUI needs `AppRouterCacheProvider` (`@mui/material-nextjs/v16-appRouter`) and `InitColorSchemeScript` in `app/layout.tsx`. Without them emotion styles render inline and hydration fails.

## Working style

- For multi-file or architectural changes, propose a short plan and wait for approval before editing.
- Prefer a quick end-to-end check (start the app, send a prompt, read the logs) over broad code audits.
- When testing, report errors from both the browser console and the backend log.

## Commands used in this project

Reference list only; it does not grant permission. Add a command here when the user approves it, and ask before running anything not listed.

- `pnpm dev`, `pnpm start`, `pnpm test`, `pnpm build` (frontend), `make sandbox-image`
- `curl` against `localhost:3000` and `localhost:8000`
- `ss -ltnp | grep -E ':(3000|8000)\b'` to check the dev ports
- `kill <PID>` for processes started in the session (never name-based kills)
- `docker info`, `docker ps`, `docker image ls`
- `git status`, `git log`, `git diff` (read-only)
- `git commit` only when the user asks, never `git push`

## Secrets

- Never print or repeat API keys. Keys live in the root `.env` (`XAI_API_KEY`, `LLM_*`), which is not committed.
- Refer to variables by name only.
