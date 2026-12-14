# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Overview

BlueCity Viz is a geospatial urban analytics platform with three main components:
- **Frontend**: Vue 3 + MapLibre SPA for interactive map visualization
- **Backend**: FastAPI service for traffic network analysis (graph routing, CO₂ estimation, betweenness centrality)
- **Processing**: Python/Jupyter tools for converting raw datasets into PMTiles

## Commands

### Root (from repo root)
```bash
make install        # Install all dependencies (frontend pnpm + backend/processing uv sync)
make dev            # Start both backend (port 8000) and frontend (port 5173) concurrently
make dev-frontend   # Frontend only
make dev-backend    # Backend only
make build          # Production build (type-check + vite build)
```

### Frontend (from `frontend/`)
```bash
pnpm run lint       # ESLint with auto-fix
pnpm run format     # Prettier
pnpm run type-check # vue-tsc --noEmit
pnpm run test:unit  # Vitest
pnpm run schema     # Regenerate frontend/schema/parameters.schema.json from TypeScript types
```

### Backend (from `backend/`)
```bash
ENVIRONMENT=development uv run python -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload  # dev server
uv run pytest                      # unit tests (synthetic graph, no data needed)
uv run ruff check --no-fix app tests scripts   # lint
uv run ruff format app tests scripts           # format
uv run python scripts/test_with_data.py        # manual check against a running server
```

## Architecture

### Frontend (`frontend/src/`)

**Stores (Pinia)** are the central state hub:
- `stores/scenario.ts` — the modified graph, shared by every tool. One entry per
  street (`{lo}-{hi}`) with an action (`remove | 50 | 30 | 10`) and a direction
  (`both | fwd | bwd`). `wire` is the backend format, `hash` says when a result
  went stale.
- `stores/trafficAnalysis.ts` — OD pair routing results, the Model state (the
  chosen model on the untouched network, the left side of every comparison),
  the per street totals and all D3 color scales for the 6 visualization modes
  (frequency, delta, CO₂, CO₂-delta, betweenness, betweenness-delta)
- `stores/cvrp.ts` — the waste collection solver, its result and the viridis
  load scale
- `stores/layers.ts`, `stores/apiKey.ts`, `stores/theme.ts` — map layer visibility, API key, theme

**Composables** encapsulate map logic:
- `composables/useGraphOverlay.ts` — mounts the graph overlay on the map, owns
  the pointer (hover, click, shift-click, Esc), fits the camera on streets
  (`focus`) and writes the result and the routes through `feature-state`
- `composables/useMapView.ts` — what the map draws (`shown`), the open step of
  the dock (`step`), whether the graph can be edited (`editable`) and whether
  the pointer can at least read a street (`inspectable`), derived from the
  active tool, its phase (`stores/storyline.ts`) and `mapMode`
- `composables/useModelPreview.ts` — loads the Model state again when an
  option of the Model step moves
- `composables/useResultStates.ts` — joins the per edge numbers to the streets
  and sums the two directions
- `composables/useMapLogic.ts`, `useMapEvents.ts` — MapLibre map setup and event handling

**Services** (`services/trafficAnalysis.ts`) — thin HTTP client wrapping `fetch` calls to the backend `/api/v1/routes/*` endpoints.

**Config** (`config/`) — layer definitions for different SP0x sustainability indicator datasets (SP2 mobility, SP3 nature, SP4 waste, SP6 materials, etc.) served as PMTiles from S3.

**Design system** — the UI follows the "Workbench" design (EPFL design system,
Architecture sub-brand): Suisse Int'l, 1px hairlines, square corners, no shadow,
mono micro-labels, Blue City blue `#0500E1` as the only accent, red only for
delete. `assets/tokens.css` holds the `--bc-*` tokens plus the shared classes
(`.bc-micro`, `.bc-row`, `.bc-check`, `.bc-btn`, `.bc-seg`) and the dark block,
applied through `data-theme="dark"` on `<html>`. `plugins/vuetify.ts` re-themes
the few Vuetify components still used (`workbench` / `workbench-dark`). Build new
UI from `components/ui/` (`BcIcon`, `BcRow`, `BcSeg`, `BcSlider`, `BcDialogCard`),
not from raw `v-card` / `v-checkbox`.

