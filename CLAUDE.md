# CLAUDE.md

Instructions for AI agents working on the course project for "Проектиране и интегриране на софтуерни системи" (ПИСС), ФМИ, СУ.

## Project

**Title:** „Цифров двойник на мрежата за доставки с дронове в София“ (subtitle mentions DroneDash).

The project reuses the team's DroneDash idea (drone delivery platform, pilot in Sofia) from the course "Управление на проекти" (`~/FMI/UPR`, see its `AGENTS.md` and HW1–HW3) and "Проектиране на човеко-машинен интерфейс" (`~/FMI/UPR/docs.md`, strip base64 images before reading). Here it is reframed as an **urban digital twin**. Use the older material only as reference; do not copy it.

- **Physical asset:** the DroneDash delivery network over the whole of Sofia: hubs, lockers, drones, flight paths, plus buildings, no-fly zones and weather as context.
- **Primary user:** DroneDash network planner/moderator. Secondary: Столична община (receives noise and coverage reports).
- **Decisions supported:** (1) where to place hubs and lockers; (2) how many drones each hub needs; (3) when to stop flights because of wind or rain. Routing around no-fly zones is automatic, not a user decision.
- **KPIs:**
  - average delivery time, with a car courier on real OSM roads as the baseline;
  - % of residents reachable within 15 min;
  - % of orders delivered (vs rejected for range, weather or no-fly zones);
  - flights cancelled because of weather;
  - flight minutes over residential buildings (noise proxy);
  - car-km and CO₂ saved.
- **What-if parameters:** drones per hub; hub and locker placement (add, move or remove on the map); wind and rain limits; demand level (normal, peak, night); replay of a historical day using real Open-Meteo weather. Drone characteristics (speed, range, payload) stay fixed at typical delivery-drone values. Each scenario is compared against the baseline.
- **Recommendations:** rule-based over the KPIs (e.g. "hub X wait > 10 min → +1 drone, expected 6 min"; "wind above the limit for the next 3 h → stop flights") plus a simple greedy optimiser for locker placement (most newly covered residents). Every recommendation states which KPI it improves, by how much and which constraint it respects. No ML.
- **"Live" twin:** real weather refreshed every 15 min. The simulated fleet flies continuously in real time and posts telemetry to SensorThings. What-if runs are separate and sped up (a whole day in seconds).
- **Orders (simulated):**
  - demand is generated from the population grid × a time-of-day profile;
  - pickup at an OSM pharmacy or restaurant;
  - delivery to the nearest locker.

## Data sources (verified 06.12.2026)

| Source | What | Access / gotchas |
|---|---|---|
| OpenStreetMap (Overpass) | buildings, roads, pharmacies (~558 in Sofia), restaurants | ODbL. The official pharmacy register (ИАЛ, bda.bg) can't be fetched by scripts, so OSM completeness can't be checked; name this as a limitation. |
| Open-Meteo | live forecast + historical weather (ERA5 archive) | No API key; free for non-commercial use; CC BY 4.0, attribution required. |
| ГД ГВА UAS geozones (ED-269) | no-fly zones, incl. Sofia airport (LBSF) and embassy zones | Official WFS layer `caa-uas:VGeoCAAZonesPublic` on uas.caa.bg GeoServer (working endpoint path not yet confirmed). ZIP on caa.bg. Mirror: github.com/MartinovEm/drone-zones-bg (`data/bgr_zones_current.json`, refreshed every 6 h). No stated licence. Data errors exist (zone 0000502 has lat/lon swapped; 0001133 lies outside BG), useful for the data-quality section. Temporary activations are on BULATSA B-FLIP, not in the file. |
| Eurostat Census 2021 1 km grid | population distribution | GPKG/CSV, EPSG:3035, field `TOT_P_2021`. Alternative: GHSL GHS-POP 100 m (CC BY 4.0). |

## OGC standards and stack

