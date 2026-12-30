# AI Assistant — conversational service assistant for IGA Importaciones
Branch: `feature/ai-assistant` · Delivery: `single-pr` (work-unit commits on the feature branch) · Runners: `uv run pytest` (backend), `bun run build` (frontend)

## Specs

S1. Frontend chat widget: "Floating Button on the bottom right side: Lets you to open a modal that is a chat, you can write to it and it will answer you anything about the service, communicated to the backend service". Applies to both `/` (es) and `/en/` (en) locales, with localized UI strings and native `<dialog>` modal semantics (Modern Web Guidance).

S2. Backend directory: "A new dir /backend that contains all the backend config".

S3. Python tooling: "Python backend: use uv to set up".

S4. Dependencies and responsibilities: "Dependencies: fastapi (apis), pydantic (schemas), pydantic-ai (google models only, install it with pydantic-ai-slim[google]), sqlalchemy and sqlite to the RAG system, aden[gemini] to manage the token consumption per user (validated by ip)".
   - Package resolution: `aden[gemini]` is not published on PyPI; `aden-py[gemini]` is the distribution that provides import `aden` and the documented `aden[gemini]` extra.
   - [design] API contract shared by frontend and backend: `POST /api/chat` with JSON `{"message": string, "language": "es"|"en", "history": [{"role": "user"|"assistant", "content": string}]}` returns `200 {"reply": string}`; returns `429` with `{"detail": "..."}` when the per-IP token budget is exhausted; `GET /health` returns `{"status": "ok"}`.
   - [design] Configuration via environment variables: `GOOGLE_API_KEY`, `GEMINI_MODEL` (default `gemini-2.5-flash`), `DATABASE_URL` (default `sqlite:///./assistant.db`), `MAX_TOKENS_PER_IP` (default `10000`), `CORS_ORIGINS` (default `http://localhost:4321,http://localhost:4322,https://ym4rx.github.io`), `ADEN_API_KEY` / `ADEN_API_URL` (optional), `PUBLIC_API_URL` (frontend, default `http://localhost:8000`).

## Tasks

- T1 (S2-S4) Backend scaffold (uv pyproject, `uv.lock`, config, `.env.example`, README update) — delegated (backend writer) — done — commit `d93f582`
- T2 (S4) RAG system: SQLAlchemy/SQLite models, ingestion of site service & company content, lexical retrieval, tests — delegated (backend writer) — done — commit `d93f582`
- T3 (S4) Aden instrumentation + per-IP token accounting and budget enforcement, tests — delegated (backend writer) — done — commit `d93f582`
- T4 (S4) Pydantic-ai Google agent, FastAPI `/api/chat` + `/health`, Pydantic schemas, CORS, tests — delegated (backend writer) — done — commit `d93f582`
- T5 (S1) Frontend floating button + native `<dialog>` chat modal + es/en i18n + Layout integration + build check — delegated (frontend writer) — done — commit `c31ace1`

## Log

L1 (2026-12-30): "i want to implement a feature that lets the users to use an ai assistant to ask about the service the client offers.

# Frontend:
- Floating Button on the bottom right side: Lets you to open a modal that is a chat, you can write to it and it will answer you anything about the service, communicated to the backend service

# Backend:
- A new dir /backend that contains all the backend config
- Python backend: use uv to set up, 
- Dependencies: fastapi (apis), pydantic (schemas), pydantic-ai (google models only, install it with pydantic-ai-slim[google]), sqlalchemy and sqlite to the RAG system, aden[gemini] to manage the token consumption per user (validated by ip)

use odd."

- Exploration: Astro 7 static site with Tailwind v4, i18n `es` (default, `/`) and `en` (`/en/`), `base: "/idaisel-guevara-landing/"`, shared `Layout.astro`, `src/content/services/{es,en}/*.md` and `src/i18n/locales/{es,en}/*.ts` hold all service copy. `uv 0.14.0`, `Python 3.12.3`, `bun`, and branch `feature/ai-assistant` are already present.
- Library checks: `aden-py[gemini]` provides `aden` with `instrument_async`, `MeterOptions`, `before_request`, `get_context_id` (contextvars-friendly), and instruments `google.genai` (the SDK used by pydantic-ai's GoogleModel). RDD is enabled (global).
- Delivery strategy chosen: `single-pr` — work-unit commits on the existing feature branch, no delivery automation.
- Implementation: two parallel bounded writers on disjoint surfaces (backend `backend/**`, `.gitignore`, `README.md`; frontend `src/components/shared/AiAssistant.astro`, `src/layouts/Layout.astro`, `src/i18n/locales/**`). Seam check verified `{message, language, history}` → `{"reply": ...}` / 429 matches on both sides.
- Parent spot check: fixed missing `python-dotenv` dependency that would have silently ignored `backend/.env`; `uv lock && uv sync && uv run pytest -q` → 11 passed; `bun run build` → 2 pages built (pre-existing `astro-icon src/icons` ENOENT warning, harmless).
- Native RDD assessment (`gentle-ai review assess --untracked-scope select ...`): `risk: medium`, `review_due: false`, `review_due_reason: under_budget`, 24 paths / 3960 changed lines. No native review ceremony required; writer self-verification + parent spot check stand.
- Risk: none (new isolated backend and widget; no existing auth, stored data, public contracts, or concurrency primitives changed).
- Live Gemini replies require `GOOGLE_API_KEY` in `backend/.env`; no real API calls were made in tests.

- 2026-12-30 user bug report: "i found a frontend bug, when you insert content the page reloads everytime and no chat is saved"
- Root cause: `<ClientRouter />` registers a `submit` listener on `document` in `<head>`, before `AiAssistant.astro`'s script. Its handler hijacks every same-origin form with a method other than `dialog`, calling `preventDefault()` and navigating (`z(...)`), which resets the dialog and the `WeakMap` chat state. Our bubble-phase listener ran second, too late.
- Fix: `method="dialog"` on the chat form (ClientRouter explicitly skips `method="dialog"`) plus a capture-phase `submit` listener (`addEventListener('submit', handler, true)`) so `preventDefault()` wins regardless of listener registration order; `handleSend` already prevents the native dialog close.
- Verification (no JS test framework in repo; real headless Chrome CDP against scratch copies of `dist/` outside the worktree): pre-fix bytes → navigation resets dialog, 0 user bubbles; fixed bytes → 2 consecutive messages produce 2 user bubbles, dialog stays open, no navigation. `bun run build`: 2 pages built.
