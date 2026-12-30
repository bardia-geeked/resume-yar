# رزومه‌یار (Resume-Yar)

Evidence-backed resume tailoring for a single job ad. The agent gathers only verifiable evidence (PDF resume, public GitHub, and a short interview), compares it against a pasted job ad, and generates a tailored resume strictly from provable items.

- **UI:** Persian RTL (React, TypeScript, Tailwind, Vazirmatn)
- **Auth & Safety:** JWT authentication, per-user rate limits, daily spend caps, and server-side claim/URL sanitizers
- **LLM Configuration:** Configurable per user directly in the Web UI (**تنظیمات مدل** at `/settings`) or via `.env` server defaults

---

## Screenshots

| Dashboard (`/`) | Evidence Profile & Interview (`/profile`) |
| --- | --- |
| ![Dashboard](docs/screenshots/home.png) | ![Profile](docs/screenshots/profile.png) |

| Job Analysis & Match (`/job`) | LLM Settings (`/settings`) |
| --- | --- |
| ![Job Analysis](docs/screenshots/job.png) | ![LLM Settings](docs/screenshots/settings.png) |

---

## Stack

| Layer | Technology |
| --- | --- |
| Backend | Python 3.12, FastAPI, SQLAlchemy 2, LangGraph, OpenAI-compatible SDK |
| Frontend | React 18, Vite, TypeScript, Tailwind CSS |
| Database | SQLite (local default) / PostgreSQL 16 (Docker Compose) |
| PDF | `pdfplumber` (ingest) & `WeasyPrint` (RTL/EN PDF export) |
| Edge Proxy | Caddy (`/api*` → FastAPI `8000`, everything else → Vite `5173`) |

---

## Architecture

```mermaid
flowchart LR
    Browser["Browser"]
    Caddy["Caddy :80"]
    Web["Vite React :5173"]
    Api["FastAPI :8000"]
    Db["SQLite / Postgres"]
    Llm["OpenAI-compatible LLM"]
    Gh["GitHub Public API"]

    Browser --> Caddy
    Caddy -->|"/api*"| Api
    Caddy --> Web
    Web -->|"dev proxy /api"| Api
    Api --> Db
    Api --> Llm
    Api --> Gh
```

- **Local dev (without Docker):** Vite on `http://localhost:5173` proxies `/api` requests to Uvicorn on `http://localhost:8000`.
- **Docker Compose:** Adds PostgreSQL 16 and Caddy on port `80`.

---

## Agent & Product Flow

Each agent run is logged (`agent_runs` / `agent_steps`) and streamed over Server-Sent Events (`progress`, `done`, `error`). Server-side sanitizers (`sanitize_match`, `sanitize_plan`, `sanitize_resume`, `derive_skills`) strip unsupported skills, claims without evidence IDs, and invented URLs.

