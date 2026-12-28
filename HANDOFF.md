# Northline handoff · 2026-12-20

## Current state

The repository initially contained only AGENTS.md and Git metadata. No Canada_goods.zip, previous source, handoff or roadmap was present. The plan was to validate immutable WDS archives, deliver a Manitoba vertical slice, expand to all jurisdictions, persist research and run the release gates. The MVP is implemented. See ROADMAP.md for remaining extensions and limitations. No remote publish or push was performed.

The production Compose stack is running on [127.0.0.1:3100](http://127.0.0.1:3100). The API uses port 8100 and PostgreSQL uses 55432. Another local Docker project uses 3000 and 8000, so keep the explicit Northline ports. The native development servers were stopped. Research lives in the persistent Compose pgdata volume under Alembic revision 001. Never remove that volume during a routine refresh.

## Reproduce or resume

From the repository root with Docker Desktop running

```sh
docker compose --profile full up -d --build --wait
docker compose --profile full ps
docker compose --profile full exec -T api alembic current
curl -fsS http://127.0.0.1:3100/api/status
curl -fsS -H 'X-Research: local' -X POST http://127.0.0.1:3100/api/refresh
```

For native tests, run `./scripts/setup --offline` when the complete cache exists or `./scripts/setup` for the first import. To use native servers, stop the full stack before running `./scripts/start`. The developer environment here has Python 3.11, a .venv and npm dependencies. See README.md for setup, backup, scheduler, rebuild, migration and troubleshooting details.

## Implementation

- pipelines/refresh.py downloads and verifies full CSV releases, runs streaming Polars normalization, validates units, coverage and unique cells, detects historical changes, and swaps one manifest. pipelines/indicators.py records feed contracts. scripts/schedule provides an opt-in local LaunchAgent.
- analytics/build.py materializes annual, spending, output, reconciliation and route grain checks in DuckDB. analytics/explore.py handles query filters, comparable growth, national treatment, partial ranks and partners. analytics/commercial.py calculates three score groups and Decimal scenarios. analytics/lookup.py provides local extractive label matching. No model or cloud service is required.
- apps/api/main.py serves the API, CSVs, manual refresh and research records. database/store.py and database/migrations implement a unified UUID research table in PostgreSQL, with a separate SQLite fallback. Analytical facts remain in Parquet. See docs/architecture.md.
- apps/web/app contains the responsive Next.js terminal, ECharts views, local theme and persistent filters, industry and spending views, opportunity screening, calculator, workspace, management and local question lookup. The regional geometry in apps/web/public comes from Natural Earth.
- Tests live in tests/unit, tests/data_quality, tests/integration and tests/e2e. Data files, environments, logs and credentials are intentionally ignored by Git.

## Validated releases

Snapshot b4ed876ee0abd02be4118bb5efdf059babac6240525b297f380ae746ab42315a contains 14,171,896 normalized source cells from 15 official tables. See docs/data_dictionary.md for the generated field register, original table links, dates, hashes and load coverage. The current manifest is data/current.json. Prior versions remain under data/metadata, data/raw, data/parquet and data/processed. Full trade and supply cover 2010–2023. Household series cover 1981–2025, population through 2026, customs through October 2026 and CPI through November 2026. Data Management reports every feed independently.

A separate empty DATA_DIR and migrated SQLite database exercised the seven priority tables from WDS, then the eight other feeds. All 15 original archive hashes and loaded row counts agreed with the main snapshot. Online manual refresh through Next and the containerized API retained the same published version. The archive import initially rejected mixed manufacturing scalars. Row-specific source scaling fixed it. Earlier failed development runs remain in refresh history.

All seven 2023 Manitoba benchmarks agree with the published source and API. The 2023 Manitoba interprovincial import detail residual is CAD 79,137,000, retained unallocated. The Ontario, Quebec and Alberta clothing/textile preset returned 14 matching product-route observations. A five-region product comparison returned all requested regions.

## Checks

- `.venv/bin/python -m pytest -q` passed 29 tests. Starlette reports a deprecation warning for the current HTTPX test client. Tests include original-archive verification, classification boundaries, nulls, scalar handling, exact calculator arithmetic, saved records, historical replay and injected refresh failure.
- `.venv/bin/ruff check analytics apps/api database pipelines tests`, `npm --prefix apps/web run check`, `npm --prefix apps/web run build` and production Docker builds passed. Desktop and mobile views, the Canadian map and Manitoba supplier diagram were visually inspected.
- `npm --prefix apps/web test` passed all 8 tests using local Chrome against the running production stack. The final tests verified reversible product-name exclusions and the persistence of independent unit economics scenarios. The acceptance suite exercises charts, historical geography changes, route CSV content, monthly customs, real household spending, product research persistence, settings, scores, mobile navigation, market indicators and source-grounded lookup.

## Limits and next task

No active MVP blocker. The macOS scheduler is supplied but has not been installed or observed firing. No upstream revision was observed during the repeated refreshes. The API has no authentication and must stay local. Broad customs data does not support HS codes, trade quantities or unit values. Historical product eras remain separate. The one-edition employer-count table needs an explicit successor when the next edition is released. The research assistant returns source matches and does not generate business conclusions. Additional quotes, competitor evidence and customer validation are researcher inputs.

Next, use the WDS catalogue to identify the next employer-count release and test its NAICS labels, size classes, half-year codes and historical continuity against the pinned June 2026 edition before adding it. Preserve the earlier archive and independent tests.

## Full-scope continuation plan
1. Verify external sources, build independent detailed customs and business series with explicit scope.
2. Implement audited crosswalks, price comparison and production evidence, then structured multi-record research.
3. Ground the optional assistant, add release monitoring and revision replay, exercise migrations and the deployed UI, and update the status of every roadmap item.

## Expansion checkpoint
- Backed up local PostgreSQL before schema changes. Published 23 validated tables in snapshot 190c898d992005f15267f4ab662f9f0a5720470e3cb421efe773847f220537d1. Employer editions remain separate per the source warning.
- Validated Canadian CIMT HS10 and HS8 partitions and T2026-3 country and rate schedules. Historical backfill and integrated tests are in progress. No preferential treatment is inferred from trade geography.
- Applied database migration 002 in local PostgreSQL. Added structured observation history, checked freight and CSV. First regression run passed 29 tests. Crosswalk review requires an original official file and reviewed allocation weights.
- Replayed official WDS 16100015 vintages from January 15 and February 16, 2026 and found 72 changed cells. Live WDS recheck found no revision. Tested local constrained selection with llama.cpp b13554 and Qwen2.5 0.5B. Scope is category matching, never numeric generation.

## Refresh checkpoint · 2026-12-27
- Refreshed all feeds. Published snapshot fbf9f76fc75cf8cdbd0cc1ba8387e3d68874fdc689a5ea56e4486c9739834615. Only business openings and closures changed: September 2026 was added and 52,092 earlier cells were revised. The other 22 WDS tables and CIMT were unchanged.
- CBSA reissued the T2026-3 workbook without its CAD column. The importer dropped trailing columns by position, so it lost all 6,714 Indonesia (IDT) rates. pipelines/tariff.py now selects columns by name and rejects missing or empty treatments. tests/unit/test_tariff.py covers both layouts. The schedule was imported again and the IDT rates are restored.
- Pytest passed 33 tests and Ruff passed. The Playwright suite and Docker stack were not run after this change. Rebuild the Docker images before using the containerized refresh.
