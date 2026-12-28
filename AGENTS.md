# Canada Economic Intelligence — project requirements and build guide

This file belongs at the repository root. Read it before implementing, reviewing or resuming work. It defines the target system. Use HANDOFF.md for actual progress and ROADMAP.md for remaining tasks.

## 1. Mission and operating instructions

Build a working web application for an independent Canadian researcher and entrepreneur. Cover Canada, all ten provinces and three territories. Default to Manitoba and CAD. Run locally on Apple Silicon macOS at near-zero operating cost. Core features must work without paid APIs or hosted services.

Act as the software architect, full-stack developer, data engineer, economist and business intelligence analyst. Own implementation, testing, debugging, documentation and validation.

1. Inspect the workspace, existing code, HANDOFF.md and available data. Preserve existing work. Initialize a repository if starting from an empty project.
2. Write a concise plan and identify dependencies. Start implementation immediately. Make routine engineering decisions independently and document consequential assumptions.
3. Build a vertical slice from validated real data through the API to a working Manitoba dashboard. Then expand coverage. Do not stop at planning, mockups or infrastructure.
4. Test each module and fix failures before building dependent features. Continue independent work through blockers. Never substitute fictional results or decorative controls for functionality.
5. Maintain HANDOFF.md throughout. Continue until the MVP acceptance criteria pass. Distinguish completed, partial, blocked and untested work. Keep later requirements on the roadmap.

## 2. Research questions

- What goods do households buy, how much do they spend per person, and how have spending patterns changed? Which categories are growing or declining?
- What does each province produce, import and export? Which partners supply it? Where are net trade surpluses, deficits and dependencies? Which industries rely on outside suppliers?
- Which products show substantial, growing demand or potential supply gaps? Which warrant local production, distribution, private labelling, e-commerce, wholesale or international sourcing research?
- Which opportunities fit a home-based business with limited capital? What evidence would establish customer demand, feasible margins and entry barriers?

## 3. Architecture and repository

Use this stack unless a technical reason for a change is documented.

| Layer | Tools |
|---|---|
| Interface | Next.js, TypeScript, Tailwind CSS, shadcn/ui |
| Charts and maps | Apache ECharts, MapLibre or equivalent |
| API | Python, FastAPI |
| Processing and analytics | Polars, Parquet, DuckDB |
| Persistence | PostgreSQL, SQLAlchemy, Alembic |
| Local runtime | Docker Compose |
| Tests and scheduling | Pytest, Playwright, GitHub Actions or scheduled Python jobs |

Preserve original downloads unchanged. Validate and transform into Parquet for DuckDB analysis and PostgreSQL for application data. Define one authoritative source for each metric. Expose shared analytical functions via FastAPI. Keep calculations, ingestion and presentation separate. Never hardcode economic figures or conclusions into the UI.

Suggested layout, with paths relative to the repository root

- `apps/web/`, `apps/api/`
- `data/raw/`, `data/processed/`, `data/parquet/`, `data/metadata/`
- `pipelines/ingestion/`, `pipelines/transformation/`, `pipelines/validation/`, `pipelines/scheduling/`
- `analytics/trade/`, `analytics/consumption/`, `analytics/production/`, `analytics/opportunities/`, `analytics/economics/`
- `database/models/`, `database/migrations/`, `database/queries/`
- `tests/unit/`, `tests/integration/`, `tests/data_quality/`, `tests/e2e/`
- `docs/architecture.md`, `docs/data_dictionary.md`, `docs/methodology.md`, `docs/sources.md`
- `docker-compose.yml`, `.env.example`, `README.md`, `ROADMAP.md`, `HANDOFF.md`, `AGENTS.md`

Document exact setup, migration, ingestion, refresh, startup, test and troubleshooting commands in README.md. Keep credentials and bulky generated datasets out of version control.

## 4. Data acquisition

### Seed archive

Look for Canada_goods.zip in the workspace or data/raw/. Inspect every file, field, unit and missing-value convention before finalizing the schema. Treat the archive as processed research data. Verify it independently. If absent, proceed from the official tables and document any differences. Do not claim to have inspected an unavailable archive.

| Seed file | Original snapshot coverage and purpose |
|---|---|
| Province_totals.csv | Published goods totals, 2019–2023 |
| Domestic_routes.csv | Origin to destination totals, 2019–2023, and product detail, 2022–2023 |
| Product_flows.csv | Product imports and exports, 2022–2023 |
| Top100_inbound.csv | 100 categories per jurisdiction ranked by 2023 inbound value |
| Households.csv | Household expenditure, 2019–2025, including services and overlapping aggregates |
| Reconciliation.csv | Published totals less selected product sums |
| Guide.txt | Filters, caveats, units and original sources |