**Layout**: one page, 360px sidebar on the left, map full-bleed, 340px analysis
dock on the right when a tool is open. There is no app bar and no drawer.

**Components** worth knowing:
- `views/HomeView.vue` — the shell: sidebar (header + four sections) and the map stage
- `components/sidebar/` — `InvestigationSection` (project tree, rename, share, delete),
  `DatasetsSection`, `LayersSection`, `ToolsSection` (one row per tool, a click
  opens the dock on it)
- `components/panels/VisualizationsPanel.vue` — the map stage; mounts the map, the
  graph overlay and the dock
- `components/dock/` — `ScenarioDock.vue` (the area plus the picked tool) with
  `RoutingTab.vue` and `CvrpTab.vue`, each a storyline of `StoryStep`s
- `components/map/` — `GraphOverlay.vue` and its chrome: `EdgeHoverCard`,
  `EdgePopover`, `EditChip`, `ModeToggle`, `RouteHoverCard`
- `MapLibreMap.vue` — the map canvas
- `LegendMap.vue`, `ImpactStatistics.vue` — result display
- `components/dialogs/` — add sources, share, delete

**The map overlay** (`utils/bluecityGraph.ts`, `utils/graphSource.ts`) draws
everything on one GeoJSON source of directed edges, `bc-edges`, plus small
sources for the badges and the CVRP routes. The vocabulary (Bertin):
- the graph is one grey hairline; from z14.5 a two-way street splits into two
  parallel hairlines, one per directed edge
- data is colour and width, on the centreline, both directions summed
- a modification is ink and shape, never colour: a closed edge is ink cut by
  paper dashes, a speed limit is ink with direction arrows, and a 22px square
  badge sits at the middle of the street
- the accent blue is only the pointer: hover and selection
The dock says what the map draws, there is no toggle on the map. Each tool is a
storyline of three steps, Model, Scenario and Results, and only one is open:
the map shows the model, the ink scenario, or the tool's result. For routing,
the Model step draws the routing of the chosen options on the untouched
network (the Model state), and it redraws when an option moves. Every result
is compared with that state, so a scenario that changes nothing shows no
change. CVRP has no Model state, its Model step shows the base network. A
folded step keeps a one line summary and its head opens it ("Edit" on Model
goes back to the options and drops the result). The phase of each tool
(`init` or `simulation`) is saved in localStorage; the graph is read only in
`init`, the pointer only hovers there (the card, no click).
`composables/useMapView.ts` is the one place that answers "what is on the
map". Only the tool you are on ever draws.
Colours and highlights ride `feature-state`, so switching never touches the
6 MB source.

**Basemap**: `utils/epflBasemap.ts` builds the EPFL "Substrat" style
(OpenFreeMap vector tiles, canvas textures): flat tints, no road line at all,
labels at 50 % ink. The graph overlay owns every line on the map.
`stores/theme.ts` offers `substrat`, `substrat-dark`, `style/light.json` and
`style/none.json`; `isDark` drives both the UI theme and the map ink. The UI
follows the basemap.

### Backend (`backend/app/`)

Every routing request runs on an **area**: a circle or a set of communes cut
from the Swiss road graph store (`data/swiss_graph`, parquet tiles). At
startup the backend builds the default area, a 6 km circle on Lausanne
(`default_area_*` in `config.py`), and pins it. A request with no `area_id`
runs on it. The frontend asks for it like any picked area.

The Lausanne GraphML (`data/lausanne.graphml`) is still loaded, but only for
the waste tool (CVRP) and the habitat layer. `AreaInfo.cvrp` says if the waste
tool runs on an area: at least half of its nodes are in that graph.

