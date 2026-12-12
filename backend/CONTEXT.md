# CONTEXT

Single source of truth for what this project is, how it is built and what is still open.
**Version: 0.4.11** (matches `src/agri/__version__`). Bump the version and add a changelog line for every change that
alters behaviour, schema, data or a decision. Numbering: `MAJOR.MINOR.PATCH` — MAJOR = breaking API/schema change,
MINOR = new feature/data, PATCH = fix/doc.

## 1. Purpose
Advisory backend for Bangladeshi rice farmers (Aus, Aman, Boro) with three features:
1. **Fertilizer recommendation** – BARC *Fertilizer Recommendation Guide 2024* (FRG-2024).
2. **Rice variety recommendation** – rule-based shortlist from BRRI variety data (season, land type, transplanting window, optional stress needs, max duration), ranked by BRRI average yield (`domain/variety.py`, `POST /lands/{id}/advice/variety`). Not a yield forecast; not other crops.
3. **Irrigation** – FAO-56 Penman-Monteith ET₀ → Kc/ETc → AWD field water balance.

Rule: every number comes from a source document with a page/section reference; nothing is invented. Where the sources are
silent the API says so (HTTP 422 with what is missing) instead of guessing.

## 2. Architecture
```
FastAPI (src/agri/api)  ──►  services (src/agri/services)  ──►  domain engines (src/agri/domain, pure functions)
        │                          │                                   et0 · kc · water_balance · fertilizer · aez · variety
        │                          └─► PostgreSQL 16 (raw SQL, psycopg3, no ORM)    port 5433 on the host
        └─► /chat ─► LangGraph agent (src/agri/agent) ─► tools ─► the same services
                                      │                       └─► Chroma knowledge base (src/agri/rag)
                                      └─► Gemini chat + embeddings (langchain-google-genai)
```
* The LLM never calculates. Doses and irrigation amounts come only from the deterministic engines; the agent explains them and
  retrieves guide text (book pages) from Chroma.
* Tools take the caller from the run config (`user_id`, `land_id`), never from model arguments → a farmer cannot read another's land.
* Zone comes from latitude/longitude via the BARC AEZ polygons (`data/reference/geo/aez_polygons.geojson`). District/upazila are not used.

## 3. Repository layout
| Path | Content |
|---|---|
| `src/agri/domain/` | `et0.py`, `kc.py`, `water_balance.py`, `fertilizer.py`, `aez.py`, `variety.py` |
| `src/agri/services/` | `irrigation.py` (replay of the daily balance), `fertilizer.py`, `variety.py` |
| `src/agri/api/` | `app.py`, `routers.py`, `schemas.py`, `deps.py` |
| `src/agri/agent/` | `tools.py`, `graph.py` (LangGraph), `chat.py` |
| `src/agri/rag/` | `embeddings.py` (Gemini / offline hash), `store.py` (Chroma), `cli.py` (`agri-kb`) |
| `src/agri/db/` | `migrate.py`, `seed.py`, `cli.py` (`agri-db`), `pool.py`, `demo.py` |
| `src/agri/weather/` | `openmeteo.py` (live), `stored.py` (2015-2025 data from `weather_daily`), `factory.py` (chooses by `WEATHER_SOURCE`) |
| `migrations/` | `NNNN_name.sql` with `-- migrate:up` / `-- migrate:down` |
| `data/reference/` | verified CSVs: `frg/`, `brri/`, `irrigation/`, `geo/`, `locations.csv` |
| `data/weather/` | 2015-2025 daily weather for the 5 start locations |
| `data/knowledge/` | `frg2024_rag_all.jsonl` (124 chunks for Chroma) |
| `data/raw`, `data/archive` | source extracts and retired files (not used at runtime) |
| `scripts/` | data-collection / extraction scripts (need `uv sync --group pipeline`); only reading, never run at startup. |
| `docs/` | `frg/LIMITATIONS.md`, `irrigation_equations.md` |
| `tests/` | unit + integration tests (integration needs Postgres, DB `agri_test`) |

## 4. Database
* PostgreSQL 16, **UTF8 required** (the migrator refuses other encodings), host port **5433**.
* Migrations: raw SQL, `agri-db migrate | status | rollback --steps N | new NAME`. Each runs in one transaction, guarded by an advisory lock;
  applied files are checksummed in `schema_migrations` (editing an applied migration is an error).