- **OGC API – Features** (pygeoapi): hubs, lockers, no-fly zones, pharmacies.
- **SensorThings API** (FROST-Server): drone telemetry and weather observations.
- **WFS** (as a client): ГД ГВА geozones.
- Stack: Python/FastAPI (backend + simulation), PostgreSQL/PostGIS, pygeoapi, FROST, React + MapLibre, Docker Compose.

## Team and work split

The team is the same as in UPR. Put names and faculty numbers at the top of every submission:
- Петър Добрев – 8MI0600344
- Александър Мандев – 5MI0600297
- Денис Каим – 3MI0600294
- Кристиян Димов – 5MI0600358

One component per person, as submitted in HW2 (final):
- (a) data ingestion, PostGIS and OGC services: **Петър Добрев**;
- (b) simulation engine and KPI calculation: **Александър Мандев**;
- (c) what-if API and recommendations: **Денис Каим**;
- (d) frontend (map, dashboard, scenario comparison): **Кристиян Димов**.

Every member must present their own part and understand the whole architecture.

## Deliverables and deadlines

| Deadline | Deliverable | Our name |
|---|---|---|
| 03.12.2026 | D1 wiki entry (team + topic) | assumed done under a provisional name; use the new title from now on |
| 10.12.2026 | D2 project scope, 1–2 pages: problem, objectives, requirements, KPIs, baseline | HW1 |
| 17.12.2026 | D3 implementation plan, 2–4 pages: architecture, technologies, plan | HW2 |
| 24.01.2027 | D4.1 source code, D4.2 technical documentation (12–16 pages), D4.3 presentation + live demo | final |

- Language: **Bulgarian**.
- One file per team, PDF. Name it with all faculty numbers, e.g. `HW1_8MI0600344_5MI0600297_3MI0600294_5MI0600358.pdf`.
- Assignment brief: `reference/project_requirements_from_lecturer.md` (7 required components, at least one OGC standard and three data sources, individual contributions, evaluation criteria). Follow it for every deliverable.

## Writing style

These rules carry over from UPR (`~/FMI/UPR/AGENTS.md`):
- The text must sound human-written, semi-formal, like a strong student team. Not consultant-style, not chatty.
- Use about 8 recognisable sources, each backing one simple fact. Only verified facts; no invented statistics. Keep expert jargon low: the team must defend every claim.
- Keep the length close to what the assignment asks for.
- **Difference from UPR:** concrete KPIs, target values, baselines and technical numbers are **required** here.

## Repo layout

- `HW1_<fns>.md`, `HW2_<fns>.md`: deliverable sources; the `.pdf` next to each is the built, submitted file.
- `figures/`: SVG diagrams embedded in the deliverables.
- `reference/`: course material (below).
- `build.py`: Markdown → PDF (see Process).
- `AGENTS.md` is a symlink to this file, for agents that read `AGENTS.md`.
- `docker-compose.yml`, `backend/`, `frontend/`, `services/`: the implementation (D4.1, see below). How to run it is in `README.md`.

## Implementation (D4.1)

Built on branch `implementation` (06.12.2026) to follow HW2: same 5 layers, services and OGC standards. Code and UI text are in Bulgarian where users see them; identifiers and comments are in English.

- **Code map** (Python paths are under `backend/dronedash/`):
  - `common/`: config and constants (`config.py`), DB access, schema (`schema.sql`), CRS helpers, FROST client.
  - `ingest/`: one module per source plus data-quality checks and the scheduler (`__main__.py`).
  - `network/seed.py`: baseline network (weighted k-median hubs, greedy lockers) and the example scenarios.
  - `sim/`: `model.py` (SimPy day model), `routing.py` (geozone avoidance), `car.py` (courier on the OSM road graph), `demand.py`, `kpi.py` (К1–К6), `runner.py`, `live.py` (real-time twin), `service.py`.
  - `scenarios/`: the FastAPI scenario service. `recommendations.py` holds the rules: R1 stop flights, R2 add drone, R3 add locker, R4 wind limit. `optimizer.py` is the greedy locker placement.
  - `frontend/src/`: `api/` (types and REST client), `pages/` (one folder per page), `map/`, `lib/` (formatting, labels).