**Service layer**, one file per step of the model. `docs/routing-model.md` is
the reference: the formulas, what each number means and what the model does
not do. Read it before changing anything here.
- `services/graph_mirror.py` — the network as igraph plus one numpy array per quantity, built once
- `services/sampling/` — the demand: `node_pool.py` (which junctions, and their weights), `od_sampler.py` (the draw), `config.py` (the calibration)
- `services/routing_engine.py` — igraph one-to-many Dijkstra, routes as flat arrays
- `services/bpr.py` — the congestion model (speed form of the BPR curve)
- `services/betweenness.py` — sampled edge betweenness, normalised to veh/day
- `services/co2_calculator.py` — grade-aware CO₂/km model
- `services/modifications.py` — a scenario, as per-request weight arrays
- `services/recalculate.py` — one scenario run, end to end, and the three assignment models
- `services/impact.py` — the signed comparison between the two runs

The rule behind all of it: both sides of a comparison are built the same way.
Routes are chosen on congested travel times, distances and durations are
reported free flow, and the trips are the same ones, so a scenario that
changes nothing changes no number. Each mode has the baseline that matches it
(the equilibrium model gets its own MSA run on the untouched network).
- `services/usage_rows.py` — the per-street rows the API returns
- `services/area_graph.py` — one area: its OD samples, baselines and caches
- `services/area_builder.py` — cuts an area out of the store and builds it
- `services/graph_service.py` — the default area, the NetworkX graph (CVRP only) and the area registry

**Key API endpoints**:
- `POST /api/v1/areas` — build an area (the default one answers at once), `GET /api/v1/areas/{id}/edges` — its streets
- `GET /api/v1/routes/graph-info` — node, edge and OD pair counts of an area
- `GET /api/v1/routes/baseline` — the Model state: the chosen model (free flow, or the
  equilibrium with `use_congestion` and `congestion_iterations`) on the
  untouched network, one ETag per model
- `POST /api/v1/routes/recalculate` — apply edge modifications (remove/speed-limit) and re-route all OD pairs, returning per-edge usage stats with delta, CO₂/km, and betweenness centrality

**Area endpoints** (`/api/v1/areas/`): `POST ""` builds an area in two phases
and answers after the first one (the streets and the betweenness) with
`ready: false`. The trips are drawn and routed in the background. `GET /{id}`
says when it is `ready`, `GET /{id}/betweenness` gives the per street
betweenness meanwhile, and `/recalculate` or `/baseline` on an area that is
not ready answer 409 `area_not_ready`.

### Data Flow for Traffic Analysis

0. In the Model step, `useModelPreview` loads the Model state (`GET /baseline`)
   for the chosen options and the map draws it
1. User clicks a street on the map (no mode to turn on first, ⇧-click picks one
   lane) → the popover writes `{action, dir}` to the `scenario` store
2. User triggers recalculate → `RoutingTab` calls backend `POST /recalculate` with `scenario.wire`,
   and takes the Model state from the store cache as the left side
3. Backend applies modifications (elastic demand first draws the destinations again), re-routes with igraph Dijkstra (optionally with BPR congestion), computes CO₂ and BC
4. Response `EdgeUsageStats[]` is stored in `trafficAnalysis` store → D3 color scales are recomputed
5. `useGraphOverlay` reacts to store changes and writes the colours as feature-state

### Processing (`processing/`)

Python notebooks and scripts using GeoPandas/uv for converting raw datasets (shapefiles, CSV) into PMTiles for S3 hosting. Managed with `uv sync` and run via Jupyter (`make notebook` from root).

## Configuration

Backend settings are in `backend/app/config.py` (pydantic-settings, reads `.env`):
- `GRAPH_PATH` — the Lausanne GraphML, for the waste tool only (default: `data/lausanne.graphml`)
- `SWISS_GRAPH_DIR` — the Swiss road graph store every area is cut from (default: `data/swiss_graph`)
- `CORS_ORIGINS` — JSON list of allowed browser origins (default: the local dev ones)
- `ENVIRONMENT` — `production` (default) or `development`. In production the
  backend does not start without `API_KEY`, and `/docs` is off. The Makefiles
  set `development`.
- `API_KEY` — shared key checked on `/api/v1/*` via `X-API-Key`. Empty = no
  auth, in development only. It is the same key as the CDN, the user types one.
