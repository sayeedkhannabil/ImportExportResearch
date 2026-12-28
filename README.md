# Northline · Canada Economic Intelligence

A local research terminal for Canadian goods trade, household spending and business research. It starts in Manitoba, uses CAD and requires no paid API key. The first import needs Statistics Canada access. The application can then run from disk.

## Start with Docker Desktop

Run these commands in the repository root. Docker Compose builds both applications and creates a local PostgreSQL volume. The API runs migrations and imports all tables on first launch. Allow several GB of free disk for expanding the large supply and use CSV. Docker Desktop needs enough RAM for streaming ingestion. This release was tested on Apple Silicon with about 7 GB allocated to Docker.

```sh
docker compose --profile full up -d --build --wait
docker compose --profile full ps
curl -fsS http://127.0.0.1:3100/api/status
```

Open [Northline](http://127.0.0.1:3100) or [FastAPI documentation](http://127.0.0.1:8100/docs). Ports use loopback. Keep the app local. It has no user authentication. The Compose password is a local development default. For a different password, copy .env.example to .env and update both values before creating the volume. Use URL-safe characters.

```sh
docker compose --profile full logs -f api
docker compose --profile full exec api alembic current
docker compose --profile full exec api alembic upgrade head
docker compose --profile full exec api python -m pipelines.refresh
docker compose --profile full exec api python -m pipelines.refresh --offline
docker compose --profile full down
```

Stopping preserves the database and bind-mounted data. Avoid removing the pgdata volume. Back up research before changing storage or migrations.

```sh
docker compose exec -T db pg_dump -U cei -Fc cei > data/research-backup.dump
```

## Native development

Use Python 3.11, curl, Node.js 24 or 26, npm and Docker Desktop for PostgreSQL. Stop the full stack first to free the web and API ports. Native and Docker runs share archives and PostgreSQL. For a separate, single-user SQLite setup on a fresh checkout without Docker, use `LOCAL_SQLITE=1 ./scripts/setup` before creating .env. Switching databases does not copy research.

```sh
./scripts/setup
./scripts/start
```

Setup creates .venv, installs pinned Python and npm dependencies, starts the database if configured, migrates and refreshes. For an existing cache use `./scripts/setup --offline`. Run `./scripts/start production` for an optimized local build. Use Ctrl-C to stop native processes. Equivalent individual commands follow. Use a second shell for the web command.

```sh
python3.11 -m venv .venv
.venv/bin/python -m pip install -r requirements.lock
npm --prefix apps/web ci --cache "$PWD/data/npm"
test -f .env || cp .env.example .env
set -a
source .env
set +a
docker compose up -d --wait db
.venv/bin/alembic upgrade head
.venv/bin/python -m pipelines.refresh
.venv/bin/uvicorn apps.api.main:app --host 127.0.0.1 --port 8100
npm --prefix apps/web run dev
```

## Refresh and scheduling

Data Management → Refresh data starts a background WDS refresh. The UI polls progress, revisions and failures. With the API running the equivalent request is

```sh
curl -fsS -H 'X-Research: local' -X POST http://127.0.0.1:3100/api/refresh
curl -fsS http://127.0.0.1:3100/api/status
```

For automatic daily checks at 07:20 local time, install the optional macOS LaunchAgent after native setup. It uses this checkout's Python and default data directory. Keep the checkout in place. Scheduling is off until installed.

```sh
./scripts/schedule install
./scripts/schedule status
./scripts/schedule remove
```

## Test

Use the loaded data directory and the native dependencies. Pytest uses isolated research stores and a separate replay directory. Browser tests require the running site and Chrome. Use a disposable research database for browser testing. For Playwright's bundled browser, install it and set PW_CHANNEL=chromium.

```sh
.venv/bin/python -m pytest -q
.venv/bin/ruff check analytics apps/api database pipelines tests
.venv/bin/python -m pipelines.dictionary
npm --prefix apps/web run check
npm --prefix apps/web run build
npm --prefix apps/web test
# Optional alternative browser
(cd apps/web && npx playwright install chromium)
PW_CHANNEL=chromium npm --prefix apps/web test
```

## Research workflow

- Start with the published goods totals. Open a chart's table icon to inspect the underlying values. Overview CSV includes history and product rankings, identified by the series field.
- In Domestic Trade select Manitoba, then choose the clothing and textiles preset. This filters names containing either word and origins Ontario, Quebec and Alberta. Use a specific product to view routes, matrix, concentration and trends.
- In Product Explorer open a product and save its evidence. Opportunity Finder keeps unknown commercial inputs provisional. Require documented fit to exclude unverified profiles. Change score weights in Settings.
- Search in Research Assistant for a named trade measure or spending category. This is a local, extractive search over source labels. Select the intended match and inspect its series. It cannot verify suppliers or future sales.
- Export CSV downloads all filtered rows across pages. Research Workspace exports all saved entries. The full indicator catalogue is in [the data dictionary](docs/data_dictionary.md).

## Troubleshooting

- Check `docker compose --profile full logs --tail=100 api web` and `data/run.json`. The first import downloads roughly 600 MB, including one large archive. Docker waits for the import to finish before starting the web service.
- After a network interruption restart the API or rerun the refresh command. A failed refresh keeps the previous validated manifest. If an initial download fails, `docker compose --profile full up -d --wait` retries it. A schema or unit error needs investigation before republishing.
- If the server reports a missing research table, check the selected DATABASE_URL, then run Alembic against that same database. Unset DATABASE_URL uses data/research.sqlite.
- For port conflicts check `lsof -nP -iTCP:3100 -iTCP:8100 -iTCP:55432 -sTCP:LISTEN`. Run only one Northline stack. The npm commands use a project-local cache to avoid shared-cache ownership issues.
- A blank metric means that a required component, period or compatible denominator was unavailable. Reset filters or inspect the source flag. Some monthly series have more recent reference periods than published nonmissing observations.

See [architecture](docs/architecture.md), [methodology](docs/methodology.md), [sources](docs/sources.md), [handoff](HANDOFF.md) and [roadmap](ROADMAP.md).