* Seeds: `agri-db seed [--only a,b] [--force] [--demo]`, idempotent upserts keyed on natural keys, checksums in `seed_history`.
  `agri-db setup` = migrate + seed. `agri-db reset --yes` is dev-only.
* Tables
  * Reference (seeded): `aez*`, `soil_classes`, `critical_limits`, `soil_test_interpretation`, `rice_dose_table`, `ch8_rice_patterns`,
    `fertilizer_composition`, `conversion_factors`, `organic_*`, `regression_equations_rice`, `frg_*`, `locations`, `varieties`,
    `variety_seasons`, `variety_kc_stages`, `soil_types` (with sourced percolation low/typical/high + status), `percolation_evidence` (one row per cited number), `irrigation_protocols`, `weather_daily`.
  * Farmer data: `users`, `lands`, `crop_cycles` (one active per land), `irrigation_logs`, `fertilizer_logs`, `field_water_state`,
    `advice_records`, `chat_sessions`, `chat_messages`.

### Farmer data model
`user 1─* land 1─* crop_cycle`; irrigation/fertilizer logs hang off the land (and the active cycle when not given).
`field_water_state(land_id, state_date, s_mm)` is the running memory of the water balance; a farmer's tube reading Z is converted to S and overrides it.

## 5. Method summary
**Irrigation** (`docs/irrigation_equations.md`): ET₀ (FAO-56 PM, G=0, wind 10 m→2 m) × Kc (ini/dev/mid/late, linear interpolation,
mid/end climate-adjusted) = ETc. S = Z (Z≥0) or Z·φd (Z<0). Pe = rain up to bund height. S_prov = S_t + Pe − ETc − L.
If S_prov ≤ S_trigger then I = S_target − S_prov; S_{t+1} = S_prov + I. Phases (BRRI AWD factsheet p.7.6): AWD = trigger Z −150 mm × φd, target +50 mm; first 15 days after transplanting and at flowering = 2–4 cm standing water (trigger +20, target +40 mm); last 15 days before a Boro harvest (14 days otherwise) = no irrigation, the field dries.
Past days are replayed with *logged* irrigation (default 0); today's recommendation is returned and stored in `advice_records`.

**Percolation**: land value (`percolation_mm_day`) wins; otherwise the soil's sourced value for the chosen `percolation_scenario`
(low/typical/high, default typical). Ranges are never averaged: where sources disagree or only a range exists there is no
`typical` and the API returns 422 asking for a scenario or a land value. The response carries the basis, status and citations.

**Variety**: keep varieties with a BRRI season equal to the requested one; BRRI's Bangla land-type phrase must include the land's
class (HL/MHL/MLL/LL; phrases are read literally, "A থেকে B" as a range); the planned transplanting date must be inside BRRI's window
(cross-year windows handled; varieties with no window are kept but flagged `no_window_data` and ranked after checked ones);
optional `needs` (salinity, drought, flood, cold, tidal, haor, char) require the BRRI-derived tag; optional max duration. Rank = BRRI yield
desc, then shorter duration. Each result lists its reasons.

**Fertilizer**: with a soil test → value → class (Table in Ch.7 interpretation, p.215-216) → dose range from the yield-goal table
(p.72 etc.); classes High/Very high have no dose (FRG p.11: no response expected). Without a soil test → Ch.8 zone patterns for the AEZ.
Nutrient kg → product kg with Appendix 10 factors (p.220). Book page = PDF page − 15.

## 6. API (see `/docs` when running)
`/auth/register|login|me` · `/lands` CRUD (AEZ looked up on save) · `/lands/{id}/cycles` · `/lands/{id}/irrigation-logs` ·
`/lands/{id}/fertilizer-logs` · `/lands/{id}/water-observations` · `/lands/{id}/water-state` ·
`POST /lands/{id}/advice/irrigation|fertilizer|variety` · `GET /lands/{id}/advice` · `/reference/aez|varieties|soil-types|percolation-evidence` ·
`POST /chat`, `/chat/sessions[/{id}/messages]` · `/health`.

