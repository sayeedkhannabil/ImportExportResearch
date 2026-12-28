"""Standalone customs queries. A province is never inferred for total exports."""

import csv
import io
from datetime import date
from typing import Literal

import duckdb
from pydantic import BaseModel, Field

from pipelines.customs import FLOWS, ROOT
from pipelines.refresh import DATA, read
from pipelines.tariff import ROOT as TARIFF


class Selection(BaseModel):
    flow: Literal["Imp", "Dom_Exp", "Tot_Exp"] = "Imp"
    year: int = 0
    region: str = "Manitoba"
    partner: str = ""
    hs: str = Field("", pattern=r"^[0-9]{0,10}$")
    search: str = Field("", max_length=120)
    month: int = Field(0, ge=0, le=12)
    unit: str = ""
    minimum: int | None = None
    maximum: int | None = None
    min_qty: int | None = Field(None, ge=0)
    max_qty: int | None = Field(None, ge=0)
    page: int = Field(1, ge=1)


def menu():
    index = read(ROOT / "index.json", {})
    if not index:
        raise RuntimeError("Load customs data with python -m pipelines.customs")
    t = read(TARIFF / "current.json", {})
    return dict(
        years=sorted({i["year"] for i in index.values()}, reverse=True),
        flows=FLOWS,
        partitions=index,
        tariff={k: v for k, v in t.items() if k not in ("items", "lines")},
    )


def run(q, export=False):
    m = menu()
    item = m["partitions"].get(f"{q.year or m['years'][0]}-{q.flow}")
    if not item or q.region not in [*item["regions"], "Canada"]:
        raise ValueError("Unavailable geography or release")
    if len(q.hs) > (10 if q.flow == "Imp" else 8):
        raise ValueError("HS prefix too long for this direction")
    where, params = [], []
    for k, v in [
        ("region", q.region if q.region != "Canada" else ""),
        ("coalesce(partner,country)", q.partner),
        ("unit", q.unit),
        ("right(period,2)", f"{q.month:02}" if q.month else ""),
    ]:
        if v:
            where.append(k + "=?")
            params.append(v)
    if q.hs:
        where.append("starts_with(hs,?)")
        params.append(q.hs)
    if q.search:
        where.append("contains(lower(description),lower(?))")
        params.append(q.search)
    if (q.min_qty is not None or q.max_qty is not None) and q.unit in ("", "N/A"):
        raise ValueError("Select a physical unit for quantity limits")
    having = []
    for measure, lo, hi in [
        ("amount", q.minimum, q.maximum),
        ("quantity", q.min_qty, q.max_qty),
    ]:
        if lo is not None and hi is not None and lo > hi:
            raise ValueError("Minimum exceeds maximum")
        for op, val in [(">=", lo), ("<=", hi)]:
            if val is not None:
                having.append(measure + op + "?")
                params.append(val)
    with duckdb.connect(config={"threads": 3}) as db:
        db.read_parquet(str(DATA / item["file"])).create_view("facts")
        db.execute(
            f"""create temp table selected as with grouped as (
        select period,hs,description,country,coalesce(partner,country) as partner,unit,unit_name,valid_from,valid_to,
        sum(amount) as amount,case when bool_and(coalesce(unit=declared_unit and unit!='N/A' and quantity>=0 and unit_name is not null,false)) then sum(quantity) end as quantity,
        bool_and(coalesce(quantity>0,false)) as complete
        from facts where {" and ".join(where) or "true"} group by all)
        select * exclude(complete),case when complete and quantity>0 and amount>=0 then round(amount/quantity,6) end as unit_value from grouped where {" and ".join(having) or "true"}""",
            params,
        )
        order = " order by amount desc,period,hs,country,unit"
        if export:
            db.execute(
                "select *,? as geography,? as direction,? as source,? as snapshot,? as published from selected"
                + order,
                [
                    q.region,
                    FLOWS[q.flow],
                    item["url"],
                    item["sha256"],
                    item["published"],
                ],
            )
            from apps.api.main import safe

            out = io.StringIO()
            writer = csv.writer(out)
            writer.writerow([k[0] for k in db.description])
            while rows := db.fetchmany(2000):
                writer.writerows([safe(x) for x in r] for r in rows)
                yield out.getvalue()
                out.seek(0)
                out.truncate()
            return

        def rows(query):
            result = db.execute(query)
            return [
                dict(zip([k[0] for k in result.description], r))
                for r in result.fetchall()
            ]

        total, amount = db.execute(
            "select count(*),sum(amount) from selected"
        ).fetchone()
        yield dict(
            total=total,
            amount=amount,
            trend=rows(
                "select period,sum(amount) amount from selected group by period order by period"
            ),
            partners=rows(
                "select partner,sum(amount) amount from selected group by partner order by amount desc,partner limit 15"
            ),
            rows=rows(
                "select * from selected"
                + order
                + f" limit 50 offset {(q.page - 1) * 50}"
            ),
            source=item["url"],
            snapshot=item["sha256"],
        )


def tariff(code: str, origin: str, treatment: str, on: date, documented: bool):
    t = read(TARIFF / "current.json", {})
    if not t:
        raise RuntimeError("Load the CBSA schedule first")
    if not t["start"] <= on.isoformat() <= t["checked"]:
        raise ValueError("Date outside the verified tariff edition")
    if not documented:
        raise ValueError(
            "Confirm documentary origin evidence independently of the trading partner"
        )
    country = t["origins"].get(origin)
    if not country or treatment not in country["eligible"]:
        raise ValueError("Treatment not listed for this origin")
    item = t["items"].get(code[:8])
    if (
        not code.isdigit()
        or len(code) not in (8, 10)
        or not item
        or (len(code) == 10 and code not in t["lines"])
    ):
        raise ValueError("Unknown Canadian tariff item or suffix")
    if item["effective"] > on.isoformat() or treatment not in item["rates"]:
        raise ValueError("No applicable published rate for this selection")
    return dict(
        code=code,
        origin=origin,
        treatment=treatment,
        on=on,
        edition=t["edition"],
        description=item["description"],
        suffix=t["lines"].get(code),
        rate=item["rates"][treatment],
        effective=item["effective"],
        footnote=item["footnote"],
        sources=t["sources"],
    )