```mermaid
flowchart TD
    Auth["Signup / Login"]
    Settings["Optional: LLM Settings (/settings)"]
    Pdf["PDF Upload"]
    Github["GitHub Fetch"]
    Interview["Interview (max 6 questions)"]
    Ingest["ingest_profile"]
    Analyze["analyze_job_ad"]
    Match["match_and_classify"]
    Plan["plan_gaps"]
    Feedback["collect_feedback"]
    ResumeNode["generate_resume"]
    PdfOut["Download Resume PDF"]

    Auth --> Settings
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

| Node | Model Tier | Purpose |
| --- | --- | --- |
| `ingest_profile` | Primary (`model`) | Extract PDF, GitHub, and interview facts into evidence; drop skills without evidence IDs |
| `analyze_job_ad` | Primary (`model`) | Extract must-haves, nice-to-haves, seniority, and red flags |
| `match_and_classify` | Strong (`model_strong`) | Classify into **Provable**, **Reword**, and **Gaps** + fit score/verdict |
| `plan_gaps` | Strong (`model_strong`) | Build a learning plan & mini-project ideas for must-have gaps (no URLs) |
| `collect_feedback` | Primary (`model`) | Apply feedback chat updates to evidence and trigger rematch |
| `generate_resume` | Strong (`model_strong`) | Write resume strictly from provable and reworded items |

---

## Running Locally

### Prerequisites

- **Python 3.12+**
- **Node.js 20+** and `npm`
- **WeasyPrint system libraries** (for PDF export):
  - **Linux (Debian/Ubuntu):** `sudo apt-get install -y libpango-1.0-0 libpangocairo-1.0-0 libgdk-pixbuf-2.0-0 libharfbuzz0b libffi8 shared-mime-info fonts-dejavu-core`
  - **Windows:** Install the [WeasyPrint Windows dependencies / GTK runtime](https://doc.courtbouillon.org/weasyprint/stable/first_steps.html#windows) if `weasyprint` is not already available on `PATH`.

### 1. Configure `.env`

Copy `.env.example` to `.env` in the repository root. You can set server-wide LLM defaults in `.env`, **or** leave them as placeholders and enter your API key, Base URL, and model names later inside the Web UI (**تنظیمات مدل**).

<details>
<summary>Example <code>.env</code></summary>

```env
DATABASE_URL=sqlite:///./data/app.db
JWT_SECRET=change-me-to-a-long-random-string
USER_LLM_API_KEY=your-api-key-here
USER_LLM_BASE_URL=https://api.openai.com/v1
USER_LLM_MODEL=gpt-4o-mini
USER_LLM_MODEL_STRONG=gpt-4o
```

</details>

---

### Option A: Windows (PowerShell)

1. **Create `.env` (if not already present):**

   ```powershell
   Copy-Item .env.example .env
   ```

2. **Start the Backend (Terminal 1):**

   ```powershell
   cd api
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   uvicorn app.main:app --host 0.0.0.0 --port 8000
   ```

3. **Start the Frontend (Terminal 2):**

   ```powershell
   cd web
   npm install
   npm run dev
   ```

4. Open **http://localhost:5173** in your browser.

---

### Option B: Linux / macOS (Bash)

1. **Create `.env` (if not already present):**

   ```bash
   cp .env.example .env
   ```

2. **Quick start (both services together):**

   Install dependencies first:

   ```bash
   cd api && python3 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt && cd ..
   cd web && npm install && cd ..
   ```

   Then run:

   ```bash
   ./start.sh
   ```

   Or run them in two separate terminals:

   ```bash
   # Terminal 1 (API)
   cd api
   source .venv/bin/activate
   uvicorn app.main:app --host 0.0.0.0 --port 8000

   # Terminal 2 (Web)
   cd web
   npm run dev
   ```

3. Open **http://localhost:5173** in your browser.

---

### Demo Data (Optional)

Seed a sample user with pre-populated evidence, job analysis, match results, and resume:

```bash
# From api/ (Windows or Linux)
python scripts/seed.py
```

- **Email:** `demo@example.com`
- **Password:** `demo12345`

---

### Option C: Docker Compose (Windows & Linux)

Requires Docker Desktop (Windows) or Docker Engine + Compose plugin (Linux).

```bash
cp .env.example .env   # or Copy-Item .env.example .env on Windows
docker compose up --build
```

- App & API available through Caddy at **http://localhost** (`/api/*` routes to FastAPI, everything else to Vite).
- Uses PostgreSQL 16 (`pgdata` volume) instead of SQLite.

---

## Testing & Typecheck

**Backend (`api/`):**

```bash
cd api
python -m pytest -q
```

**Frontend (`web/`):**

```bash
cd web
npx tsc --noEmit
```

---

## Limits, Costs & Environment

Limits are enforced per user before each agent run and each LLM call:

| Variable | Role | Default |
| --- | --- | --- |
| `DATABASE_URL` | SQLite path or PostgreSQL URL | `sqlite:///./data/app.db` |
| `JWT_SECRET` | Access token signing secret (24h TTL) | `change-me-to-a-long-random-string` |
| `CORS_ORIGINS` | Comma-separated allowed origins | `http://localhost:5173,http://127.0.0.1:5173` |
| `USER_LLM_API_KEY` | Default OpenAI-compatible API key (overridable in UI) | — |
| `USER_LLM_BASE_URL` | Default Chat Completions base URL (overridable in UI) | `https://api.openai.com/v1` |
| `USER_LLM_MODEL` | Default primary/fast model (overridable in UI) | `gpt-4o-mini` |
| `USER_LLM_MODEL_STRONG` | Default strong model (overridable in UI) | `gpt-4o` |
| `RATE_LIMIT_PER_HOUR` | Max agent runs per rolling hour per user | `20` |
| `DAILY_COST_CAP_USD` | Max estimated LLM spend per UTC day per user | `1.00` |
| `LLM_INPUT_COST_PER_MTOK` | Primary model input cost ($ / 1M tokens) | `0.15` |
| `LLM_OUTPUT_COST_PER_MTOK` | Primary model output cost ($ / 1M tokens) | `0.60` |
| `LLM_STRONG_INPUT_COST_PER_MTOK` | Strong model input cost ($ / 1M tokens) | `2.50` |
| `LLM_STRONG_OUTPUT_COST_PER_MTOK` | Strong model output cost ($ / 1M tokens) | `10.00` |

Cost formula: `(tokens_in / 1e6) * input_rate + (tokens_out / 1e6) * output_rate`.

---

## API Reference

All endpoints require `Authorization: Bearer <token>` except `/api/health`, `/api/auth/signup`, and `/api/auth/login`.

| Method | Path | Description |
| --- | --- | --- |
| `GET` | `/api/health` | Liveness check |
| `POST` | `/api/auth/signup` | Create account & return JWT |
| `POST` | `/api/auth/login` | Authenticate & return JWT |
| `GET` | `/api/auth/me` | Current user, usage stats, and LLM status |
| `GET` | `/api/settings/llm` | Get effective LLM config (API key masked) |
| `PUT` | `/api/settings/llm` | Save per-user LLM API key, base URL, and models |
| `DELETE` | `/api/settings/llm` | Clear per-user LLM overrides |
| `POST` | `/api/settings/llm/test` | Test LLM connection & model |
| `GET` | `/api/pdf/sample` | Download sample Persian PDF resume |
| `GET` | `/api/profile` | Get current evidence profile |
| `POST` | `/api/profile/pdf` | Upload PDF & ingest evidence (SSE) |
| `POST` | `/api/profile/github` | Fetch public GitHub & ingest evidence (SSE) |
| `POST` | `/api/profile/interview` | Run interview step & update evidence (SSE) |
| `GET` | `/api/profile/runs` | List recent agent runs and steps |
| `GET` | `/api/jobs` | List analyzed job ads |
| `POST` | `/api/jobs` | Analyze & match a job ad (SSE) |
| `GET` | `/api/jobs/{id}` | Get analysis, match, plan, and resume |
| `POST` | `/api/jobs/{id}/feedback` | Apply feedback & rematch (SSE) |
| `POST` | `/api/jobs/{id}/resume` | Generate tailored resume (SSE) |
| `GET` | `/api/jobs/{id}/resume.pdf` | Export tailored resume as PDF |
