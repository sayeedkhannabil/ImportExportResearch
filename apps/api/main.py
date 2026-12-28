import csv
import io
import json
import subprocess
import sys
import uuid
from datetime import date
from typing import Annotated, Literal

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi import Query as Params
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse, StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from analytics import customs
from analytics.commercial import Order, calculate
from analytics.explore import Query, explore, metadata
from database.evidence import Observation
from database.store import Entry, Evidence, engine
from pipelines.refresh import DATA, REGIONS, ROOT, manifest, read

app = FastAPI(title="Northline · Canada Economic Intelligence")


@app.exception_handler(ValueError)
async def bad_input(request, exc):
    return JSONResponse({"detail": str(exc)}, status_code=422)


@app.exception_handler(RuntimeError)
async def not_ready(request, exc):
    return JSONResponse({"detail": str(exc)}, status_code=503)


@app.middleware("http")
async def local_writes(request: Request, call_next):
    if (
        request.method not in ("GET", "HEAD", "OPTIONS")
        and request.headers.get("x-research") != "local"
    ):
        return JSONResponse(
            {"detail": "Local application header required"}, status_code=403
        )
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    return response


@app.get("/api/meta")
def meta():
    return metadata()


@app.get("/api/status")
def status():
    history = DATA / "history.jsonl"
    return dict(
        run=read(DATA / "run.json", {}),
        monitor=read(DATA / "monitor.json", {}),
        heartbeat=read(DATA / "heartbeat.json", {}),
        replay=read(DATA / "revisions/replay.json", {}),
        history=[json.loads(x) for x in history.read_text().splitlines()[-30:]][::-1]
        if history.exists()
        else [],
        version=manifest().get("version"),
    )


@app.post("/api/refresh", status_code=202)
def refresh():
    with (DATA / "refresh.log").open("a") as log:
        p = subprocess.Popen(
            [sys.executable, "-m", "pipelines.monitor"],
            cwd=ROOT,
            stdout=log,
            stderr=log,
            start_new_session=True,
        )
    return {"pid": p.pid}


@app.post("/api/calculate")
def costs(order: Order):
    return calculate(order)


class Research(BaseModel):
    id: uuid.UUID | None = None
    kind: Literal["Product", "Comparison", "Scenario", "Search"]
    title: str = Field(min_length=1, max_length=300)
    region: str
    payload: dict


def entries():
    with Session(engine) as session:
        rows = list(session.scalars(select(Entry).order_by(Entry.updated.desc())))
        by_id = {r.id: r for r in rows}
        for e in session.scalars(
            select(Evidence).order_by(Evidence.observed.desc(), Evidence.id)
        ):
            by_id[e.research_id].payload.setdefault("observations", []).append(
                dict(e.detail, id=e.id, observed=e.observed.isoformat(), kind=e.kind)
            )
        return rows


@app.get("/api/research")
def research():
    return entries()


@app.post("/api/research")
def save(item: Research):
    if item.region not in REGIONS:
        raise ValueError("Unknown region")
    observations = None
    if item.kind == "Product":
        if "observations" in item.payload:
            from pydantic import TypeAdapter

            observations = TypeAdapter(list[Observation]).validate_python(
                item.payload.pop("observations")
            )
            if len({o.id for o in observations}) != len(observations):
                raise ValueError("Duplicate observation identifier")
        p = item.payload
        if not p.get("product"):
            raise ValueError("Product required")
        if p.get("capital") is not None and (
            type(p["capital"]) not in (int, float) or p["capital"] < 0
        ):
            raise ValueError("Invalid capital")
        for v in p.get("ratings", {}).values():
            if v not in (None, "") and not 0 <= float(v) <= 100:
                raise ValueError("Use ratings from 0 to 100")
    with Session(engine, expire_on_commit=False) as session:
        from datetime import datetime, timezone

        entry = Entry(
            id=str(item.id or uuid.uuid4()),
            kind=item.kind,
            title=item.title,
            region=item.region,
            payload=item.payload,
            updated=datetime.now(timezone.utc),
        )
        row = session.merge(entry)
        session.flush()
        if observations is not None:
            keys = [str(o.id) for o in observations]
            if session.scalar(
                select(Evidence.id).where(
                    Evidence.id.in_(keys), Evidence.research_id != row.id
                )
            ):
                raise ValueError("Evidence belongs to another product")
            session.execute(delete(Evidence).where(Evidence.research_id == row.id))
            session.add_all(
                Evidence(
                    id=str(o.id),
                    research_id=row.id,
                    observed=o.observed,
                    kind=o.kind,
                    detail=o.model_dump(
                        mode="json", exclude={"id", "observed", "kind"}
                    ),
                )
                for o in observations
            )
        session.commit()
        return jsonable_encoder(next(e for e in entries() if e.id == row.id))


