.PHONY: up down db setup demo kb run test lint
up:        ; docker compose up --build
down:      ; docker compose down
db:        ; docker compose up -d db
setup:     ; uv run agri-db setup
demo:      ; uv run agri-db setup --demo
kb:        ; uv run agri-kb ingest
run:       ; uv run uvicorn agri.api.app:app --reload
test:      ; uv run pytest
lint:      ; uv run ruff check src tests