- `RATE_LIMIT_AREAS`, `RATE_LIMIT_RECALCULATE`, `RATE_LIMIT_BASELINE`,
  `RATE_LIMIT_CVRP_SOLVE` — calls per minute and per client IP (0 = no limit),
  see `app/rate_limit.py`. Behind a proxy, uvicorn needs `FORWARDED_ALLOW_IPS`
  to see the real IP.

An error the code does not expect goes to the handler in `main.py`, which logs
it and answers a plain 500. Don't send `str(e)` to the client.

The frontend always calls the backend on a relative `/api/v1/...` path. In dev,
`frontend/vite.config.ts` proxies `/api` to `127.0.0.1:$BACKEND_PORT`,
so each checkout talks to its own backend. Call it with `apiFetch`
(`services/http.ts`), which adds the key. A CDN url is built with `cdnUrl`
(`utils/cdnRequest.ts`).

## Dev servers and worktrees

One branch, one git worktree, one tmux session, one agent, managed by `wtx`
(`wtx.toml` at the repo root holds every setting). Worktrees live under
`.claude/worktrees/<branch>`. The session is `bluecity-viz/<branch>` and its
panes are `agent` (the left half), `backend`, `frontend` and `shell`. A human
runs `wtx go <branch>` to create or reach one, and `wtx done <branch>` to remove it.

- **Know where you are**: you are in a worktree exactly when `.env.worktree`
  exists at the repo root. Every pane exports it, so
  `echo $WT_BRANCH $BACKEND_PORT $FRONTEND_PORT` orients you instantly. In a
  shell without them, run `set -a; . .env.worktree; set +a` first.
- **Ports are per worktree** and live in `.env.worktree`. Never hardcode a
  port, read `BACKEND_PORT` and `FRONTEND_PORT` from the environment. The main
  checkout keeps 8000/5173.
- **The dev servers are already running** in their own panes. Do not start
  them again. Read `.wt-logs/backend.log` and `.wt-logs/frontend.log` to see
  what they are doing, the sandbox cannot reach the tmux socket.
- **Checking your work**: read-only `curl` to your own `localhost` /
  `127.0.0.1` ports is allowed (bare, `-s`, `-sS`, `-fsS`, `-i`, `-I`); write
  forms prompt. `wtx curl <backend|frontend> [path]` reaches a server without
  its port, with any method and no prompt (for example
  `wtx curl backend /api/v1/routes/recalculate -X POST ...`). Finish a frontend
  or backend change by printing its URL:
  `http://localhost:$FRONTEND_PORT/` or `http://127.0.0.1:$BACKEND_PORT/docs`.
- **Work on this branch only.** Never push `dev` or `main`, never force-push,
  never push a tag (a `v*` tag deploys). When the work is ready, say so and a
  human runs `wtx land <branch>` from the main checkout. A pre-push hook
  enforces this. If it refuses a push, that is the design, not a bug to work
  around.
- **Dev data is shared, not copied**: `frontend/public/geodata` is a symlink
  to the main checkout (gitignored, 160 MB of PMTiles). Read it, do not
  rewrite it in place.
- **`processing/`** is not installed in a worktree. Run `cd processing && uv sync`
  by hand if a task needs it.
- **Network**: read the web freely. Anything that writes outward
  (`curl -X POST`, `gh pr create`, and so on) or runs downloaded code
  (`curl … | sh`, `npx -y …`) prompts the user by design. Do not work around a
  prompt.

### Directories outside this repo

- `k8s` at `~/code/enack8s-app-config/epfl-bluecity/bluecity-viz`, access `pair`.

A `read` directory is yours to read as much as you like, with no prompt, and you
may never write in it. To change one, ask for a paired worktree instead: a human
runs `wtx go <branch> --with k8s`, and the change lands through that repo's own
pull request.

## Kubernetes Deployment

Kubernetes manifests are located in `dev/enack8s-app-config/epfl-bluecity/` (symlink to external repo).
Contains all YAML files for deployment configuration (Helm charts, K8s resources, etc.).

## Commit Convention

Follows [Conventional Commits](https://conventionalcommits.org/) (`feat:`, `fix:`, `chore:`, etc.) — enforced via `commitlint.config.js`.
