# Source register

Northline uses the [Statistics Canada Web Data Service](https://www.statcan.gc.ca/en/developers/wds) and the English full-table CSV archives, including each archive's metadata and notes. See [the generated dictionary](data_dictionary.md) for release-specific links, date spans, row counts and archive fingerprint prefixes. Full identifiers and timestamps are in data/current.json. A table endpoint may extend beyond the last available observation for an individual series.

Adapted from Statistics Canada, the tables and reference periods identified in the [data dictionary](data_dictionary.md). This does not constitute an endorsement by Statistics Canada of this product. See the [Statistics Canada Open Licence](https://www.statcan.gc.ca/en/terms-conditions/open-licence). Northline is an independent research tool.

## Authoritative inputs

| Metric | Authority | Scope |
|---|---|---|
| Annual channel flows, routes and provincial supply | [12-10-0101-01](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=1210010101) | Basic prices, SUPC. Notes 5 and 7–11 govern comparability and accounting. |
| Monthly partner trade | [12-10-0175-01](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=1210017501) | Customs, principal partner groups and broad NAPCS 2022 categories. |
| Household expenditure | [36-10-0225-01](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3610022501) | Published totals, categories and detail. Current and constant 2017 prices. |
| Goods-only household subtotal | [36-10-0222-01](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3610022201) | Goods under household final consumption. The GDP components are not added. |
| Output and intermediate use | [36-10-0478-01](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3610047801) | Basic-price supply and selected purchaser-price uses. |
| Population denominator | [17-10-0005-01](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=1710000501) | All ages and total gender on July 1. |
| Consumer price movements | [18-10-0004-01](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=1810000401) | Monthly unadjusted indexes. Preserve each published base. |

## Additional market evidence

Market Indicators reads eight independent series families. The [WDS catalogue](https://www150.statcan.gc.ca/t1/wds/rest/getAllCubesListLite) was used to identify releases. Industry labels and codes are preserved. These indicators are for context. Do not silently treat an industry as a specific product.

- [Manufacturing shipments](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=1610004801), [retail](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=2010005601) and [wholesale](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=2010007401) use the published NAICS industry and adjustment. Manufacturing excludes the legacy combined NWT/Nunavut geography and lacks a Canada series in this cube.
- [Employer business counts](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3310117401) report one edition by employment size. [Monthly business dynamics](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3310027001) provide a longer, experimental series including openings and closures. The populations differ.
- [Household sector accounts](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3610022401) include disposable income. [GDP by industry](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3610071101) reports provincial and territorial current and chained values. Dollar series only are loaded.
- [For-hire motor carrier freight index](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=1810028101) covers Canadian trucking price movement on a 2021 base. It is not an origin-destination cost estimate.

## Boundaries and remaining external evidence

The bundled map extracts 13 Canadian regions from [Natural Earth 1:50m Admin 1](https://github.com/nvkelso/natural-earth-vector/blob/master/geojson/ne_50m_admin_1_states_provinces.geojson), rounded to three decimal places, under [public domain terms](https://www.naturalearthdata.com/about/terms-of-use/). Flow endpoints are schematic regional positions. They do not represent physical shipping paths.

For more granular country and commodity research, consult the [Canadian International Merchandise Trade application](https://www150.statcan.gc.ca/n1/en/catalogue/71-607-X2021004) and [classification guidance](https://www150.statcan.gc.ca/n1/pub/71-607-x/2021004/class-eng.htm). Confirm HS vintage, customs concept, unit and quantity availability before any unit-value calculation. Consult [CBSA's tariff schedule](https://www.cbsa-asfc.gc.ca/trade-commerce/tariff-tarif/menu-eng.html) for applicable tariff classifications and treatment. No duty rates are inferred. The calculator accepts the user's duty amount. Freight quotes, supplier MOQs and competitor prices must be collected separately.

## Seed comparison

Canada_goods.zip was absent. The seven historical seed files could not be inspected. No values, ranks or missing-value assumptions were imported from them. Current WDS archives provide more years than the described snapshot. The seven original provincial benchmarks in AGENTS.md remain independent regression fixtures. The November 2026 trade release agrees with all seven. The absence of a complete archive prevents claims about identity of historical product rows. Partial channel values are excluded from default combined rankings.
