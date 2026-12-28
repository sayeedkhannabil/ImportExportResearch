# Runtime and data ownership

The browser connects to Next.js on loopback port 3100. The same-origin /api proxy sends requests to FastAPI on 8100, or api:8000 on the Compose network. TypeScript, Tailwind, a local shadcn-style Radix button and ECharts render the UI. Fonts and Canadian geometry are local. Geography, filters, theme, budget and score configuration persist in local storage. Research records are server-side.

## Release transaction

1. pipelines/refresh.py resolves each configured table through WDS. Conditional HTTP requests reuse unchanged releases. Curl retries transient failures. SHA-256 identifies original bytes. Zip archives and raw metadata remain in data/raw. The data directory is ignored by Git.
2. Under a filesystem writer lock, Polars streams each CSV into normalized Parquet. Check dimension names, expected units, status vocabulary, decimal scaling, coordinates, coverage and metadata periods. Validated source candidates can be reused on retry. Raw row flags stay attached. Near-zero observations and withheld observations are distinct.
3. DuckDB compares revised coordinates with the prior published version. Counts cover changed, added or removed historical cells through the prior last period. All releases remain available for inspection. The published manifest links to individual archives, fingerprints, release dates from Last-Modified, retrieval times and source URLs.
4. analytics/build.py materializes compact tables after checking the common trade year, output, household and population coverage and unique analytical keys. Version identity includes the release metadata and build code. The current manifest changes by atomic rename only after all checks pass. An offline replay uses cached archives and verifies fingerprints. Run history and failure details are recorded in data/history.jsonl, data/run.json and refresh logs. Only one writer should use a data directory.
5. Each request reads one manifest. Analytical joins use one immutable snapshot, avoiding mixed versions. Exact source dollars are integers. DuckDB computes ratios after aggregation. The API builds both pages and CSV from the same filtered result. CSV includes snapshot, source links and selection parameters. No SQL is constructed from user-provided column or table names.

## Storage decisions

Parquet is the analytical fact store. Dimensions use StatCan identifiers, coordinates, reference dates and exact source labels. Geography names are trimmed where the source appends nonbreaking spaces. Code-bearing product labels join only within a shared year and compatible SUPC era. The data dictionary documents the grain. Storing the same large facts in PostgreSQL would increase local disk use and introduce a second economic source of truth.

SQLAlchemy and Alembic revision 001 manage the research table in PostgreSQL 16. A separate SQLite option supports local development. UUID is the primary key. A region/kind index serves the single-user workspace. Product, Scenario, Search and Comparison payloads hold evidence, constraints and assumptions as JSON. Saves update by ID. Current product notes are keyed by region and product for scoring. No remote user account, hosted analytics or credential is needed. Exports of notes can contain personal or confidential research.

## API

GET /api/meta lists active series. GET /api/explore accepts a view, geography, year, start, optional product or category, direction, value range, partner, search, sort, page and limit. View-specific fields are enumerated in /docs. GET /api/export reuses the same query without paging. GET /api/lookup returns candidate source matches. POST /api/calculate accepts an order. GET and POST /api/research, DELETE /api/research/{id} and GET /api/research.csv manage saved work. POST /api/refresh starts a child process. GET /api/status reads its progress. Mutations require the X-Research header set to local to discourage cross-site submissions. This header provides no authentication.
