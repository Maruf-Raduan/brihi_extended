# Agri – rice advisory backend (Bangladesh)

Fertilizer (BARC FRG-2024) and irrigation (FAO-56 + AWD) advice for Aus, Aman and Boro rice, with a Gemini/LangGraph chat agent
over a Chroma knowledge base. FastAPI, PostgreSQL (raw SQL, no ORM).

**Read [CONTEXT.md](CONTEXT.md)** – architecture, data model, assumptions, open items and the changelog.

```
cp .env.example .env
docker compose up --build        # API http://localhost:8000/docs, Postgres on localhost:5433
```
Local: `docker compose up -d db && uv sync && uv run agri-db setup --demo && uv run uvicorn agri.api.app:app --reload`
(demo farmer `+8801700000000` / `demo-pass-123`). Tests: `uv run pytest`.