The snapshot is historical. Discover live coverage at refresh time. In the seed, route GEO is origin and “To” identifies destination. Separate same-region use from external flows. Check product prefixes MPG, ENE and IMG against source metadata. Keep unexplained differences unallocated. Seed rankings may sum only available components. Flag partial values and exclude them from definitive comparisons by default.

### Official feeds

Use the [Statistics Canada Web Data Service](https://www.statcan.gc.ca/en/developers/wds). Verify metadata and definitions before ingestion.

| Priority | Table | Purpose |
|---|---|---|
| Critical | [12-10-0101-01](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=1210010101) | Annual interprovincial and international trade at basic prices |
| Critical | [12-10-0175-01](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=1210017501) | Monthly merchandise trade by province, commodity and principal partner |
| Critical | [36-10-0225-01](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3610022501) | Detailed household final consumption expenditure |
| Critical | [36-10-0478-01](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3610047801) | Provincial supply and use |
| High | [17-10-0005-01](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=1710000501) | Population estimates |
| High | [18-10-0004-01](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=1810000401) | Consumer prices |

Investigate official sources for manufacturing, retail and wholesale sales, business counts, openings and closures, trade quantities, HS codes, country detail, household income, industry GDP, freight, logistics and customs tariffs. Verify licences, coverage and classification before integration. Do not assume every trade table provides HS detail or quantities.

Collect maximum available history. Store immutable downloads, source URLs, publication and retrieval dates, versions and reference periods. Detect schema drift and historical revisions. Retry transient failures, log errors, deduplicate and make reruns idempotent. Support incremental updates where possible. Retain prior versions and publish only validated refreshes. Provide both scheduled and manual refresh. Show each dataset’s latest available period.

## 5. Data model

Use a dimensional model. Define row grain, keys, uniqueness, foreign keys and indexes before loading each table.

- Dimensions — dim_geography, dim_country, dim_product, dim_industry, dim_time, dim_classification, dim_unit, dim_data_source, dim_price_basis.
- Facts — fact_international_trade, fact_interprovincial_trade, fact_household_consumption, fact_domestic_production, fact_supply_use, fact_population, fact_inflation, fact_retail_sales, fact_business_counts.
- Research — opportunities, opportunity_scores, research_notes, research_evidence, saved_products, saved_comparisons, market_assumptions, product_classification_mapping.
- Operations — ingestion_runs, data_quality_checks, dataset_versions, data_revisions, pipeline_errors.

Preserve source and product identifiers, classification and version, origin, destination, reference period, frequency, raw value, original unit, scalar factor, normalized CAD where applicable, price basis, seasonal adjustment, quality flags, publication date and retrieval timestamp. Preserve provenance through exports. Use exact monetary arithmetic.

## 6. Integrity and analytical rules

- Never invent observations, competitor data, margins, scores or demand. Preserve suppressed, confidential, missing, unavailable and true zero values distinctly. Return an explicit reason for undefined metrics.
- Do not count both sides of domestic trade nationally. Separate Canada totals from jurisdiction rows, totals from components and household spending from industrial demand. Never sum overlapping hierarchies.
- Distinguish customs clearance from consumption location. Keep customs and supply-use trade series separate. Document re-exports, inventory treatment, intermediate inputs and differences in valuation.
- Match classifications, geography, frequency, units, price basis and periods before comparisons. Document crosswalks and breaks, especially the 2022 SUPC change. Never silently splice incompatible series. Use compatible price indexes for real values and identify base years.
- Convert scalars once. The seed trade source reports thousands and household source millions. Processed CAD columns are already scaled. Validate each new source independently.
- Reconcile against published totals by flow, period and geography. Report residuals, thresholds and explanations. Use published totals for headline figures. Display reference periods, coverage and source links alongside metrics.
- Separate trade value, addressable market, business revenue and profitability. Imports alone cannot establish unmet demand.
- Label claims **Verified** for direct evidence, **Calculated** for reproducible derivations, **Estimated** for explicit assumptions, **Hypothesis** for propositions needing investigation and **Unknown** for insufficient evidence.

### Reusable metrics

| Metric | Definition |
|---|---|
| International or interprovincial balance | Corresponding exports minus imports |
| External purchases or sales | International plus interprovincial imports or exports respectively, for one jurisdiction |
| Combined balance | External sales minus external purchases |
| YoY growth (%) | 100 × (current / comparable prior year − 1) |
| CAGR (%) | 100 × ((ending / beginning)^(1 / elapsed years) − 1) |
| Per capita spending | Expenditure / compatible population estimate |
| Supplier share | Supplier value / total supplier value |
| Concentration | Sum of squared fractional supplier shares, report coverage and scale |
| Spending share | Compatible category expenditure / total household expenditure |
| Apparent domestic availability | Production + international and domestic inflows − international and domestic outflows |
| External dependency (%) | 100 × external imports / compatible domestic supply available for use |

Prefer published supply and use measures. Document inventory adjustments, re-exports, margins and exclusions. Do not label apparent availability as household spending. Guard zero denominators, invalid growth bases, missing years and incompatible supply measures. Define every formula and limitation in docs/methodology.md.

## 7. Product requirements

### Interface conventions

Create a responsive, information-dense research terminal with dark and light themes, clear typography, consistent numeric formats, keyboard navigation, searchable dropdowns, expandable tables and persistent filters. Provide loading, empty, error and partial-data states. Every chart needs tooltips, source attribution and underlying data inspection.

Sidebar navigation should include Overview, Canada, Provinces, International Trade, Domestic Trade, Consumption, Production, Product Explorer, Opportunity Finder, Comparison, Unit Economics, Research Workspace, Data Management and Settings.

Global filters should cover geography, product, date range, direction, partner, nominal or real, total or per capita, and data source. Disable unsupported combinations with an explanation. Implement filtered, paginated REST endpoints and CSV export that respects the active selection.

### Required modules

1. **Canada overview.** International trade and balance, total and goods-only household expenditure, production, growth, provincial rankings, largest imports and exports, fastest-growing products. Include a Canadian map, time series, ranking bars, category treemap and balance comparisons.
2. **Provincial intelligence.** Default to Manitoba. Show population, spending and spending per capita, production, both trade channels, balances, top 100 inbound and outbound goods, partners, growth, dependencies and research candidates for every jurisdiction.
3. **Domestic trade.** Filter by origin, destination, category, product, year and value range. Include Sankey diagrams, flow maps, origin-destination matrix, trends, supplier concentration and comparisons. Verify that a user can rank clothing and textile flows from Ontario, Quebec and Alberta to Manitoba.
4. **International trade.** Filter by country, province, category, HS code when available, month, year, direction, value and quantity. Show partner rankings, concentration, trends, seasonality, growth and unit values only for comparable quantities and units. Explain customs geography.
5. **Product and production intelligence.** Dedicated product pages with classification, defensible market estimates, compatible expenditure, output, trade, growth and price changes. Show suppliers, capacity indicators, dependencies, customer segments, industries, distribution channels, entry barriers, evidence and unanswered questions.
6. **Consumer behaviour.** Cover food, clothing and footwear, furniture, appliances, electronics, transportation, personal care, recreation and household supplies where available. Include totals, per capita, shares, historical and real growth, comparisons and rankings.
7. **Opportunity finder.** Rank research candidates using section 8. Support import substitution, wholesale, private labels, e-commerce, local manufacturing, recurring B2B supplies, international sourcing and interprovincial distribution.
8. **Comparison.** Compare up to five products or regions side by side on demand, trade, production, growth, dependency, concentration, capital, commercial evidence, scores and data quality.
9. **Research workspace.** Persist bookmarks, watchlists, searches, notes, assumptions, evidence links, supplier quotations, competitor prices, calculations, comparisons and exports. Support Discovered, Researching, Commercial validation, Supplier investigation, Customer validation, Ready for experiment, Rejected and Archived.
10. **Data management.** Show sources, URLs, refresh history, available periods, row counts, failures, missing data, revisions, reconciliation gaps and classification changes. Provide manual refresh and actionable errors.

## 8. Commercial analysis

Default filters are Manitoba, CAD 2,000–10,000, home-based, physical goods, B2B and B2C, low to moderate storage and regulatory complexity, local and online distribution. Allow adjustable thresholds for demand and growth and editable constraints.

### Independent scores

Display economic attractiveness, commercial feasibility and evidence quality separately on 0–100 scales. Make weights editable and validate totals. Document normalization, direction, comparison set, evidence coverage, missing criteria and score contributions. Explain how concentration affects a specific business model. Do not silently substitute zero or average scores for missing evidence. Mark incomplete results provisional or unknown.

| Economic factor | Weight | Commercial factor | Weight |
|---|---:|---|---:|
| Market demand | 25% | Potential contribution margin | 25% |
| Historical growth | 20% | Startup capital requirements | 20% |
| External supply dependency | 20% | Competitive intensity | 15% |
| Demand stability | 15% | Logistics feasibility | 15% |
| Supplier concentration | 10% | Repeat purchase potential | 10% |
| Regional demand intensity | 10% | Regulatory complexity | 10% |
| — | — | Operational feasibility | 5% |

Evidence quality should assess source reliability, freshness, history, classification fit, missing observations, supplier quotes, competitor research and actual customer validation. Document any chosen evidence rubric as a configurable assumption. Show what additional research would change a conclusion.

### Unit economics calculator

Accept purchase price, exchange rate and direction, quantity, MOQ, international freight, duty, brokerage, non-recoverable taxes, domestic freight, packaging, storage, processing fees, marketing, expected returns, sale price and fixed expenses. Clearly distinguish per-unit, per-order and period costs.

Report total investment, landed unit cost, gross profit and margin, contribution margin, break-even quantity, operating profit, ROI, maximum affordable customer acquisition cost and inventory cash needs. Support optimistic, realistic and pessimistic scenarios. Flag below-MOQ orders and nonpositive contribution. Explain assumptions and prevent double counting.

## 9. Execution checklist

P0 covers ingestion, accuracy, Manitoba and product exploration. P1 covers provincial comparison, opportunity discovery and unit economics. P2 covers automated updates. P3 covers an optional AI research assistant. Prioritize phases 1–3 for the first working release. Keep the complete MVP gates below.

### Phase 1 — Foundation

- [ ] Initialize the project and local runtime. Inspect and profile the seed.
- [ ] Archive source data, implement downloads, migrations, imports and normalization.
- [ ] Validate coverage, identifiers, scalars, duplicates, missing values and reconciliation. Generate a data dictionary.

### Phase 2 — Analytics and API

- [ ] Implement trade, consumption, growth, per capita, comparison and ranking functions.
- [ ] Add filtered and paginated endpoints, provenance and automated tests.

### Phase 3 — Working application

- [ ] Build the design system and navigation. Validate Manitoba end to end first.
- [ ] Add national and remaining provincial dashboards, product, domestic trade and expenditure explorers.
- [ ] Add CSV exports and compare chart, API, export and official values.

### Phase 4 — Commercial intelligence

- [ ] Implement editable scoring, constraints, research evidence, saved opportunities and comparisons.
- [ ] Build and test the unit economics calculator and scenarios.

### Phase 5 — Expansion

- [ ] Integrate remaining feeds, classification crosswalks, inflation analysis and geographic views.
- [ ] Automate updates, optimize performance and complete documentation.
- [ ] Add an optional source-grounded AI research assistant only after the core application works.

## 10. Acceptance tests

Use the original 2023 Manitoba goods snapshot as a regression fixture. Assert exact CAD values in tests, never in presentation code. If a later release differs, retain the original fixture and document the revision separately.

| Manitoba goods metric | Expected CAD |
|---|---:|
| International imports | 22,262,420,000 |
| International exports | 14,043,638,000 |
| Interprovincial imports | 13,347,699,000 |
| Interprovincial exports | 15,357,542,000 |
| Combined imports | 35,610,119,000 |
| Combined exports | 29,401,180,000 |
| Combined balance | −6,208,939,000 |

### MVP release gates

- [ ] A clean local setup starts using documented commands and imports real Statistics Canada data.
- [ ] Repeating ingestion creates no duplicate facts. Manual refresh works without source edits. Failed refreshes preserve validated data.
- [ ] Users can select all 13 jurisdictions, inspect both trade channels, compare historical balances, identify supplying provinces and rank imported products and growth.
- [ ] Household spending can be explored independently. Definitions, source, reference year and units are visible.
- [ ] Users can filter commercial candidates, save and reopen research, and export filtered results.
- [ ] Tests cover benchmark arithmetic, flow direction, national double counting, overlapping hierarchies, unit conversion, missing and suppressed values, invalid ratios, partial rankings and classification changes.
- [ ] Pytest unit, integration and data checks pass. Playwright verifies navigation, filters, charts, saved research and exports. Report commands, results and anything untested.

## 11. Continuity

Update HANDOFF.md at each milestone and before ending a session. Include completed work, architecture decisions, current repository layout, implemented features, database and migration state, dataset versions and sources, exact run commands, tests and results, known bugs, blockers, unfinished requirements and the next specific implementation task. A new coding agent must be able to resume without the original conversation.
