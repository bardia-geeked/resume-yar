# رزومه‌یار

Evidence-backed resume for one job ad. The agent collects only what you can prove (PDF, public GitHub, short interview), matches that evidence to a pasted job ad, and writes a resume from provable items only.

Persian RTL UI. JWT auth. Per-user rate limit and daily cost cap.

## Stack

- API: Python 3.12, FastAPI, SQLAlchemy, LangGraph, OpenAI-compatible LLM
- Web: React, Vite, TypeScript, Tailwind, Vazirmatn, RTL
- DB: SQLite locally; Postgres 16 in Docker Compose
- PDF: pdfplumber ingest, WeasyPrint export
- Edge: Caddy reverse-proxies `/api` to the API and everything else to the web app

## Architecture

```mermaid
flowchart LR
    Browser["Browser"]
    Caddy["Caddy port 80"]
    Web["Vite React 5173"]
    Api["FastAPI 8000"]
    Db["SQLite or Postgres"]
    Llm["OpenAI-compatible LLM"]
    Gh["GitHub public API"]
    Browser --> Caddy
    Caddy -->|"/api"| Api
    Caddy --> Web
    Web -->|"proxy /api"| Api
    Api --> Db
    Api --> Llm
    Api --> Gh
```

Local preview without Compose: Vite on 5173 proxies `/api` to uvicorn on 8000. Compose adds Postgres and Caddy on port 80.

## Agent flow

LangGraph graphs name the nodes. Real work runs in the Python node functions; each run is logged (`agent_runs` / `agent_steps`) and streamed as SSE (`progress` / `done` / `error`).

```mermaid
flowchart TD
    Auth["Signup or login"]
    Pdf["PDF parse"]
    Github["GitHub fetch"]
    Interview["Interview max 6 questions"]
    Ingest["ingest_profile"]
    Analyze["analyze_job_ad"]
    Match["match_and_classify"]
    Plan["plan_gaps"]
    Feedback["collect_feedback"]
    ResumeNode["generate_resume"]
    PdfOut["Resume PDF"]
    Auth --> Pdf
    Auth --> Github
    Auth --> Interview
    Pdf --> Ingest
    Github --> Ingest
    Interview --> Ingest
    Ingest --> Analyze
    Analyze --> Match
    Match --> Plan
    Plan --> Feedback
    Feedback --> Match
    Plan --> ResumeNode
    ResumeNode --> PdfOut
```

| Node | Model | What it does |
| --- | --- | --- |
| `ingest_profile` | cheaper | PDF / GitHub / interview into evidence; skills without evidence IDs are dropped |
| `analyze_job_ad` | cheaper | Must-haves, nice-to-haves, seniority, red flags |
| `match_and_classify` | strong | Provable / Reword / Gaps plus fit |
| `plan_gaps` | strong | Learning plan for must-have gaps; no URLs |
| `collect_feedback` | cheaper | Chat updates evidence, then rematch |
| `generate_resume` | strong | Resume from provable and reword items only |

Server-side sanitizers (`sanitize_match`, `sanitize_plan`, `sanitize_resume`, `derive_skills`) strip claims that lack evidence IDs and strip invented URLs.

## Product flow

1. Sign up or log in
2. Build an evidence profile: upload a PDF resume, optional public GitHub username, interview (at most 6 questions)
3. Paste one job ad
4. See three lists (Provable, Reword, Gaps), fit, and a learning plan
5. Optional feedback chat rematches the lists
6. Generate a tailored resume and download RTL/EN PDF

Home shows today’s spend and this hour’s run count.

## Limits and costs

Per user, checked before each agent run and before each LLM call.

| Cap | Env | Default |
| --- | --- | --- |
| Agent runs per rolling hour | `RATE_LIMIT_PER_HOUR` | 20 |
| Spend per UTC day | `DAILY_COST_CAP_USD` | 1.00 |

Cost is estimated from token usage:

| Kind | Input per 1M tokens | Output per 1M tokens |
| --- | --- | --- |
| Cheaper (`USER_LLM_MODEL`) | `LLM_INPUT_COST_PER_MTOK` default 0.15 | `LLM_OUTPUT_COST_PER_MTOK` default 0.60 |
| Strong (`USER_LLM_MODEL_STRONG`) | `LLM_STRONG_INPUT_COST_PER_MTOK` default 2.50 | `LLM_STRONG_OUTPUT_COST_PER_MTOK` default 10.00 |

Formula: `(tokens_in / 1e6) * input_rate + (tokens_out / 1e6) * output_rate`.

When a cap is hit, the SSE stream returns `error` with a Persian message. Usage is on `GET /api/auth/me` as `usage`.

## Run locally

Copy env, set **your** LLM key (not the agent runtime keys):

```bash
# Copy example env
cp .env.example .env
```

Edit `.env`:

```env
USER_LLM_API_KEY=your-api-key-here
USER_LLM_BASE_URL=https://api.openai.com/v1
USER_LLM_MODEL=gpt-4o-mini
USER_LLM_MODEL_STRONG=gpt-4o
JWT_SECRET=change-me-to-a-long-random-string
```

Leave `DATABASE_URL` as SQLite for local, or unset it.

```bash
# API
cd api
python3 -m pip install --break-system-packages -r requirements.txt
python3 -m uvicorn app.main:app --host 0.0.0.0 --port 8000
```

```bash
# Web
cd web
npm install
npm run dev
```

Or `./start.sh` (starts both). Web: `http://localhost:5173`. API: `http://localhost:8000`.

Seed a demo user:

```bash
# From api/
python3 scripts/seed.py
```

Demo: `demo@example.com` / `demo12345`

```bash
# API tests
cd api
python3 -m pytest -q
```

```bash
# Web typecheck
cd web
npx tsc --noEmit
```

## Docker Compose

```bash
# Build and run api, web, Postgres, Caddy
docker compose up --build
```

Caddy listens on port 80 (`/api` to the API, rest to the web app). Compose passes `USER_LLM_*`, `DAILY_COST_CAP_USD`, and `RATE_LIMIT_PER_HOUR` into the API.

## Environment

| Variable | Role |
| --- | --- |
| `DATABASE_URL` | SQLite path or Postgres URL |
| `JWT_SECRET` | Access token secret (24h) |
| `CORS_ORIGINS` | Comma-separated origins |
| `USER_LLM_API_KEY` | Your OpenAI-compatible key |
| `USER_LLM_BASE_URL` | Chat completions base URL |
| `USER_LLM_MODEL` | Cheaper model |
| `USER_LLM_MODEL_STRONG` | Stronger model for match/plan/resume |
| `DAILY_COST_CAP_USD` | Per-user daily spend cap |
| `RATE_LIMIT_PER_HOUR` | Per-user agent runs per hour |
| `LLM_*_COST_PER_MTOK` | Cost rates used for the cap |

Do not put agent-platform keys into this project. Use `USER_LLM_*` only.

## API (auth required except health)

| Method | Path | Notes |
| --- | --- | --- |
| GET | `/api/health` | Liveness |
| POST | `/api/auth/signup` | JWT |
| POST | `/api/auth/login` | JWT |
| GET | `/api/auth/me` | User plus usage |
| GET | `/api/pdf/sample` | Sample Persian PDF |
| GET/POST | `/api/profile` | Evidence profile |
| POST | `/api/profile/pdf` | SSE ingest |
| POST | `/api/profile/github` | SSE ingest |
| POST | `/api/profile/interview` | SSE interview |
| GET | `/api/profile/runs` | Agent run log |
| GET/POST | `/api/jobs` | List or SSE match |
| GET | `/api/jobs/{id}` | Analysis, match, plan, resume |
| POST | `/api/jobs/{id}/feedback` | SSE rematch |
| POST | `/api/jobs/{id}/resume` | SSE generate |
| GET | `/api/jobs/{id}/resume.pdf` | Download |

## Out of scope

Password reset, scraping, queues, admin, payments, site/agent builders, local LLMs.
