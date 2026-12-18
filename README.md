# Mr.Agent

A multi-agent engineering assistant. Type a prompt in the web UI and a LangGraph
supervisor routes it to a specialist:

| Route     | Agent(s)            | Output                                                                                                                                                                                                                      |
| --------- | ------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `advisor` | Analytics → Advisor | Advice, with insights extracted from pasted logs/data                                                                                                                                                                       |
| `design`  | Designer            | A MUI component-tree wireframe, rendered live in the UI                                                                                                                                                                     |
| `code`    | Coder               | Code in any language as copyable markdown blocks. With the UI's "Run in sandbox" switch on (Python only), the code is tested in a locked-down Docker container and failures loop back to the coder (max `MAX_FIX_ATTEMPTS`) |

Every run reads long-term memory first (per user + project) and writes a summary back
when it finishes. Conversation state is checkpointed per thread. While a run is in progress,
the chat shows an activity bar and updates its status as agent steps complete.

```
Next.js + MUI  ──/api (route handlers)──▶  FastAPI (SSE)  ──▶  LangGraph  ──▶  LLM (any OpenAI-compatible endpoint:
                                                       │              local Docker Model Runner, or Grok)
                                                       ├──▶ Docker sandbox (no network, capped CPU/RAM)
                                                       └──▶ PostgreSQL (checkpoints + memory) or in-memory
```

## Prerequisites

Python 3.10+ (3.13 recommended), Node 20.19+, pnpm 10, and Docker (for the code sandbox and Postgres).

## Quick start

```sh
make install           # Python venv + frontend deps
make sandbox-image     # docker pull python:3.13-slim
make local-model       # enable Docker Model Runner + pull the local LLM (~12 GB)
cp .env.example .env   # defaults point at the local model
make backend           # terminal 1 → http://localhost:8000
make frontend          # terminal 2 → http://localhost:3000
```

The Next.js route handlers (`frontend/app/api/`) call the FastAPI backend at
`http://localhost:8000`; set `BACKEND_API_URL` (for example in `frontend/.env.local`) to change it.
Frontend commands use pnpm: `pnpm dev`, `pnpm build`, `pnpm test`, `pnpm lint`.

### Local LLM (no internet or API key)

The default is **gpt-oss 20B** served by Docker Model Runner (llama.cpp + Metal on Apple
silicon). It supports the tool-calling the agents use for structured output, and runs on a
32 GB machine alongside Docker. Any other OpenAI-compatible server (Ollama, LM Studio,
llama.cpp) works by changing `LLM_BASE_URL` and `LLM_MODEL`. To use hosted Grok instead, see
Option B in [.env.example](.env.example).

Local reasoning models are slower than hosted ones: expect ~15 s for advice or a wireframe
and a couple of minutes for code that needs several sandbox iterations.

### No API key yet? Use demo mode

`MR_AGENT_DEMO=1` swaps Grok for scripted responses so you can see the whole pipeline.
The code route is real: the first attempt contains a deliberate bug, the sandbox fails it,
and the second attempt passes — watch the self-correction loop in the UI.

### Durable memory (optional)

```sh
make db
export DATABASE_URL="postgresql://postgres:postgres@localhost:5432/mr_agent"
python -m app.initialize   # optional; tables are also created on server start
```

Without `DATABASE_URL`, checkpoints and memory live in process memory and reset on restart.

## Configuration

All configuration is via environment variables; see [.env.example](.env.example).
Never commit `.env`.

| Variable                            | Default               | Purpose                                          |
| ----------------------------------- | --------------------- | ------------------------------------------------ |
| `LLM_BASE_URL`                      | `https://api.x.ai/v1` | OpenAI-compatible endpoint (local or hosted)     |
| `LLM_MODEL` / `LLM_ROUTER_MODEL`    | `grok-4`              | Model for agents / for routing                   |
| `LLM_API_KEY`                       | –                     | Key for any endpoint; local endpoints need none  |
| `XAI_API_KEY` (or `SPACEX_API_KEY`) | –                     | Hosted Grok key (never sent to a local endpoint) |
| `LLM_TIMEOUT_SECONDS`               | `300`                 | Per-request timeout (local models can be slow)   |
| `DATABASE_URL`                      | –                     | PostgreSQL for checkpoints and long-term memory  |
| `SANDBOX_IMAGE`                     | `python:3.13-slim`    | Image used to run generated code                 |
| `SANDBOX_TIMEOUT_SECONDS`           | `60`                  | Hard timeout per sandbox run                     |
| `MAX_FIX_ATTEMPTS`                  | `3`                   | Coder ⇄ sandbox retries                          |
| `MR_AGENT_DEMO`                     | off                   | Scripted offline responses                       |

## API

- `GET /api/health` – model/Docker/storage status
- `POST /api/chat` – `{message, thread_id?, user_id?, project_id?}` → full result
- `POST /api/chat/stream` – same input; server-sent events `start`, `step`, `final`, `error`
- `GET /api/threads/{thread_id}` – conversation history
- `POST /api/package/web` – package file-labelled code blocks as HTML, React/Vite, or Next.js

For code responses, choose a project type and use **Package this code**. The ZIP preserves
named files and adds missing framework scaffolding; file paths must appear immediately above
closed code fences, and relative imports must resolve to included
files. Existing dependency versions are preserved and missing versions generally use `latest`
(React pairs match an existing version; legacy Tailwind directives use Tailwind 3).
Review the generated code and dependencies: packages are
not installed or build-verified by the app. Non-literal imports are listed in `PACKAGING-NOTES.md`
for manual review. Sandbox-verified Python projects retain their existing download option.

Interactive docs: http://localhost:8000/docs

## Sandbox safety

Generated code runs with `--network none`, all capabilities dropped, `no-new-privileges`,
a non-root user, 512 MB RAM, 1 CPU, 256 PIDs, and a timeout. File paths are validated
(no absolute paths or `..`). The coder is told to use the Python standard library only,
since the container is offline. Wireframe specs from the LLM are rendered through an
allow-list of MUI components and props.

## Tests

```sh
make test                                  # backend (pytest) + frontend (vitest)
TEST_DATABASE_URL=postgresql://... pytest  # also runs the live PostgreSQL test
```

Docker-marked tests run real containers and skip automatically if Docker is unavailable.

## Diagnostics

The browser console logs API request status and streamed agent steps. The backend terminal
logs agent runs, steps, and LLM client selection. These diagnostic messages omit prompts,
responses, and API keys; error tracebacks may contain additional details, so review them
before sharing.

## Layout

```
app/        api.py (FastAPI) · graph.py · nodes.py · memory.py · sandbox.py · llm.py · persistence.py
frontend/   Next.js (App Router) + MUI chat UI
tests/      pytest suite
docs/       architecture notes and the original blueprint
archive/    early prototypes kept for reference (not part of the app)
```

## Not built yet

Image/logo generation (the blueprint's asset node), vector/semantic memory (retrieval is
Postgres full-text + recency today), authentication, and non-Python sandbox runtimes.