- **Commands:**
  - `cd backend && .venv/bin/python -m pytest` (no DB needed) and `uvx ruff check .`
  - `cd frontend && npm run build && npm run lint`
  - Full stack: `docker compose up -d --build`
- After changing anything that affects simulation results, bump `MODEL_VERSION` in `sim/runner.py`. Stored results are then re-run on the next sim start.
- OSM data (including the road graph) is loaded on the first start from the committed snapshot `ingest/osm_snapshot/`, because public Overpass servers are often overloaded. Overpass refreshes it once it is older than 30 days. Regenerate the snapshot with `python -m dronedash.ingest.snapshot` (see README).
- **Calibration** (needed in D4.2; these are our assumptions, not sourced facts):
  - Demand is 400 orders/day normal, 500 peak, 200 night, sized to the 15-drone fleet.
  - Car courier = 8 min approach + 3 min pickup + drive on OSM roads × congestion (1.5 peak, 1.25 day, 1.0 night) + 4 min handover.
  - Drone: 15 m/s, 20 km range with 20% reserve, 40 min full charge.
  - Weather limit applies to gusts, not mean wind (Sofia's mean wind is rarely high).
  - Restaurants are picked within 4 km of the customer.
- **Baseline results** (model v4, OSM snapshot of 06.12.2026, WFS geozones of the same day; runs are deterministic):
  - К1: drone 16.3 vs car 20.2 min = 19.5% faster. This is below the HW1 target of ≥30%. With 4 drones per hub it reaches 30.1%; with no waiting at hubs the maximum is ~38%. Present it as a finding.
  - К2 70.1%; К3 91.6% (23 orders rejected because of geozones); К4 6.5% (recommended limit 9.5 m/s); К5 3.4 min per delivery; К6 92% of car-km (709 km), 131 kg CO<sub>2</sub>.
  - At peak demand К1 is −16%. With 4 drones per hub it is +26.5%. On the windy day (10.04.2025) К3 is 29.1%.
  - Changes to the geozones (live WFS) shift К3 and К1.
- **Known limitations:**
  - К2 uses whole-day average hub waits, so it collapses at peak demand.
  - On the windy day К2 rises slightly because waits drop when few flights happen.
  - FROST writes are unauthenticated.
  - The demo of R1 on a calm day needs the live gust limit lowered below the forecast.

## Reference files in this repo

All in `reference/`. Each PDF has a Markdown version next to it; read the `.md`, and open the PDF only to check formatting or images.

- `project_requirements_from_lecturer.md`: the official course brief (see Deliverables). Its suggested data sources are Sofiaplan, urbandata.sofia.bg, NSI, Open-Meteo, Copernicus, OSM and ExEA air quality; we use OSM and Open-Meteo from that list.
- `Urban_Digital_Twin_Software_Recommendations.md`: course handout listing recommended open-source tools per layer, with links and example stacks (e.g. SimPy, OSMnx, OR-Tools, FROST, GeoServer, MapLibre). pygeoapi is **not** in it. Use it to justify technology choices.
- `Example_Project_Last_Year_BookMarks_Manager.md`: last year's *final* documentation (not a digital twin, 27 pages). It is useful only for the structure of the final doc (Цел, Резюме, Функционални изисквания, UI, Архитектура, БД, Технологии, Стартиране, Тестване, Разпределение на работата, Речник). It does not show the HW formats. Its screenshots are replaced by placeholders.

## Homework status

- HW1 = D2, "Обхват на проекта" (problem, objectives, functional and non-functional requirements). Written in `HW1_….md` and reviewed by a proofreading agent; fixes applied 06.12.2026. It is 3 pages at 11pt (~2.4 pages of body text plus sources); D2 asks for 1–2. Date on it is 09.12.2026. Reuse its numbering in HW2 and the final doc: КПИ К1–К6, ФИ1–ФИ10 (ФИ2 = digital representation: entities, relations, states), НФИ1–НФИ7, sources [1]–[9].
- Decisions made in HW1:
  - Baseline scenario: 5 hubs, 30 lockers, 3 drones per hub, wind limit 10 m/s, normal demand, typical weekday. The comparison is a car courier on OSM roads.
  - KPI targets: К1 ≥30% faster than a car; К2 +15 percentage points; К3 ≥90%; К4: the recommended limit gives <10% cancelled flights over 2025 historical weather; К5 no increase; К6 ≥80% of car-km for in-range orders, with CO2 from the EEA new-van average.
  - Flights are stopped citywide ("when"), not per district.
  - Hub and locker positions are hypothetical, not real data. Wording: „Без подходящ инструмент…“, not „Днес…“, because DroneDash isn't a real operator.
  - Terminology: „хъб“ (not база), „геозони“ (not забранени зони), „метеорологични условия“ (not „време“, which is ambiguous).
- HW1 is final and submitted. Don't change its content.
- HW2 = D3, "План за реализация" (architecture, technologies, implementation plan). Final and submitted for review; don't change its content. Written in `HW2_….md` with the diagram in `figures/architecture.svg`. 4 pages; date on it is 16.12.2026. It contains only HW2 content and refers to HW1 numbering.
  - Architecture: 5 layers. Ingestion (APScheduler) → PostGIS + FROST → simulator (SimPy), scenario service (FastAPI) and pygeoapi → React/MapLibre UI. OGC: WFS as a client, OGC API – Features, SensorThings.
  - Plan: 5 stages with milestones М1–М5 (17–27.12, 28.12–06.01, 07–12.01, 13–18.01, 19–24.01).
  - Reviewed by an agent and fixed (06.12.2026). The simulator computes К1–К6 and the car times; the scenario service compares and recommends. Historical Open-Meteo data for 2025 is loaded once and stored in FROST. Data is stored in EPSG:4326; distances are computed in UTM 34N (EPSG:32634).
  - Demo use cases: (1) wind forecast above the limit → recommendation to stop flights; (2) a locker the system proposes → К2 rises against the baseline.
  - Each person documents their component at the end of the stage in which they finish it.
  - Owners (see Team and work split): Петър = data and OGC, Александър = simulation and KPIs, Денис = scenarios and recommendations, Кристиян = frontend. Written in §3.1 and per stage in Таблица 3.
- Each homework is submitted as a separate PDF. The final documentation (D4.2) merges everything later.

## Process

- Setup once: `python3 -m venv .venv && .venv/bin/pip install -r requirements.txt`. Needs Google Chrome or Chromium (found automatically on macOS/Linux; otherwise set `CHROME=/path/to/chrome`) and Poppler for `pdffonts`/`pdftoppm` (`brew install poppler`).
- Build: `.venv/bin/python build.py HW1` → `HW1_<fns>.pdf` (Markdown → HTML in `build/` → headless Chrome, Times New Roman, 11pt, 1.8–2 cm margins). Check `pdffonts` (no NotoSans fallback: use `CO<sub>2</sub>`, not `CO₂`) and render pages with `pdftoppm` to inspect them. Don't commit a rebuilt PDF unless its Markdown changed.

- Missing info (e.g. assignment details): ask the user instead of guessing. List any assumptions in the final summary.
- Keep a backup before rewriting a deliverable, in `backup/` (git-ignored).
- Python-Markdown quirks (from UPR): use `<div markdown="1">` instead of pandoc `:::`, `<br>` instead of a trailing `\`, and `[url](url)` for URLs ending in `/`.
