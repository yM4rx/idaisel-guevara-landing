# Astro Starter Kit: Basics

```sh
bun create astro@latest -- --template basics
```

> 🧑‍🚀 **Seasoned astronaut?** Delete this file. Have fun!

## 🚀 Project Structure

Inside of your Astro project, you'll see the following folders and files:

```text
/
├── public/
│   └── favicon.svg
├── src
│   ├── assets
│   │   └── astro.svg
│   ├── components
│   │   └── Welcome.astro
│   ├── layouts
│   │   └── Layout.astro
│   └── pages
│       └── index.astro
└── package.json
```

To learn more about the folder structure of an Astro project, refer to [our guide on project structure](https://docs.astro.build/en/basics/project-structure/).

## 🧞 Commands

All commands are run from the root of the project, from a terminal:

| Command               | Action                                           |
| :-------------------- | :----------------------------------------------- |
| `bun install`         | Installs dependencies                            |
| `bun dev`             | Starts local dev server at `localhost:4321`      |
| `bun build`           | Build your production site to `./dist/`          |
| `bun preview`         | Preview your build locally, before deploying     |
| `bun astro ...`       | Run CLI commands like `astro add`, `astro check` |
| `bun astro -- --help` | Get help using the Astro CLI                     |

## 👀 Want to learn more?

Feel free to check [our documentation](https://docs.astro.build) or jump into our [Discord server](https://astro.build/chat).

## AI Assistant backend

The conversational assistant backend lives in `backend/` and uses Python 3.12+ with [`uv`](https://docs.astral.sh/uv/), FastAPI, SQLite/SQLAlchemy (lexical RAG over the site's services and company copy), `pydantic-ai-slim[google]` (Gemini), and Aden (`aden-py[gemini]`, imported as `aden`) for per-IP token metering and budget enforcement.

> Package note: `aden[gemini]` is not published on PyPI. The distribution is `aden-py[gemini]` (its Python import name is `aden`), and it is already declared in `backend/pyproject.toml`.

### Setup and run

```sh
cd backend
uv sync
cp .env.example .env   # edit .env and set GOOGLE_API_KEY for live Gemini replies
uv run uvicorn app.main:app --reload
```

The API listens on `http://localhost:8000` by default:

- `GET /health` → `{"status": "ok"}`
- `POST /api/chat` with `{"message": "...", "language": "es", "history": [{"role": "user", "content": "..."}]}` → `200 {"reply": "..."}` or `429 {"detail": "..."}` when the IP's token budget is exhausted.

### Environment variables

Configured in `backend/.env` (see `backend/.env.example` for comments and defaults):

| Variable | Default | Description |
| :--- | :--- | :--- |
| `GOOGLE_API_KEY` | unset | Gemini API key used by pydantic-ai's `GoogleModel` |
| `GEMINI_MODEL` | `gemini-2.5-flash` | Gemini model name |
| `DATABASE_URL` | `sqlite:///./assistant.db` | SQLAlchemy URL for the RAG and token usage SQLite database |
| `MAX_TOKENS_PER_IP` | `10000` | Maximum cumulative tokens per client IP before `429` responses |
| `CORS_ORIGINS` | `http://localhost:4321,http://localhost:4322,https://ym4rx.github.io` | Comma-separated allowed CORS origins |
| `ADEN_API_KEY` / `ADEN_API_URL` | unset (optional) | Optional Aden control-plane credentials; metering and budgets work locally without them |
| `CONTENT_ROOT` | repo `src/content/services` | Optional path to markdown service content (`{es,en}/*.md`) |
| `PUBLIC_API_URL` | `http://localhost:8000` | Frontend-only variable: base URL of this backend |

### Tests

Tests run fully offline (no Gemini key required, using `FunctionModel` and temporary SQLite databases):

```sh
cd backend && uv run pytest -q
```
