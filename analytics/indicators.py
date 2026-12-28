"""One official series at a time. Breaks remain visible in separate segments."""

from pipelines.indicators import CUBES

DEFAULT_MEASURES = {
    "capacity": "Capacity utilization rate",
    "inputs": "Imports of intermediate inputs",
    "retail": "Total retail sales",
    "wholesale": "Unadjusted",
    "manufacturing": "Unadjusted",
    "business": "Active businesses",
    "counts": "Total, with employees",
    "gdp": "Current dollars",
}


def indicator(sql, info, feed, g, year, start, category, measure):
    _, _, _, category_field, dimension, default = CUBES[
        "counts" if feed.startswith("counts") else feed
    ]
    if g not in info["regions"]:
        raise ValueError("This source does not publish that geography")
    measure = measure or DEFAULT_MEASURES.get(
        "counts" if feed.startswith("counts") else feed, ""
    )
    if category not in info["options"] or (measure and measure not in info["measures"]):
        raise ValueError("Unknown indicator selection")
    filters = f'"{category_field}"=?'
    params = [g, start - 1, year, category]
    if dimension:
        filters += f' and "{dimension}"=?'
        params.append(measure)
    # Keep the original vector and source units so revisions can be audited.
    rows = sql(
        f"""select REF_DATE as period,year,amount,UOM as unit,SCALAR_FACTOR as scalar,VECTOR as vector,STATUS as flag,COORDINATE as coordinate
 from {feed} where GEO=? and year between ? and ? and {filters} order by period""",
        *params,
    )
    by_period = {}
    result = []
    for row in rows:
        period = row["period"]
        if period in by_period:
            raise ValueError("Ambiguous indicator selection")
        by_period[period] = row
        if row["year"] < start:
            continue
        prev = by_period.get(str(row["year"] - 1) + period[4:])
        comparable = (
            prev and prev["vector"] == row["vector"] and prev["unit"] == row["unit"]
        )
        if feed == "manufacturing" and (row["year"] in (2004, 2009, 2022, 2023)):
            comparable = False
        row.update(
            category=category,
            measure=measure,
            region=g,
            growth=100 * (row["amount"] / prev["amount"] - 1)
            if comparable and (prev["amount"] or 0) > 0 and row["amount"] is not None
            else None,
        )
        result.append(row)
    return result
