<div align="center">

# Brihi · ব্রীহি

**Smart rice advice for Bangladeshi farmers — irrigation, fertilizer and variety recommendations grounded in cited sources.**

[![Deploy](https://github.com/Maruf-Raduan/brihi_extended/actions/workflows/deploy.yml/badge.svg)](https://github.com/Maruf-Raduan/brihi_extended/actions/workflows/deploy.yml)
![Python](https://img.shields.io/badge/python-3.12%2B-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![Next.js](https://img.shields.io/badge/Next.js-16-000000?logo=nextdotjs&logoColor=white)
![Flutter](https://img.shields.io/badge/Flutter-Android-02569B?logo=flutter&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-4169E1?logo=postgresql&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-compose-2496ED?logo=docker&logoColor=white)
![License](https://img.shields.io/badge/license-MIT-green)

**Live:** https://extended.brihi.tech · **Demo login:** `+8801700000000` / `demo-pass-123`

📘 **[Live docs](https://extended.brihi.tech/docs)** — server status and the API reference read from the running server · **[Functional documentation](docs/FUNCTIONAL.md)** — every screen, its inputs, outputs and rules · **[MCP server](mcp_server/)** — Brihi's advice as tools for AI assistants ([connect it to Claude](MCP_START.md)).

</div>

---

## Table of contents

- [Overview](#overview)
- [Features](#features)
- [System architecture](#system-architecture)
- [The three advice engines](#the-three-advice-engines)
- [Tech stack](#tech-stack)
- [Repository layout](#repository-layout)
- [Getting started](#getting-started)
- [Configuration](#configuration)
- [API overview](#api-overview)
- [Testing](#testing)
- [CI/CD and deployment](#cicd-and-deployment)
- [Assumptions and limitations](#assumptions-and-limitations)
- [Data sources](#data-sources)
- [Contributing](#contributing)
- [License](#license)

## Overview

Brihi is an advisory platform for rice farmers in Bangladesh (Aus, Aman and Boro seasons). A farmer registers
their lands, starts a crop, and asks for advice that is computed for **that field**: today's irrigation, the
fertilizer dose for the field's agro-ecological zone, and a shortlist of suitable BRRI varieties.

Two rules shape the whole system:

1. **Every number comes from a cited source.** Fertilizer doses come from the BARC *Fertilizer Recommendation
   Guide 2024* (FRG-2024) with the book page; irrigation uses FAO-56 Penman–Monteith ET₀ and an alternate
   wetting-and-drying (AWD) water balance; variety data comes from BRRI.
2. **The language model never calculates.** A chat assistant (Gemini + LangGraph) explains results in Bangla or
   English, but doses and water amounts come only from the deterministic engines. Where the sources are silent,
   the API answers `422` and says what is missing instead of guessing.

The same backend serves a web app and an Android app.

## Features

| | |
|---|---|
| **Irrigation advice** | Daily FAO-56 ET₀ × Kc crop water demand, a replayed field water balance and the AWD rule (irrigate at −150 mm tube level, refill to +50 mm), with ponded phases for establishment and flowering. Farmer tube readings and logged irrigations correct the model. |
| **Fertilizer advice** | FRG-2024 dose tables from a soil test (classified per nutrient), or the printed zone patterns when no soil test is given. Nutrient kg → urea, TSP/DAP, MoP, gypsum, ZnSO₄, scaled to the land's area, with the book page for every dose. |
| **Variety shortlist** | Rule-based BRRI filter (season, land type, transplanting window, stress tolerances, maximum duration) ranked by BRRI average yield, with the reasons each variety passed. |
| **Crop calendar** | What to do this week and next for the active crop: basal fertilizer, urea splits, when to stop irrigating, harvest. Dates estimated from the variety's duration are labelled. Android can remind at 7 a.m. |
| **Field diary** | Lands, crop cycles, irrigation and fertilizer logs, water-state history and stored advice records per farmer. |
| **Satellite view** | A year of Sentinel-2 plant density (NDVI) and water (NDWI) for each land, from the public Planetary Computer, with a plain-language timeline and flags for possible flood, long waterlogging and unusual decline. Uses a square of the land's area around its point. |
| **Field check** | The farmer walks to five places marked on a field picture and taps how each looks; spread and better/worse are counted from that. When something is wrong, one leaf photo is read by our own EfficientNet-B0 model (82.8% on 424 held-out dataset images; field photos will likely score lower) and by Gemini. If they disagree it says it cannot tell. It asks for a follow-up photo after 7 days. For a named disease it shows field, water and fertilizer steps from BRRI's fact sheets with the page number. It names no pesticide or dose; the farmer is sent to the agriculture office for those. |
| **Chat assistant** | Bangla/English assistant with tools scoped to the signed-in farmer and a page-referenced FRG-2024 knowledge base (Chroma). Speak a question (browser or phone speech recognition) and listen to the answer in a Gemini voice. |
| **Farm money** | Costs, harvest and sales per season, typed or read from a memo, receipt, PDF or voice note into rows the farmer checks before saving. Season-by-season comparison and a next-season cost range from LightGBM models trained on **synthetic** data only (`ml/train_cost_model.py`). |
| **Sell or keep** | From today's paddy price the farmer enters: gain or loss against recorded costs, the price needed to make storing pay, and how far prices tend to move (LightGBM on WFP retail coarse rice data, not paddy). The model did not beat "price stays the same" in backtests, so it gives a range, not a direction. |
| **Home weather** | Today and the next six days at a land: temperature, rain, wind and gusts from Open-Meteo, with warnings from our own thresholds (thunderstorm, heavy rain, strong wind, heat, cold). Not an official warning service. |
| **Voice call** | A live two-way call with the same assistant and tools over the Gemini Live API (`GEMINI_LIVE_MODEL`). Unlike chat replies, spoken numbers cannot be checked before they are heard. |
| **Agro-ecological zone lookup** | The BARC AEZ is found from the land's coordinates using official zone polygons, with boundary warnings. |
| **Web and Android clients** | Same API, the same features and the same Bangla/English strings; light and dark themes. |
| **Live docs** (`/docs`) | Public page on the site: server status, version and latency, and an API reference built from the running server's OpenAPI document, with a live call to try. |
| **MCP server** | [`mcp_server/`](mcp_server/) gives irrigation, fertilizer and variety advice, weather, zones and prices to Claude or any MCP client as nine tools that call the REST API. |

## System architecture

- **Presentation** – Next.js web client and Flutter Android client talk to the same REST API.
- **Gateway** – Caddy terminates HTTPS (automatic Let's Encrypt certificate for `extended.brihi.tech`, plain HTTP on any other host), sends `/api/*` to the API (stripping the prefix) and everything else to the web container.
- **Application** – FastAPI routers and JWT auth call advice services, which call pure-function domain engines. The
  LangGraph agent reaches the same services through user-scoped tools.
- **Data and knowledge** – PostgreSQL 16 (raw SQL, no ORM) holds reference data and farmer data; Chroma holds the
  FRG-2024 text chunks; weather comes from a stored 2015–2025 series or the live Open-Meteo API.
- **External** – Gemini (chat, embeddings, speech, Live API), Open-Meteo, and Microsoft Planetary Computer (Sentinel-2).

## The three advice engines

| Engine | Method | Source |
|---|---|---|
| **Irrigation** | Load crop and soil context → start from the last stored water state → per day: weather, ET₀ (FAO-56 PM), Kc from the stage clock, ETc, effective rain, water balance → compare with the AWD trigger → recommended amount → update the stored state | FAO-56; BRRI AWD factsheet; project water-balance guide |
| **Fertilizer** | Soil test → class per nutrient (Ch. 7) → dose table by season, yield goal and class; or no soil test → zone pattern (Ch. 8) → nutrient-to-product conversion (App. 10) → scale to the land | BARC FRG-2024 |
| **Variety** | Filter by season, land type, transplanting window, stress tags and duration → rank by BRRI yield → return reasons and counts of what was excluded | BRRI Rice Knowledge Bank |

All three store their input, output and engine version in `advice_records`, so every recommendation can be audited.
Details and equations: [`backend/docs/irrigation_equations.md`](backend/docs/irrigation_equations.md),
[`backend/docs/frg/`](backend/docs/frg/) and [`backend/CONTEXT.md`](backend/CONTEXT.md).

## Tech stack

| Layer | Technology |
|---|---|
| Backend | Python 3.12+, FastAPI, psycopg 3 (raw SQL), PostgreSQL 16, `uv` |
| AI / ML | LangGraph agent, Google Gemini (chat, embeddings, speech, Live), Chroma vector store, EfficientNet-B0 (ONNX) leaf model, LightGBM cost and price models |
| Web | Next.js 16 (App Router), React 19, TypeScript, Tailwind CSS 4, shadcn/ui |
| Android | Flutter, Provider, go_router, fl_chart, secure storage |
| Infrastructure | Docker Compose, Caddy 2, GitHub Actions, Docker Hub |

## Repository layout

```
.
├── backend/          FastAPI service, domain engines, agent, migrations, reference data
│   ├── src/agri/     api · services · domain · agent · rag · db · weather
│   ├── migrations/   raw SQL migrations (0001 … 0012)
│   ├── data/         verified reference CSVs (FRG, BRRI, soils, AEZ polygons) and 2015–2025 weather
│   └── tests/        unit and integration tests
├── web_frontend/     Next.js web app (Bangla default, English toggle)
├── mobile_app/       Flutter Android app (same screens and API as the web app)
├── mcp_server/       MCP server: the advice API as tools for AI assistants
├── ml/               training scripts for the leaf, cost and price models (+ exported leaf model)
├── docs/             functional documentation, satellite notes, field-walk prototype
├── Caddyfile         reverse-proxy routes
├── docker-compose.yml        production-like stack: db, api, web, caddy
└── .github/workflows/        CI, deploy, Android release
```

## Getting started

### Option 1 – everything with Docker (recommended)

Requirements: Docker with the Compose plugin.

```bash
git clone https://github.com/Maruf-Raduan/brihi_extended.git
cd brihi_extended

cp .env.example .env                       # database password for Compose
cp backend/.env.example backend/.env       # API settings: set JWT_SECRET and GOOGLE_API_KEY (chat)

docker compose up --build
```

Open **http://localhost** and sign in with the demo button. Caddy serves the web app and forwards `/api/*` to the API
(for example `http://localhost/api/health`). On first start the API container runs the migrations, seeds the
reference data and builds the knowledge base.

Without a `GOOGLE_API_KEY` the app works except the chat assistant. To try everything offline, set
`EMBEDDING_PROVIDER=hash` (lower-quality retrieval, for demos and tests only).

### Option 2 – develop each part locally

**Backend** (needs [uv](https://docs.astral.sh/uv/) and Docker for Postgres)

```bash
cd backend
cp .env.example .env
docker compose up -d db                       # Postgres on localhost:5433
uv sync
uv run agri-db setup --demo                   # migrate + seed + demo farmer
uv run agri-kb ingest                         # build the knowledge base
uv run uvicorn agri.api.app:app --reload      # http://localhost:8000/docs
```

Demo farmer (with `--demo`): `+8801700000000` / `demo-pass-123`.

**Web**

```bash
cd web_frontend
cp .env.example .env.local
npm install
npm run dev                                   # http://localhost:3000
```

**Android** (needs the [Flutter SDK](https://docs.flutter.dev/get-started/install) ≥ 3.29 and Android Studio)

```bash
cd mobile_app
./tool/setup_android.sh                       # one time: generates android/, permissions, icon
flutter run --dart-define=API_BASE_URL=http://10.0.2.2:8000
# or keep the settings in a file: cp dart_defines.example.json dart_defines.json
# flutter run --dart-define-from-file=dart_defines.json
```

`10.0.2.2` is the host machine as seen from the emulator. With the Docker stack from option 1 use
`--dart-define=API_BASE_URL=http://10.0.2.2/api`. On a real phone use your computer's LAN address.
See [`mobile_app/README.md`](mobile_app/README.md) for details.

## Configuration

**Backend** (`backend/.env`, template in [`backend/.env.example`](backend/.env.example))

| Variable | Default | Meaning |
|---|---|---|
| `DATABASE_URL` | – | PostgreSQL connection string (set by Compose in Docker) |
| `JWT_SECRET` | – | Signing key for access tokens; use 32+ random bytes |
| `GOOGLE_API_KEY` | – | Gemini key for chat and embeddings |
| `GEMINI_CHAT_MODEL` / `GEMINI_EMBEDDING_MODEL` | `gemini-3.5-flash` / `gemini-embedding-001` | Model names |
| `EMBEDDING_PROVIDER` | `gemini` | `gemini`, or `hash` for offline demos and tests |
| `WEATHER_SOURCE` | `openmeteo` | `openmeteo` (live) or `stored` (2015–2025 series, for reproducible research replays) |
| `REDIS_URL` | – | Optional Redis cache for weather, satellite and speech answers (`redis://redis:6379/0` in Docker). Without it, or when Redis is down, the API works the same, only slower |
| `CHROMA_PATH` | `var/chroma` | Knowledge-base location |
| `CORS_ORIGINS` | `http://localhost:3000,…` | Browser origins allowed to call the API |
| `POSTGRES_PASSWORD` | `agri` | Database password (compose) |

**Web** – `NEXT_PUBLIC_API_BASE_URL` (API root; `/api` behind Caddy) and `NEXT_PUBLIC_SHOW_DEMO_LOGIN` (`1` shows the demo button). Both are baked in at build time.

**Android** – `--dart-define=API_BASE_URL=…` and `--dart-define=SHOW_DEMO_LOGIN=true`.

## API overview

The site's [`/docs`](https://extended.brihi.tech/docs) page lists every endpoint from the running server. Swagger UI is
served at `/docs` when the API runs on its own (`http://localhost:8000/docs`).

| Area | Endpoints |
|---|---|
| Auth | `POST /auth/register` · `POST /auth/login` · `GET /auth/me` |
| Lands | `GET/POST /lands` · `GET/PATCH/DELETE /lands/{id}` (the zone is looked up on save) |
| Crops | `GET/POST /lands/{id}/cycles` · `POST /lands/{id}/cycles/{cid}/harvest` |
| Calendar | `GET /lands/{id}/calendar` |
| Diary | `…/irrigation-logs` · `…/fertilizer-logs` · `…/water-observations` · `…/water-state` |
| Advice | `POST /lands/{id}/advice/irrigation` · `/fertilizer` · `/variety` · `GET /lands/{id}/advice` |
| Reference | `GET /reference/aez` · `/varieties` · `/soil-types` · `/percolation-evidence` |
| Disease | `POST /lands/{id}/disease` · `GET /lands/{id}/disease` · `GET /disease/follow-ups` |
| Satellite | `GET /lands/{id}/satellite` |
| Chat | `POST /chat` · `POST /chat/speech` · `GET /chat/sessions` · `GET /chat/sessions/{id}/messages` · `WS /chat/live` (voice call) |
| Farm money | `GET /lands/{id}/farm` · `POST /lands/{id}/farm/entries` · `DELETE …/farm/entries/{eid}` · `POST /lands/{id}/farm/extract` · `GET /lands/{id}/farm/forecast` |
| Market | `GET /market/rice` · `GET /lands/{id}/farm/sell` |
| Weather | `GET /lands/{id}/weather` |
| Health | `GET /health` |

Example – irrigation advice for today:

```bash
TOKEN=$(curl -s localhost:8000/auth/login -H 'content-type: application/json' \
  -d '{"phone":"+8801700000000","password":"demo-pass-123"}' | python3 -c 'import sys,json;print(json.load(sys.stdin)["access_token"])')

curl -s localhost:8000/lands -H "authorization: Bearer $TOKEN"            # find a land id
curl -s -X POST localhost:8000/lands/<LAND_ID>/advice/irrigation \
  -H "authorization: Bearer $TOKEN" -H 'content-type: application/json' \
  -d '{"on":"2026-03-15","flowering":false,"percolation_scenario":"typical"}'
```

## Testing

```bash
# backend – needs Postgres; the fixtures wipe a database whose name contains "test"
cd backend
TEST_DATABASE_URL=postgresql://agri:agri@127.0.0.1:5433/agri_test uv run pytest

# web
cd web_frontend && npm run lint && npm run build

# Android
cd mobile_app && flutter analyze && flutter test

# MCP server (offline; the API is faked)
cd mcp_server && uv run pytest
```


## CI/CD and deployment

GitHub Actions workflows in [`.github/workflows/`](.github/workflows/). The pipeline runs **only on a push to `main`**
(pull requests and other branches trigger nothing):

| Workflow | Trigger | What it does |
|---|---|---|
| `deploy.yml` | push to `main` (or manual) | **1.** Calls `ci.yml`: backend tests (Postgres 16), web lint and build, Flutter analyze and test, and a Docker smoke test of the full stack. **2.** Publishes `brihi-exp-api` and `brihi-exp-web` to Docker Hub. **3.** Copies the compose files to the server over SSH, pulls and restarts, health-checks, and **rolls back automatically** if the new version is unhealthy. |
| `ci.yml` | called by `deploy.yml`; manual | The checks above. |
| `mobile-release.yml` | manual only | Builds the release APK and keeps it as a downloadable artifact. |

Required setup:

| Where | Name |
|---|---|
| Repository secrets | `DOCKERHUB_USERNAME`, `DOCKERHUB_TOKEN` (access token with read/write) |
| Environment secrets (`production` environment) | `SSH_HOST` (bare IP or hostname), `SSH_USER`, `SSH_KEY` (full private key including the `BEGIN`/`END` lines) |
| Repository variables (optional) | `DEPLOY_PATH` (default `~/agri`), `API_BASE_URL` (for the APK) |
| On each server | Docker with Compose, `~/agri/backend/.env` with `JWT_SECRET` and `GOOGLE_API_KEY`, at least 5 GB free disk, ports 80 and 443 open, and a DNS record for `extended.brihi.tech` pointing at the server (Caddy fetches the certificate itself) |

Add required reviewers to the `production` environment to gate every deploy on a manual approval.

## Assumptions and limitations

The full list is in [`backend/CONTEXT.md`](backend/CONTEXT.md) (§7 and §8). The ones that matter most when reading results:

- Kc is the same for every variety (FAO-56 rice values); stage lengths are a fixed share of the variety's duration.
- Drainable porosity (0.12 / 0.15 / 0.22) is a modelling assumption without a supporting publication.
- Percolation evidence for Bangladesh is thin (two abstract-only measurements); a farmer's own value always wins.
- The −150 / +50 mm AWD levels follow IRRI and BRRI guidance; flowering is not detected automatically.
- Variety ranking uses BRRI's printed average yield. It is **not** a yield forecast for the field.
- The FRG-2024 Appendix 9 organic-manure adjustment is not applied.
- Weather comes from a 3–5 km grid, so a field can fall in a different zone than its weather cell.

Brihi is decision support, not a substitute for local extension advice.

## Data sources

- BARC, *Fertilizer Recommendation Guide 2024* (FRG-2024)
- BRRI Rice Knowledge Bank variety profiles and the BRRI AWD factsheet
- FAO Irrigation and Drainage Paper 56 (Penman–Monteith ET₀, crop coefficients)
- Open-Meteo weather data
- Sentinel-2 L2A imagery via Microsoft Planetary Computer
- BRRI disease fact sheets; public rice-leaf image datasets (leaf model)
- WFP Bangladesh retail coarse-rice prices (price ranges)
- BARC agro-ecological zone polygons

## Contributing

1. Branch from `main` and open a pull request. Every push to `main` is tested and deployed to production, so run the checks locally first (no CI runs on pull requests).
2. Keep the checks green: backend tests, web lint/build, Flutter analyze/test.
3. Behaviour, schema or data changes: bump the version in `backend/pyproject.toml` and `backend/src/agri/__init__.py`
   and add a line to the changelog in [`backend/CONTEXT.md`](backend/CONTEXT.md).
4. Never commit secrets; configuration goes in `.env` files and GitHub secrets.

## License

Released under the [MIT License](LICENSE).
