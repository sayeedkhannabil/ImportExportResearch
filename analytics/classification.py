"""Break-year diagnostics and explicitly reviewed, versioned allocations."""

from collections import defaultdict
from decimal import Decimal

from pipelines.refresh import DATA, REGIONS, read

BREAKS = (2013, 2014, 2022)
METRICS = (
    "international_imports",
    "international_exports",
    "domestic_imports",
    "domestic_exports",
)
ROOT = DATA / "concordance"


def validate(rows, old, new):
    totals = defaultdict(Decimal)
    pairs = set()
    for r in rows:
        a, b = r["before"], r["after"]
        w = Decimal(r["weight"])
        if (
            a not in old
            or b not in new
            or (a, b) in pairs
            or not w.is_finite()
            or not 0 < w <= 1
            or w.as_tuple().exponent < -12
        ):
            raise ValueError("Unknown, duplicate or invalid SUPC allocation")
        totals[a] += w
        pairs.add((a, b))
    if not totals or any(x != 1 for x in totals.values()):
        raise ValueError("Each mapped source must allocate exactly 100%")
    return set(totals)


def compare(old, new, rows):
    mapped = validate(rows, old, new) if rows else set()
    covered = {r["after"] for r in rows}
    result = []
    complete = mapped == set(old) and covered == set(new)
    for product, value in sorted(new.items()):
        links = [r for r in rows if r["after"] == product]
        base = (
            sum(old[r["before"]] * Decimal(r["weight"]) for r in links)
            if links and all(old[r["before"]] is not None for r in links)
            else None
        )
        growth = (
            100 * (value / base - 1)
            if complete and base and base > 0 and value is not None
            else None
        )
        result.append(
            dict(
                product=product,
                previous=base,
                current=value,
                growth=growth,
                inputs=links,
            )
        )
    total = sum(abs(v) for v in old.values() if v is not None)
    allocated = sum(abs(old[k]) for k in mapped if old[k] is not None)
    return dict(
        rows=result,
        complete=complete,
        matching_labels=len(set(old) & set(new)),
        before=len(old),
        after=len(new),
        mapped=len(mapped),
        targets=len(covered),
        coverage=100 * allocated / total if total else None,
    )


def observations(sql, year, region, metric):
    if (
        year not in BREAKS
        or region not in REGIONS
        or metric not in METRICS
        or (region == "Canada" and metric.startswith("domestic"))
    ):
        raise ValueError("Unsupported break or flow")
    return [
        {
            r["product"]: r["value"]
            for r in sql(
                f"select product,{metric} as value from annual where year=? and region=? and product!='Total goods'",
                yr,
                region,
            )
        }
        for yr in (year - 1, year)
    ]


def diagnostics(year, region, metric):
    from analytics.explore import connect

    with connect() as (snap, sql):
        old, new = observations(sql, year, region, metric)
        record = read(ROOT / f"{year}-{region}-{metric}.json", {})
        current = record.get("trade_hash") == snap["tables"]["trade"]["sha256"]
        out = compare(old, new, record["rows"] if current else [])
        out.update(
            year=year,
            region=region,
            metric=metric,
            version=record.get("version"),
            source=record.get("source"),
            url=snap["tables"]["trade"]["url"],
            stale=bool(record and not current),
        )
        return out


# Contextual consumer baskets only. Never rescale a trade or output observation.
CONTEXT = {
    "Electricity [ENE221100]": "Electricity",
    "Natural gas [ENE211102]": "Natural gas",
    "Footwear [MPG31B005]": "Footwear",
    "Coffee and tea [MPG311902]": "Coffee and tea",
    "Newspapers [MPG513111]": "Newspapers",
}


def price_context(sql, product, geo, year):
    label = CONTEXT.get(product)
    if not label:
        return None
    values = sql(
        """select year,vector,UOM as base,avg(amount) as annual_mean from cpi where GEO=? and "Products and product groups"=? and year between ? and ? group by all having count(distinct REF_DATE)=12 and count(amount)=12 order by year""",
        geo,
        label,
        year - 1,
        year,
    )
    if (
        len(values) != 2
        or values[0]["vector"] != values[1]["vector"]
        or values[0]["base"] != values[1]["base"]
        or values[0]["annual_mean"] <= 0
    ):
        return None
    return dict(
        category=label,
        series=values,
        growth=100 * (values[1]["annual_mean"] / values[0]["annual_mean"] - 1),
    )