## 7. Assumptions and known limitations (read before trusting numbers)
| # | Item |
|---|---|
| A1 | Kc is identical for every variety (FAO-56 rice values); stage lengths are a fixed share (20/25/35/20 %) of the variety's total duration. |
| A2 | The Kc stage clock starts at **sowing_date** (or transplanting_date if sowing is missing), not at transplanting minus seedling age. |
| A3 | Soil φd (0.12 / 0.15 / 0.22) has **no supporting publication** (only the project's Field_Water_Balance guide) - a modelling assumption. The −150 / +50 mm AWD levels match IRRI's safe AWD (15 cm / ~5 cm) and Paul et al. 2013 (BRRI), but BRRI's Knowledge Bank page says 20 cm; flowering and the first 15 days after transplanting follow BRRI p.7.6 (2–4 cm standing water: trigger +20, refill +40 mm), and irrigation stops 15 days (Boro) / 14 days before harvest. |
| A4 | Percolation evidence (see `percolation_evidence`): Bangladesh measurements exist only for silt loam (Singha 2014, 1/4.18/8.5) and loam (Rahman 2023, 4.73), both **abstract-only**; heavy clay = FAO defaults 2 vs 4 (disagree, unreferenced); clay loam = India 14.8–20.8 (weak hardpan); sandy loam = Indonesia 10.1; silty clay = no data (422). Texture predicts percolation poorly (hardpan, groundwater depth, method) - treat as priors; a farmer/field value is better. Full report: reports/Rice percolation rates by soil type.md. |
| A5 | `bund_height_mm` and `soil_type_id` have no default; irrigation advice needs them. |
| A6 | With no stored water state the field is assumed to be at the +50 mm target when the cycle begins. |
| A7 | "Flowering" is not detected automatically; the caller passes `flowering=true`. |
| A8 | Rs/Rso is capped at 1.0 (FAO-56 rule, not in the project guide) → up to ~0.3 mm/day difference from the older repo ET₀ on very clear days. ET₀ vs Open-Meteo: MAE ≈ 0.25 mm/day. |
| A9 | Fertilizer: Appendix 9 organic-manure adjustment is **not** applied. |
| A10 | Weather comes from Open-Meteo (grid ≈ 3–5 km from the field). |
| A11 | Crop calendar: panicle initiation is taken as harvest − 65 days (≈35 days reproductive + 30 days ripening). **Not checked against a source.** The urea split dates derived from it are marked `estimated`; FRG-2024 p.72 gives the splits by growth stage, not by day. |

## 8. Open items
| # | Item |
|---|---|
| O1 | Variety recommendation is implemented as a BRRI-data shortlist. Not done: cropping-pattern/rotation advice, AEZ/region filter, yield prediction, economic ranking. Ten older varieties have no season in the BRRI data and are never recommended. |
| O2 | Weather grid cell falls in a different AEZ than the field for BD-SYL-01 (Sunamganj) and BD-KHL-01 (Dumuria) – irrelevant for fertilizer (uses the field point) but note it. BD-SYL-01 is 0.5 km from the AEZ 20/21 boundary (status `near_boundary`). |
| O3 | Ch.8 `pattern_sequence` column; AEZ 4/5/6/15/16/17 transcription check; BRRI source citations. |
| O4 | Organic double-counting question (does the printed dose already account for the listed organic manure?). |
| O5 | Printed anomalies kept as printed: AEZ 21 Boro N = 74, AEZ 11 N = 175. `HS+WB` meaning unconfirmed. |
| O6 | Gemini model names are defaults and unverified; live Gemini, live Open-Meteo (blocked in the build sandbox) and the Docker build were **not tested** in the build environment. |
| O7 | DECIDED: app first, research afterwards; primary user = farmer; language = Bangla. Research claim to be tested: over the past 11 years (2015-2025) farmers could hypothetically have used the app's irrigation advice to get better results - replayed from stored weather (`WEATHER_SOURCE=stored`). Still open for the research: the comparison baseline (farmer practice is unknown; continuous flooding / fixed-interval are model baselines, so water savings are simulated, not measured). Bangla replies to be checked with the real Gemini key. |
| O8 | Suitability labels in `variety_location_suitability` have no generator script in the repo; the variety engine deliberately does not use them. |
| O9 | Percolation: read the full texts of Singha 2014, Rahman 2023 (resolve 4.73 vs 6.41), Bhuiyan & Islam 1991; find Bangladesh values for silty clay, heavy clay and clay loam; confirm FAO TM3/TM4 values and the Suriadi value against the documents. `loam` and `sandy` evidence exists but they are not backend soil types (no drainable-porosity source). |
| O10 | BRRI dhan29 (and 1 Boro row) has no transplanting window in the BRRI data; BRRI's window text is Bangla and parsed by `domain/variety.py` (all 40 distinct strings in the data parse; tests assert it). |
| O11 | FIXED in 0.4.1: irrigation replay treated unlogged days as 0 mm with no floor on S, giving impossible advice (876.5 mm for a 100 mm bund). Now a past day that reached the trigger with nothing logged makes the state unknown until a tube reading; the API returns 422 asking for the reading or the irrigation log. |

## 9. Run
```
cp .env.example .env            # set GOOGLE_API_KEY, JWT_SECRET
docker compose up --build       # postgres on :5433, API on :8000 (runs migrate + seed, ingests the KB)
# or locally:
docker compose up -d db && uv sync && uv run agri-db setup --demo && uv run agri-kb ingest && uv run uvicorn agri.api.app:app --reload
uv run pytest                   # needs Postgres; uses database agri_test (wiped!)
```

## 10. Changelog
* **0.5.0** – Crop calendar for the active cycle: basal fertilizer, urea splits, stop-irrigation date and harvest (`domain/calendar.py`, `services/calendar.py`, `GET /lands/{id}/calendar`, agent tool `get_crop_calendar`), a Calendar tab on web and Android, and Android local reminders (07:00, off by default). Estimated dates are labelled (assumption A11).
* **0.4.11** – Data wording: the FRG-2024 limitation L08 (Chapter 8 transcription) now reads "Rows were typed from the page images"; same text in the limitations table, its build script, docs/frg/LIMITATIONS.md, the knowledge base and the retrieval label pool. The database seed and the knowledge base pick it up on the next start (checksums change). No behaviour change.
* **0.4.10** – Irrigation: a tube reading dated the asked day now decides that day's advice (pipe at or past the trigger: irrigate to the target from the reading; above it: no irrigation). Before, the day was computed from the replayed start state, which after weeks without records was far below anything real, and the reading also switched off the safety limit (AWS 2026-10-23: 175 mm advised after a same-day reading). The limit is now skipped only for amounts computed from a reading. A reading still sets the end-of-day state for the following days. Web and mobile show soil names in Bangla in Bangla mode. 93 tests.
* **0.4.9** – Irrigation: when the latest tube reading (yesterday's) is still above the irrigation trigger, today's advice is 'do not irrigate yet, read the pipe again', even if today's losses would take the field past the trigger by evening (BRRI: irrigate when the pipe shows 15 cm; the old look-ahead said 'irrigate now' with the pipe at 12 cm in 4 farmer-question answers). Readings at or past the trigger still irrigate to the target. Without a reading the model look-ahead is unchanged, so the simulations are unaffected. Bangla in web/mobile. 92 tests.
* **0.4.8** – Irrigation: an irrigation already logged for the asked day is counted before advising; the advice is what is still needed to reach the phase target (none if the log lifted the field above the trigger), the tube line is the level after both, and a warning says how much was logged (dhan2 2026-10-23: 62 mm advised while the tube line already counted a 30 mm log). Bangla in web/mobile. 91 tests.
* **0.4.7** – Irrigation: no irrigation in the last 15 days before a Boro harvest (14 days otherwise), BRRI AWD factsheet p.7.6; harvest = the crop's expected harvest date, else seeding + BRRI duration. A dry field then is expected, so it is neither irrigated nor reported as 'unknown'; a warning names the stop date (Bangla in web/mobile). Docs and the protocol source text no longer describe the old 0 mm flowering trigger. 90 tests.
* **0.4.6** – Organic manure logs: when N/P/K are left empty for a manure listed in FRG-2024 Appendix 6 (p.214, nutrient supplied per tonne after mineralization), the backend fills them from that table; values the farmer enters still win. Web and mobile pre-fill N/P/K as the manure and amount are typed (editable) and suggest only Appendix 6 manures for organic logs; chemical and organic suggestion lists are separate. 'Still needed' therefore counts manure by what it supplies. 89 tests.
* **0.4.5** – Fertilizer: each dose now carries what is still needed after the nutrients logged for this crop (guide season dose minus applied, never below 0; per ha and as product kg for the land) and `enough_applied` when the dose is reached. Nutrients the logs do not record (B, Mg) are marked `applied_tracked: false`. Logged organic manure counts fully (Appendix 9 adjustment not applied). The chat tool output and prompt use the same figures; web and mobile show 'still needed' / 'enough already applied'. 88 tests.
* **0.4.4** – Irrigation: a transplanted crop without a transplanting date gets a 422 asking for the date (the seedbed was replayed as the field: no establishment ponding, 102 mm advised on day 3 after seeding). Web and mobile show the engine's irrigation errors and warnings in Bangla in Bangla mode (pattern-matched, numbers and dates localised), English in English mode. 87 tests.
* **0.4.3** – Irrigation forecasts: advice for a later day assumes the farmer follows the advice on the days before it (today and later cannot be logged yet); a warning names each assumed irrigation, and forecast days are never stored. Past unlogged trigger days still make the state unknown. Sanity limit: an amount larger than one irrigation can be (target − trigger + one day's loss) is refused with a request for a tube reading, unless the low state was measured. 86 tests.
* **0.4.2** – Knowledge base records which embedding built it (`hash` or `gemini:<model>`). Search refuses a collection built with another embedding (vectors are not comparable) and `agri-kb ensure` re-ingests it; the Docker entrypoint now runs `ensure` instead of ingesting only an empty collection - an old hash index in the `chroma` volume was otherwise kept after switching to Gemini. `agri-kb stats` shows `built_with` / `usable`. Weather fix: the Open-Meteo forecast API keeps only ~63 past days, so a season that started 63-80 days ago got missing days (422 'weather missing', seen on the demo farm); missing days are now filled from the archive API (and vice versa). Docker build checked with uv 0.8 against the updated lock file; full stack (db, api, web) smoke-tested. `.gitattributes` keeps `*.sh` LF. 67 tests.
* **0.4.1** – Chat and irrigation fixes. Irrigation (O11): an unlogged trigger day makes the water state unknown -> 422 asking for a tube reading or the irrigation log, instead of replaying it as no irrigation. Agent: fertilizer output names `product_kg_for_this_land`, `product_kg_per_ha`, `nutrient_kg_*` explicitly (Bangla replies had given per-hectare urea as the amount for the land); prompt rules against attaching FRG pages to irrigation and against showing code or parameter names. Chat history now stores tool outputs in full (was cut at 8000 chars, below what the model saw). 65 tests.
* **0.4.0** – Agent fixes: the model is told each turn whether a land is selected and to reply in
  the language of the farmer's latest message;
  fertilizer tool output is compacted (no number changed) and the limit raised to 20 000 chars - multi-option answers had been cut at
  6 000 chars and the model filled in the missing doses; a truncated output now tells the model not to state missing values.
  Recommended `EMBEDDING_PROVIDER=gemini` (hash retrieval is much weaker). pyproject version aligned. 64 tests.
* **0.3.0** – Reproducible research mode: `WEATHER_SOURCE=stored` reads the 2015-2025 daily data from `weather_daily` (nearest seeded location within
  `STORED_WEATHER_MAX_KM`, default 10 km; otherwise refused); the app default stays live Open-Meteo. Fix: the `percolation` evidence block contained
  Decimals and made irrigation advice fail on soils with a sourced typical value (0.2.0 bug, found by the new replay test). 61 tests.
* **0.2.0** – Rice variety recommendation (`domain/variety.py`, `services/variety.py`, `POST /lands/{id}/advice/variety`, agent tool `get_variety_advice`,
  advice kind `variety`, migration 0006). Sourced percolation per soil: migration 0007 (`percolation_evidence`, soil_types typical/status/note), new
  `percolation_evidence.csv` and rewritten `soil_types.csv` (heavy clay 2–4 unset typical, clay loam 14.8–20.8, silt loam 1/4.18/8.5, sandy loam 10.1, silty clay none);
  the old midpoint-of-range rule and the unsourced heavy-clay 2–3 are removed; `percolation_scenario` low|typical|high on irrigation advice; response now
  carries a `percolation` block; `/reference/percolation-evidence`; AWD protocol source text updated; water observations no longer require a percolation rate.
  Behaviour change: heavy clay without a land value now needs a scenario. 12 new tests (58 total).
* **0.1.0** – First backend: repo reorganised (data/, docs/, scripts/); raw-SQL migrations 0001-0005 and idempotent seeds; domain engines
  (ET₀, Kc, AWD water balance, fertilizer); FastAPI with auth, lands, crop cycles, irrigation/fertilizer history, advice; Chroma knowledge
  base; LangGraph + Gemini agent with six tools; Docker/compose (Postgres on 5433).
