# DroneDash · Frontend

Web interface of the digital twin (Vite + React 18 + TypeScript, MapLibre GL, Apache ECharts).

## Development

```bash
npm install
npm run dev        # http://localhost:5173
```

The dev server proxies `/api`, `/ogc` and `/FROST-Server` to the nginx container of
`docker compose up` (`http://localhost:8080`). Use `DRONEDASH_BACKEND` to point at another
host, e.g. `DRONEDASH_BACKEND=http://localhost:9000 npm run dev`.

Without a backend the UI still loads and shows error states instead of data.

## Build and checks

```bash
npm run build      # tsc -b && vite build → dist/
npm run lint       # oxlint
npm run preview    # serves dist/ with the same proxy
```

## Docker

`Dockerfile` builds the app and serves it with nginx on port 80 (service `web` in
`docker-compose.yml`). `nginx.conf` serves the SPA and proxies:

| Path | Upstream |
|---|---|
| `/api/` | `http://api:8000` (prefix kept) |
| `/ogc/` | `http://pygeoapi:80/` (prefix stripped) |
| `/FROST-Server/` | `http://frost:8080/FROST-Server/` |

Basemap: OpenFreeMap (Positron style), © OpenStreetMap contributors.
