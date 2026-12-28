import json
import re
from contextlib import contextmanager
from typing import Literal

import duckdb
from pydantic import BaseModel, ConfigDict, Field

from analytics.commercial import WEIGHTS, score
from analytics.indicators import CUBES, DEFAULT_MEASURES, indicator
from pipelines.refresh import DATA, REGIONS, manifest

TOTAL = "Total goods"
HFCE = "Household final consumption expenditure"
ALL = "Total of all merchandise"


class Query(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    view: Literal[
        "overview",
        "regions",
        "products",
        "product",
        "domestic",
        "customs",
        "consumption",
        "production",
        "opportunities",
        "quality",
        "prices",
        "comparison",
        "indicators",
    ] = "overview"
    feed: str = "retail"
    measure: str = ""
    region: str = "Manitoba"
    year: int = 0
    start: int = 0
    month: int = Field(default=0, ge=0, le=12)
    product: str = TOTAL
    category: str = HFCE
    commodity: str = ALL
    partner: str = ""
    direction: Literal["Import", "Domestic export", "Re-export"] = "Import"
    basis: Literal["Current prices", "2017 constant prices"] = "Current prices"
    detail: bool = False
    partial: bool = False
    capita: bool = False
    search: str = ""
    exclude: str = ""
    metric: str = ""
    sort: str = ""
    ascending: bool = False
    minimum: float | None = None
    maximum: float | None = None
    growth: float | None = None
    origins: str = ""
    budget: float = Field(default=10000, ge=0)
    floor: float = Field(default=2000, ge=0)
    model: str = "Import substitution"
    weights: str = ""
    constraints: str = "{}"
    known: bool = False
    page: int = Field(ge=1, default=1)
    limit: int = Field(default=100, le=500, ge=1)
    selections: str = "[]"


@contextmanager
def connect():
    snap = manifest()
    if not snap:
        raise RuntimeError("Run python -m pipelines.refresh to load official data.")
    with duckdb.connect(config={"threads": 2}) as db:
        for name, info in snap["tables"].items():
            db.read_parquet(str(DATA / info["file"])).create_view(name)
        for path in (DATA / "processed" / snap["version"]).glob("*.parquet"):
            db.read_parquet(str(path)).create_view(path.stem)

        def sql(query, *args):
            result = db.execute(query, list(args))
            cols = [v[0] for v in result.description]
            return [dict(zip(cols, row)) for row in result.fetchall()]

        yield snap, sql


def metadata():
    with connect() as (snap, sql):

        def vals(q):
            return [next(iter(x.values())) for x in sql(q)]

        return dict(
            snap,
            defaults=DEFAULT_MEASURES,
            regions=REGIONS,
            weights=WEIGHTS,
            products=vals(
                "select distinct product from annual where product!='Total goods' order by 1"
            ),
            categories=vals(
                "select distinct category from spending where category not ilike '%adjusting entry%' order by 1"
            ),
            commodities=vals(
                'select distinct "North American Product Classification System (NAPCS)" from customs order by 1'
            ),
            partners=vals(
                'select distinct "Principal trading partners" from customs order by 1'
            ),
            indexes=vals(
                'select distinct "Products and product groups" from cpi order by 1'
            ),
        )


def cagr(first, last, years):
    if first is None or last is None or first <= 0 or last < 0 or years <= 0:
        return None
    return 100 * ((last / first) ** (1 / years) - 1)


def options(text, kind):
    obj = json.loads(text)
    if not isinstance(obj, kind):
        raise ValueError("Unexpected option format")
    return obj


def explore(q, records=None, export=False):
    records = records or {}
    if q.region not in REGIONS:
        raise ValueError("Unsupported region")
    with connect() as (snap, sql):
        t = snap["tables"]
        source = {
            "customs": "customs",
            "consumption": "households",
            "prices": "cpi",
            "production": "supply",
        }.get(q.view, "trade")
        if q.view == "indicators":
            if q.feed not in t or (
                q.feed not in CUBES and not re.fullmatch(r"counts[0-9]{6}", q.feed)
            ):
                raise ValueError("Unknown indicator feed")
            source = q.feed
        yr = q.year or int(t[source]["latest"][:4])
        start = q.start or int(t[source]["first"][:4])
        if start > yr:
            raise ValueError("Start must precede the end year")
        g = q.region
        prod = q.product
        v = q.view
        sources = [source]
        res = dict(
            version=snap["version"],
            year=yr,
            region=g,
            start=start,
            sources=sources,
            trend=[],
            summary={},
            warnings=[],
        )
        metric = q.metric or "imports"
        if metric not in (
            "imports",
            "exports",
            "international_imports",
            "international_exports",
            "domestic_imports",
            "domestic_exports",
            "balance",
            "production",
            "supply_available",
        ):
            raise ValueError("Unsupported metric")
        growth = {
            "exports": "export_growth",
            "domestic_imports": "domestic_growth",
            "international_imports": "foreign_growth",
            "production": "production_growth",
            "supply_available": "demand_growth",
            "imports": "import_growth",
        }.get(metric)
        if v in (
            "overview",
            "regions",
            "products",
            "product",
            "opportunities",
            "comparison",
            "production",
        ):
            sources[:] = ["trade", "supply", "population", "households", "goods"]
            if v == "production":
                metric = "production"
                growth = "production_growth"
            if v == "opportunities":
                metric = "supply_available"
                growth = "demand_growth"
            if v in ("overview", "regions", "production"):
                prod = TOTAL
            if v in ("overview", "product", "production", "regions"):
                trend = sql(
                    """select a.*,s.population,s.amount as spending,s.per_capita,s.growth as spending_growth,h.amount as goods_spending,o.production as total_output
     from annual a left join spending s on a.year=s.year and a.region=s.region and s.category=? and s.basis='Current prices'
     left join spending h on a.year=h.year and a.region=h.region and h.category='Goods' and h.basis='Current prices'
     left join output_data o on o.year=a.year and o.region=a.region and o.product='Total products'
     where a.region=? and a.product=? and a.year between ? and ? order by a.year""",
                    HFCE,
                    g,
                    prod,
                    start,
                    yr,
                )
                if v == "overview" and g == "Canada":
                    res["regional"] = sql(
                        "select region,imports,exports,balance,international_imports,international_exports,international_balance from annual where product='Total goods' and year=? and region!='Canada' order by international_imports desc",
                        yr,
                    )
                if prod != TOTAL:
                    trend = [r for r in trend if r["vintage"] == vintage(yr)]
                res["trend"] = trend
                res["summary"] = next((r for r in trend if r["year"] == yr), {})
                if trend and res["summary"] and len(trend) == yr - start + 1:
                    if all(r[metric] is not None for r in trend):
                        res["cagr"] = cagr(
                            trend[0][metric], trend[-1][metric], yr - start
                        )
                if v == "product":
                    from analytics.classification import price_context

                    res["cpi"] = price_context(sql, prod, g, yr)
                    if res["cpi"]:
                        sources.append("cpi")
                    res["industries"] = sql(
                        """select Industry as industry,"Supply and use" as side,Valuation as valuation,amount,VECTOR as vector from supply where GEO=? and year=? and Product=? and regexp_matches(Industry,'\\[(BS|NP|GS|PEC)') and amount>0 order by amount desc""",
                        g,
                        yr,
                        prod,
                    )
                    res["suppliers"] = sql(
                        "select origin,amount,vector from routes where destination=? and year=? and product=? and amount is not null order by amount desc",
                        g,
                        yr,
                        prod,
                    )
            if v == "regions":
                rows = sql(
                    """select a.*,s.amount as spending,s.per_capita,s.population,o.production as total_output from annual a
    left join spending s on s.region=a.region and s.year=a.year and s.category=? and s.basis='Current prices'
    left join output_data o on o.region=a.region and o.year=a.year and o.product='Total products'
    where a.year=? and a.region!='Canada' and a.product='Total goods'""",
                    HFCE,
                    yr,
                )
            elif v in ("comparison", "opportunities", "product"):
                chosen = options(q.selections, list) if v == "comparison" else [g]
                if len(chosen) > 5:
                    raise ValueError("Choose up to five items")
                regions = chosen if chosen and chosen[0] in REGIONS else [g]
                if any(x not in REGIONS for x in regions):
                    raise ValueError("Invalid selection")
                rows = []
                for geo in regions:
                    batch = sql(
                        """with history as (select product,list(supply_available order by year) filter(supply_available is not null) as history from annual where region=? and year between ? and ? and vintage=? group by product),
     intensity as (select product, sum(supply_available)/sum(p.amount) as average_pc from annual a join population p on p.GEO=a.region and p.year=a.year where a.year=? and region!='Canada' and supply_available is not null and p.amount>0 group by product)
     select a.*,h.history,if(average_pc>0 and p.amount>0,a.supply_available/p.amount/average_pc,null) as intensity
     from annual a left join history h using(product) left join intensity using(product) left join population p on p.GEO=a.region and p.year=a.year where a.year=? and a.region=? and a.product!='Total goods'""",
                        geo,
                        yr - 4,
                        yr,
                        vintage(yr),
                        yr,
                        yr,
                        geo,
                    )
                    score(
                        batch,
                        options(q.weights, dict) if q.weights else WEIGHTS,
                        records,
                        q.budget,
                        q.model,
                    )
                    rows.extend(batch)
                if v == "comparison":
                    rows = [
                        r
                        for r in rows
                        if r["product"] in (chosen if regions != chosen else [prod])
                    ]
                if v == "product":
                    rows = [r for r in rows if r["product"] == prod]
                if v == "opportunities":
                    if q.floor > q.budget:
                        raise ValueError("Minimum capital exceeds budget")
                    constraints = options(q.constraints, dict)

                    exclude = [
                        x.strip().lower() for x in q.exclude.split("|") if x.strip()
                    ]

                    def matches(r):
                        if any(word in r["product"].lower() for word in exclude):
                            return False
                        note = records.get((g, r["product"]), {})
                        if r["capital"] is None and q.known:
                            return False
                        if (
                            r["capital"] is not None
                            and not q.floor <= r["capital"] <= q.budget
                        ):
                            return False
                        if q.known and note.get("model") != q.model:
                            return False
                        return all(
                            (not q.known and not note.get(k)) or note.get(k) in accepted
                            for k, accepted in constraints.items()
                            if accepted
                        )

                    rows = [r for r in rows if matches(r)]
            else:
                rows = sql(
                    "select * from annual where region=? and year=? and product!='Total goods'",
                    g,
                    yr,
                )
            if v not in ("comparison", "product", "regions"):
                if not q.partial:
                    rows = [
                        r
                        for r in rows
                        if r[metric] is not None
                        and (v != "opportunities" or r["imports"] is not None)
                    ]
                for r in rows:
                    r["quality"] = (
                        "Partial"
                        if r[metric] is None
                        or (v == "opportunities" and r["imports"] is None)
                        else "Reported"
                        if metric.startswith(
                            ("international", "domestic", "production")
                        )
                        else "Calculated"
                    )
        elif v == "domestic":
            metric = "amount"
            growth = "growth"
            if g == "Canada":
                raise ValueError("Choose a destination province or territory")
            origins = q.origins.split("|") if q.origins else REGIONS[1:]
            if q.detail:
                prod = ""
            rows = sql(
                """select a.*,if(b.amount>0,100*(a.amount/b.amount-1),null) as growth,
    if(w.domestic_imports>0,100*a.amount/w.domestic_imports,null) as share,w.hhi,w.coverage
    from routes a left join routes b on a.origin=b.origin and a.destination=b.destination and a.product=b.product and b.year=a.year-1 and (a.vintage=b.vintage or a.product='Total goods')
    left join annual w on a.year=w.year and a.destination=w.region and a.product=w.product
    where a.year=? and a.destination=? and a.origin in (select unnest(?)) and if(?='',a.product!='Total goods',a.product=?)""",
                yr,
                g,
                origins,
                prod,
                prod,
            )
            if prod:
                res["trend"] = sql(
                    "select year,origin,amount from routes where destination=? and product=? and year between ? and ? and origin in (select unnest(?)) and (vintage=? or product='Total goods') order by year",
                    g,
                    prod,
                    start,
                    yr,
                    origins,
                    vintage(yr),
                )
                res["matrix"] = sql(
                    "select origin,destination,amount from routes where year=? and product=? and origin in (select unnest(?))",
                    yr,
                    prod,
                    origins,
                )
        elif v == "consumption":
            sources[:] = ["households", "goods", "population"]
            metric = "per_capita" if q.capita else "amount"
            growth = "capita_growth" if q.capita else "growth"
            rows = sql(
                """select * from spending where region=? and year=? and basis=? and category not ilike '%adjusting entry%'""",
                g,
                yr,
                q.basis,
            )
            if not q.detail:
                rows = [
                    r for r in rows if r["category"] in t["households"]["categories"]
                ]
            res["trend"] = sql(
                "select * from spending where region=? and category=? and year between ? and ? and basis=? order by year",
                g,
                q.category,
                start,
                yr,
                q.basis,
            )
            res["summary"] = next((r for r in res["trend"] if r["year"] == yr), {})
        elif v == "indicators":
            metric = "amount"
            growth = "growth"
            rows = indicator(
                sql,
                t[source],
                source,
                g,
                yr,
                start,
                t[source]["default"] if q.category == HFCE else q.category,
                q.measure,
            )
            res["trend"] = list(rows)
            res["summary"] = rows[-1] if rows else {}
        elif v == "prices":
            metric = "amount"
            growth = "growth"
            rows = sql(
                """select a.REF_DATE as period,a."Products and product groups" as category,a.amount,a.UOM as base,a.VECTOR as vector,a.STATUS as flag,if(b.amount>0,100*(a.amount/b.amount-1),null) as growth from cpi a left join cpi b on a.VECTOR=b.VECTOR and a.year=b.year+1 and right(a.REF_DATE,2)=right(b.REF_DATE,2) and a.UOM=b.UOM where a.GEO=? and a.year between ? and ? and a."Products and product groups"=? order by period""",
                g,
                start,
                yr,
                q.category,
            )
            res["trend"] = rows
        elif v == "customs":
            metric = "amount"
            growth = "growth"
            if q.direction == "Re-export" and g != "Canada":
                raise ValueError("Re-exports are available only for Canada")
            data = sql(
                """with m as (select REF_DATE as period,year,"Principal trading partners" as partner,amount,VECTOR as vector,STATUS as flag
    from customs where GEO=? and Trade=? and "North American Product Classification System (NAPCS)"=? and year between ? and ?)
    select a.*,if(b.amount>0,100*(a.amount/b.amount-1),null) as growth,b.amount as prior from m a left join m b on a.partner=b.partner and b.year=a.year-1 and right(a.period,2)=right(b.period,2) order by a.period""",
                g,
                q.direction,
                q.commodity,
                min(start - 1, yr - 1),
                yr,
            )
            res["trend"] = [
                r
                for r in data
                if r["partner"] == (q.partner or "All countries") and r["year"] >= start
            ]
            rows = partner_totals(data, yr, q.month, res)
            if q.partner:
                rows = (
                    [r for r in rows if r["partner"] == q.partner]
                    if q.partner != "All countries"
                    else [res["summary"]]
                    if res["summary"]
                    else []
                )
        else:
            metric = "residual"
            growth = None
            rows = sql(
                "select * from gaps where region=? and year between ? and ?",
                g,
                start,
                yr,
            )
        if q.search:
            terms = q.search.lower().split("|")
            rows = [
                r
                for r in rows
                if any(
                    term.strip()
                    in " ".join(
                        str(r.get(k, ""))
                        for k in (
                            "product",
                            "region",
                            "category",
                            "origin",
                            "partner",
                            "flow",
                        )
                    ).lower()
                    for term in terms
                )
            ]
        for field, bound, sign in [
            (metric, q.minimum, 1),
            (metric, q.maximum, -1),
            (growth, q.growth, 1),
        ]:
            if bound is not None and field:
                rows = [
                    r
                    for r in rows
                    if r.get(field) is not None and sign * r[field] >= sign * bound
                ]
        key = q.sort or (
            "economic"
            if v == "opportunities"
            else "period"
            if v in ("prices", "indicators")
            else metric
        )
        if key == "growth" and growth:
            key = growth
        if rows and (key not in rows[0] or key in ("details", "history")):
            raise ValueError("Unknown ranking field")
        if q.sort == "growth" and not q.partial:
            rows = [r for r in rows if r.get(key) is not None]
        rows.sort(
            key=lambda r: (
                r.get("product", ""),
                r.get("region", ""),
                r.get("origin", ""),
                r.get("partner", ""),
            )
        )
        rows = sorted(
            (r for r in rows if r.get(key) is not None),
            key=lambda r: r[key],
            reverse=not q.ascending,
        ) + [r for r in rows if r.get(key) is None]
        if v == "prices" and g in REGIONS[-3:]:
            res["warnings"].append(
                "CPI is published for territorial capitals. No province-wide or territory-wide index is substituted."
            )
        if v in ("products", "product", "production", "opportunities") and yr in (
            2013,
            2014,
            2022,
        ):
            res["warnings"].append(
                "Product growth is undefined at this SUPC classification break."
            )
        if v == "indicators" and rows and res["summary"].get("amount") is None:
            res["warnings"].append(
                "Latest reference period has no published value for this series. Inspect the source flag."
            )
        res["undefined_reasons"] = {
            "growth": "Missing adjacent value, nonpositive prior value or classification break",
            "share": "No positive compatible total",
            "dependency": "Missing compatible provincial supply or incomplete flows",
            "imports": "Missing international or applicable domestic component",
            "exports": "Missing international or applicable domestic component",
            "hhi": "No positive total for compatible nonnegative routes",
            "per_capita": "No compatible positive population or expenditure unavailable",
            "scores": "No evidence for positively weighted criteria",
        }
        offset = (q.page - 1) * q.limit
        res.update(
            total=len(rows),
            metric=metric,
            growth_key=growth,
            rows=rows if export else rows[offset : offset + q.limit],
            sources=[t[k]["url"] for k in sources],
            attribution="Adapted from Statistics Canada, tables "
            + ", ".join(t[k]["id"] for k in sources)
            + f", reference through {yr}. This does not constitute an endorsement by Statistics Canada of this product.",
        )
        return res


def vintage(year):
    return (
        2022
        if year >= 2022
        else 2014
        if year >= 2014
        else 2013
        if year == 2013
        else 2010
    )


def partner_totals(data, yr, month, res):
    from collections import defaultdict

    group = defaultdict(list)
    for r in data:
        if r["year"] == yr and (not month or int(r["period"][-2:]) == month):
            group[r["partner"]].append(r)
    periods = [r["period"] for r in group.get("All countries", [])]
    if not periods:
        return []

    def aggregate(name, items):
        def total(k):
            return (
                sum(r[k] for r in items)
                if [r["period"] for r in items] == periods
                and all(r[k] is not None for r in items)
                else None
            )

        val = total("amount")
        prior = total("prior")
        return dict(
            partner=name,
            amount=val,
            months=len(items),
            first=periods[0],
            last=periods[-1],
            growth=100 * (val / prior - 1)
            if prior and prior > 0 and val is not None
            else None,
            vector=items[0]["vector"],
        )

    summary = aggregate("All countries", group.pop("All countries"))
    res["summary"] = summary
    rows = [aggregate(k, v) for k, v in group.items()]
    observed = sum(r["amount"] for r in rows if r["amount"] is not None)
    for r in rows:
        r["share"] = (
            100 * r["amount"] / summary["amount"]
            if r["amount"] is not None and (summary["amount"] or 0) > 0
            else None
        )
    summary["coverage"] = (
        100 * observed / summary["amount"] if (summary["amount"] or 0) > 0 else None
    )
    summary["hhi"] = (
        sum((r["amount"] / observed) ** 2 for r in rows if r["amount"] is not None)
        if observed > 0 and all((r["amount"] or 0) >= 0 for r in rows)
        else None
    )
    return rows