@app.delete("/api/research/{key}")
def remove(key: uuid.UUID):
    with Session(engine) as session:
        row = session.get(Entry, str(key))
        if not row:
            raise HTTPException(404, "Record not found")
        session.execute(delete(Evidence).where(Evidence.research_id == row.id))
        session.delete(row)
        session.commit()
    return {"removed": str(key)}


def results(q, export=False):
    records = {}
    if q.view in ("opportunities", "comparison", "product"):
        for r in entries():
            if r.kind == "Product":
                records.setdefault((r.region, r.payload.get("product")), r.payload)
    return explore(q, records, export)


@app.get("/api/explore")
def query(q: Annotated[Query, Params()]):
    return results(q)


def safe(v):
    if isinstance(v, (dict, list)):
        return json.dumps(v, ensure_ascii=False)
    return (
        "'" + v
        if isinstance(v, str) and v.lstrip().startswith(("=", "+", "-", "@"))
        else v
    )


def download(rows, name):
    out = io.StringIO()
    writer = csv.writer(out)
    if rows:
        keys = list(dict.fromkeys(k for row in rows for k in row))
        writer.writerow(keys)
        for row in rows:
            writer.writerow(safe(row.get(k)) for k in keys)
    return Response(
        out.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="northline-{name}.csv"'},
    )


@app.get("/api/export")
def export(q: Annotated[Query, Params()]):
    data = results(q, True)
    attrs = dict(
        snapshot=data["version"],
        attribution=data["attribution"],
        sources=" | ".join(data["sources"]),
        selection=q.model_dump(exclude={"page", "limit"}),
        selected_region=q.region,
        reference_year=data["year"],
    )
    rows = data["rows"]
    if q.view == "overview":
        rows = [dict(series="history", **r) for r in data["trend"]] + [
            dict(series="ranking", **r) for r in rows
        ]
    return download([dict(r, **attrs) for r in rows], q.view)


@app.get("/api/evidence.csv")
def evidence_csv():
    return download(
        [
            dict(product=r.title, region=r.region, research_id=r.id, **e)
            for r in entries()
            for e in r.payload.get("observations", [])
            if r.kind == "Product"
        ],
        "evidence",
    )


@app.get("/api/research.csv")
def research_csv():
    return download(jsonable_encoder(entries()), "research")


@app.get("/api/lookup")
def search_evidence(
    question: Annotated[str, Params(min_length=3, max_length=240)],
    region: str = "Manitoba",
):
    from analytics.lookup import lookup

    return lookup(question, region)


@app.get("/api/hs/menu")
def hs_menu():
    return customs.menu()


@app.get("/api/hs")
def hs(q: Annotated[customs.Selection, Params()]):
    return next(customs.run(q))


@app.get("/api/hs.csv")
def hs_csv(q: Annotated[customs.Selection, Params()]):
    stream = customs.run(q, True)
    first = next(stream, "")

    def chunks():
        yield first
        yield from stream

    return StreamingResponse(
        chunks(),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="northline-hs.csv"'},
    )


@app.get("/api/tariff")
def tariff(code: str, origin: str, treatment: str, on: date, documented: bool = False):
    return customs.tariff(code, origin, treatment, on, documented)


@app.get("/api/crosswalk")
def crosswalk(
    year: int = 2022,
    region: str = "Manitoba",
    metric: str = "international_imports",
    csv_export: bool = False,
):
    from analytics.classification import diagnostics

    out = diagnostics(year, region, metric)
    if csv_export:
        rows = out.pop("rows")
        return download([dict(**row, **out) for row in rows], "crosswalk")
    return out


@app.get("/api/revisions/{filename}")
def revision_file(filename: str):
    import re

    import duckdb

    if (
        not re.fullmatch(
            r"(?:[0-9a-f]{64}-[0-9a-f]{64}|[0-9]{8}-[0-9]{8})[.]parquet", filename
        )
        or not (DATA / "revisions" / filename).is_file()
    ):
        raise HTTPException(404, "Unknown release pair")
    with duckdb.connect() as db:
        table = db.read_parquet(str(DATA / "revisions" / filename))
        keys = table.columns
        return download(
            [dict(zip(keys, row), release_pair=filename) for row in table.fetchall()],
            "revisions",
        )
