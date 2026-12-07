# Цифров двойник на мрежата за доставки с дронове в София (DroneDash)

Course project for „Проектиране и интегриране на софтуерни системи“ (ФМИ, СУ), 2026/27.

Team: Петър Добрев (8MI0600344), Александър Мандев (5MI0600297), Денис Каим (3MI0600294), Кристиян Димов (5MI0600358).

## Layout

| Path | What |
|---|---|
| `HW1_<fns>.md` / `.pdf` | D2, project scope (submitted) |
| `HW2_<fns>.md` / `.pdf` | D3, implementation plan (submitted) |
| `docker-compose.yml`, `.env.example` | The whole digital twin as one Compose stack |
| `backend/` | Python 3.12 package `dronedash`: ingestion, simulator, scenario API, tests |
| `frontend/` | React + MapLibre UI (Vite, TypeScript), served by nginx |
| `services/` | Config for the database init scripts and pygeoapi |
| `figures/` | Diagrams used in the deliverables |
| `reference/` | Course brief, recommended tools handout, last year's example documentation, each as PDF + Markdown |
| `build.py` | Builds a deliverable PDF from its Markdown |
| `CLAUDE.md` (= `AGENTS.md`) | Project context and writing rules for AI agents; worth a read for humans too |

## Running the digital twin

Needs Docker with Compose v2 and about 4 GB of free RAM. Internet access is needed on the first start.

```sh
cp .env.example .env   # optional: change ports or passwords
docker compose up -d --build
docker compose logs -f ingest   # first start: downloads and loads all data
```

The first start takes about 3 minutes: about 30 s to build the images, then under 3 minutes to load the data and simulate the baseline and example scenarios. On a new machine Docker first downloads about 1 GB of base images. The OSM data (boundaries, pharmacies, restaurants, buildings, road graph) comes from a snapshot committed in `backend/dronedash/ingest/osm_snapshot/`, so the first start doesn't depend on the often overloaded public Overpass servers. The population grid, geozones and weather are downloaded. The other services wait for the data and then start on their own. Later starts reuse the stored data and take a few seconds.

The ingest refreshes the OSM data from Overpass once it is older than 30 days, and the Данни page shows its date. If a source is unavailable, the previous data stays in place, the source shows as "остарели" or "очаква се", and the ingest retries on its own.

| URL | What |
|---|---|
| http://localhost:8080 | The UI: live map, scenarios, comparison, recommendations, municipality report, data status |
| http://localhost:8080/api/docs | Scenario API (FastAPI, OpenAPI) |
| http://localhost:8080/ogc | OGC API – Features (pygeoapi): hubs, lockers, geozones, pharmacies, restaurants, population grid, districts |
| http://localhost:8080/FROST-Server/v1.1 | SensorThings API (FROST): drone telemetry, weather observations and forecast |

| Service | Role |
|---|---|
| `db` | PostgreSQL 16 + PostGIS: the `dronedash` database and FROST's `sensorthings` database |
| `ingest` | Loads OSM, roads, ГД ГВА geozones (WFS, with a mirror as fallback), Eurostat population and Open-Meteo weather; then refreshes them on a schedule (weather every 15 min) |
| `sim` | SimPy simulator: runs scenarios (a whole day in about a second) and the live twin, which flies the baseline network in real time and posts telemetry to FROST |
| `api` | Scenario service: scenarios, comparison with the baseline, rule-based recommendations, locker optimiser, municipality report |
| `pygeoapi`, `frost`, `web` | OGC services and the nginx front end that proxies everything on one port |

To start from scratch, run `docker compose down -v`. This deletes all data.

### Demo cases (HW2)

1. **Stop flights.** On „Наблюдение“, set the live gust limit below the forecast; on a calm day 1–2 m/s is enough. Then reload the page. The „Полети“ card shows a critical recommendation with the forecast window. „Спри полетите до …“ suspends the live twin; „Възобнови полетите“ resumes it. Set the limit back to 10 m/s afterwards.
2. **New locker.** On „Препоръки“, choose „Базов сценарий“. Each proposed locker states how many residents it adds to К2. „Създай сценарий и го стартирай“ creates and runs the scenario. „Сравнение“ then shows К2 against the baseline (e.g. 70.1 % → 70.9 %).

Three example scenarios are created on the first start: peak demand, peak demand with 4 drones per hub, and the windy day 10.04.2025.

## Development

```sh
cd backend
python3.12 -m venv .venv && .venv/bin/pip install -e '.[dev]'
.venv/bin/python -m pytest         # unit tests, no database needed
uvx ruff check .                   # lint (config in pyproject.toml)

cd ../frontend
npm ci && npm run build && npm run lint
DRONEDASH_BACKEND=http://localhost:8080 npm run dev   # dev server against the running stack
```

To run a backend service outside Docker, start the stack, stop that service (`docker compose stop sim`) and run it locally with `FROST_URL=http://localhost:8090/FROST-Server/v1.1` (the database defaults to `localhost:5433`), e.g. `.venv/bin/uvicorn dronedash.sim.service:app --port 8001`.

Model constants (drone, car courier, demand, limits) are in `backend/dronedash/common/config.py`. After changing anything that affects results, bump `MODEL_VERSION` in `backend/dronedash/sim/runner.py`; the simulator then re-runs every stored scenario on its next start.

To update the OSM snapshot, let the ingest load fresh data from Overpass (the Данни page shows the date), then run `.venv/bin/python -m dronedash.ingest.snapshot` from `backend/` with the stack running, and commit `backend/dronedash/ingest/osm_snapshot/`.

## Data sources

OpenStreetMap (ODbL), Open-Meteo (CC BY 4.0), ГД ГВА UAS geozones (official WFS, mirror [MartinovEm/drone-zones-bg](https://github.com/MartinovEm/drone-zones-bg)), Eurostat Census 2021 1 km grid. The OSM snapshot in `backend/dronedash/ingest/osm_snapshot/` is © OpenStreetMap contributors, available under the ODbL. Licences, refresh times and data-quality issues are listed on the „Данни“ page.

## Building a PDF

Needs Python 3 and Google Chrome or Chromium.

```sh
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python build.py HW2
```

If Chrome isn't found, set `CHROME=/path/to/chrome`. To check fonts and page layout, install Poppler (`brew install poppler`) and use `pdffonts` / `pdftoppm`.
