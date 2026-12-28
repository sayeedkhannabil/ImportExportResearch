"""Download immutable WDS releases. Only a validated manifest becomes visible."""

import argparse
import csv
import fcntl
import hashlib
import io
import json
import os
import subprocess
import tempfile
import traceback
import zipfile
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path

import duckdb
import polars as pl

from pipelines.indicators import CUBES, MONTHLY

ROOT = Path(__file__).resolve().parents[1]
DATA = Path(os.environ.get("DATA_DIR", ROOT / "data")).resolve()
REGIONS = [
    "Canada",
    "Newfoundland and Labrador",
    "Prince Edward Island",
    "Nova Scotia",
    "New Brunswick",
    "Quebec",
    "Ontario",
    "Manitoba",
    "Saskatchewan",
    "Alberta",
    "British Columbia",
    "Yukon",
    "Northwest Territories",
    "Nunavut",
]
SOURCES = {
    "trade": ("12100101", ["Trade flow detail", "Product"], "thousands"),
    "households": ("36100225", ["Prices", "Estimates"], "millions"),
    "goods": ("36100222", ["Prices", "Estimates"], "millions"),
    "population": ("17100005", ["Gender", "Age group"], "units"),
    "customs": (
        "12100175",
        [
            "Trade",
            "North American Product Classification System (NAPCS)",
            "Principal trading partners",
        ],
        "thousands",
    ),
    "cpi": ("18100004", ["Products and product groups"], "units"),
    "supply": (
        "36100478",
        ["Supply and use", "Valuation", "Industry", "Product"],
        "thousands",
    ),
}
SOURCES.update({k: v[:3] for k, v in CUBES.items()})
VERSION = "1"


def now():
    return datetime.now(timezone.utc).isoformat()


def read(path, default=None):
    return json.loads(path.read_text()) if path.exists() else default


def manifest():
    return read(DATA / "current.json", {})


def atomic(path, obj):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(obj, indent=2))
    tmp.replace(path)


def curl(*args):
    return subprocess.run(
        [
            "curl",
            "-fsSL",
            "--connect-timeout",
            "20",
            "--max-time",
            "1500",
            "--retry",
            "3",
            "--retry-all-errors",
            *args,
        ],
        capture_output=True,
        text=True,
        check=True,
    ).stdout


def acquire(pid, old, offline, stage):
    url = f"https://www150.statcan.gc.ca/n1/tbl/csv/{pid}-eng.zip"
    if offline and old:
        path = DATA / old["raw"]
        if digest(path) != old["sha256"]:
            raise ValueError("Archive hash mismatch " + str(path))
        return path, old
    if offline:
        path = DATA / "raw" / (pid + ".zip")
        headers = DATA / "metadata" / (pid + ".headers")
    else:
        wds = json.loads(
            curl(
                "https://www150.statcan.gc.ca/t1/wds/rest/getFullTableDownloadCSV/"
                + pid
                + "/en"
            )
        )
        if wds.get("object") != url:
            raise ValueError(f"Unexpected WDS response for {pid}: {wds}")
        path = stage / "download.zip"
        headers = stage / "headers"
        conditional = (
            ["-H", "If-None-Match: " + old["etag"]]
            if old.get("etag") and (DATA / old["raw"]).exists()
            else []
        )
        code = curl(
            *conditional, "-D", str(headers), "-o", str(path), "-w", "%{http_code}", url
        )
        if code == "304":
            if digest(DATA / old["raw"]) != old["sha256"]:
                raise ValueError("Cached archive damaged")
            return DATA / old["raw"], old
        if code != "200":
            raise ValueError("Incomplete download " + code)
    h = {
        k.lower(): v.strip()
        for line in headers.read_text().splitlines()
        if ": " in line
        for k, v in [line.split(": ", 1)]
    }
    sha = digest(path)
    raw = DATA / "raw" / pid / (sha + ".zip")
    raw.parent.mkdir(exist_ok=True)
    if not raw.exists():
        os.link(path, raw)
    elif digest(raw) != sha:
        raise ValueError("Existing archive is corrupt: " + str(raw))
    if not offline:
        path.unlink()
    return raw, dict(
        id=pid,
        download=url,
        raw=str(raw.relative_to(DATA)),
        sha256=sha,
        etag=h.get("etag"),
        retrieved=parsedate_to_datetime(h["date"]).isoformat(),
        published=parsedate_to_datetime(h["last-modified"]).date().isoformat(),
    )


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def normalized(scale):
    return pl.when(
        ~pl.col("STATUS").fill_null("").is_in(["x", "..", "...", "F", "<LOD", "0s"])
    ).then(pl.col("VALUE").replace("", None).cast(pl.Decimal(24, 4)) * scale)


def transform(name, raw, info, stage, db):
    pid, dimensions, scalar = SOURCES[name]
    with zipfile.ZipFile(raw) as z:
        meta = list(
            csv.reader(io.StringIO(z.read(pid + "_MetaData.csv").decode("utf-8-sig")))
        )
        title, identity, _, url, _, _, freq, start, end, *_ = meta[1]
        if identity != pid or freq != (
            "Monthly"
            if name in MONTHLY
            else "Semi-annual"
            if name.startswith("counts")
            else "Annual"
        ):
            raise ValueError("Metadata drift " + pid)
        file = Path(z.extract(pid + ".csv", stage))
    frame = pl.scan_csv(file, infer_schema=False)
    cols = [
        "REF_DATE",
        "GEO",
        "DGUID",
        *dimensions,
        "UOM",
        "UOM_ID",
        "SCALAR_FACTOR",
        "SCALAR_ID",
        "VECTOR",
        "COORDINATE",
        "VALUE",
        "STATUS",
        "SYMBOL",
        "TERMINATED",
        "DECIMALS",
    ]
    if frame.collect_schema().names() != cols:
        raise ValueError("Schema changed " + pid)
    expected = set(REGIONS)
    if name in CUBES:
        if name in ("manufacturing", "gdp"):
            expected.remove("Canada")
        if name in ("freight", "capacity"):
            expected = {"Canada"}
        frame = frame.with_columns(pl.col("GEO").str.strip_chars()).filter(
            pl.col("GEO").is_in(list(expected))
        )
        if name == "inputs":
            frame = frame.filter(
                pl.col("Country Code") == "Total of all countries",
                pl.col("Aggregation") == "Summary level",
                pl.col("Value added exports variable").is_in(
                    ["Imports of intermediate inputs", "Imports embodied in exports"]
                ),
            )
        if name == "retail":
            frame = frame.filter(pl.col("Adjustments") == "Unadjusted")
        if name in ("gdp", "income"):
            frame = frame.filter(pl.col("UOM") == "Dollars")
    if name == "goods":
        frame = frame.filter(
            pl.col("Estimates") == "Goods",
            pl.col("Prices").is_in(["Current prices", "2017 constant prices"]),
        )
    if name == "population":
        frame = frame.filter(
            pl.col("Gender") == "Total - gender", pl.col("Age group") == "All ages"
        )
    if name == "supply":
        frame = frame.filter(
            (
                (pl.col("Supply and use") == "Supply")
                & (pl.col("Valuation") == "Basic price")
            )
            | (
                (pl.col("Supply and use") == "Use")
                & (pl.col("Valuation") == "Purchaser price")
                & pl.col("Product").str.contains(r"\[(MPG|ENE|IMG)")
            )
        )
    scale = {"units": 1, "millions": 1000000, "thousands": 1000}[scalar]
    scalar_check = f"SCALAR_FACTOR is distinct from '{scalar}'"
    sql_scale = str(scale)
    if name == "manufacturing":
        scalar_check = "coalesce(SCALAR_FACTOR,'') not in ('thousands','units')"
        scale = pl.when(pl.col("SCALAR_FACTOR") == "units").then(1).otherwise(1000)
        sql_scale = "(case when SCALAR_FACTOR='units' then 1 else 1000 end)"
        scalar = "row-specific units or thousands"
    amount = normalized(scale)
    if name not in ("cpi", "freight", "capacity"):
        amount = amount.cast(pl.Int64)
    frame = frame.with_columns(
        amount.alias("amount"),
        pl.col("REF_DATE").str.slice(0, 4).cast(pl.Int32).alias("year"),
    )
    path = stage / (name + ".parquet")
    frame.sink_parquet(path, compression="zstd", row_group_size=80000)
    file.unlink()
    db.read_parquet(str(path)).create_view("candidate", replace=True)
    unit = (
        "UOM like '%=100'"
        if name == "cpi"
        else ("UOM='Persons'" if name == "population" else "UOM='Dollars'")
    )
    if name == "capacity":
        unit = "UOM='Percent'"
    if name == "business" or name.startswith("counts"):
        unit = "UOM='Number'"
    if name == "freight":
        unit = "UOM='Index, 2021=100'"
    if name in CUBES:
        _, _, _, category, measure, default = CUBES[name]

        def options(field):
            return [
                v[0]
                for v in db.execute(
                    f'select distinct "{field}" from candidate order by 1'
                ).fetchall()
            ]

        info.update(
            options=options(category),
            measures=options(measure) if measure else [],
            default=default,
            regions=sorted(expected),
        )
        if name.startswith("counts"):
            import re

            note = next(r[1] for r in meta if r and r[0] == "5" and len(r) == 2)
            code = re.search(r"20[0-9]{2}", note)
            if not code or not title.startswith(
                "Canadian Business Counts, with employees, "
            ):
                raise ValueError("Unknown NAICS edition " + pid)
            info.update(naics=code[0], edition=title.split(", ")[-1])
        if default not in info["options"]:
            raise ValueError("Missing headline " + name)
    n, missing, lo, hi, invalid, geos = (
        db.execute(f"""select count(*),count(*)-count(amount),min(REF_DATE),max(REF_DATE),
 count(*) filter(where {scalar_check} or not coalesce({unit},false) or VECTOR is null or COORDINATE is null or DGUID is null or
 coalesce(STATUS,'') not in ('','E','p','r','x','..','...','F','A','B','C','D','<LOD','0s') or (amount is not null and amount!=cast(nullif(VALUE,'') as decimal(24,4))*{sql_scale})),
 list(distinct GEO) from candidate""").fetchone()
    )
    if (
        invalid
        or not n
        or (name != "cpi" and expected - set(geos))
        or hi != end[: len(hi)]
    ):
        raise ValueError(
            f"{pid} coverage/units failed: {invalid} invalid, {hi} vs {end}, {expected - set(geos)}"
        )
    if db.execute(
        "select 1 from candidate group by REF_DATE,COORDINATE having count(*)>1 limit 1"
    ).fetchone():
        raise ValueError("Duplicate coordinates " + pid)
    if name == "trade":
        counts = db.execute(
            """select GEO,count(*) from candidate where Product='Total goods' and year=? and "Trade flow detail" in ('International imports','International exports','Interprovincial imports','Interprovincial exports') and amount is not null group by GEO""",
            [int(hi)],
        ).fetchall()
        if any(dict(counts).get(g, 0) < (2 if g == "Canada" else 4) for g in REGIONS):
            raise ValueError("Incomplete headline flows")
        codes = {r[2].strip("[]") for r in meta if len(r) > 4 and r[0] == "3"}
        if any(not any(c.startswith(p) for c in codes) for p in ("MPG", "ENE", "IMG")):
            raise ValueError("SUPC codes changed")
    if name == "households":
        info["categories"] = [
            r[1]
            for r in meta
            if len(r) > 4
            and r[0] == "3"
            and r[4] == "1"
            and "adjusting entry" not in r[1]
        ]
    dest = DATA / "parquet" / f"{name}-{info['sha256']}-{VERSION}.parquet"
    path.replace(dest)
    return dict(
        info,
        title=title,
        url=url,
        frequency=freq,
        first=lo,
        latest=hi,
        rows=n,
        missing=missing,
        fields=cols,
        scalar=scalar,
        file=str(dest.relative_to(DATA)),
        schema=VERSION,
        parquet_hash=digest(dest),
    )


def refresh(offline=False):
    for d in ("raw", "metadata", "parquet", "processed"):
        (DATA / d).mkdir(parents=True, exist_ok=True)
    with (DATA / "refresh.lock").open("w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        run = dict(start=now(), status="running", revisions={})
        current = manifest()
        tables = {}
        try:
            with (
                tempfile.TemporaryDirectory(dir=DATA) as tmp,
                duckdb.connect(
                    config={
                        "threads": 4,
                        "memory_limit": "2GB",
                        "temp_directory": tmp + "/spill",
                    }
                ) as db,
            ):
                from pipelines.indicators import editions

                if offline:
                    found = {
                        k: v["id"]
                        for k, v in current.get("tables", {}).items()
                        if k.startswith("counts") and k != "counts"
                    }
                else:
                    catalogue = curl(
                        "https://www150.statcan.gc.ca/t1/wds/rest/getAllCubesListLite"
                    )
                    found = editions(json.loads(catalogue))
                    (
                        DATA
                        / "metadata"
                        / ("catalogue-" + digest_bytes(catalogue.encode()) + ".json")
                    ).write_text(catalogue)
                for key, pid in found.items():
                    if key in SOURCES and SOURCES[key][0] != pid:
                        raise ValueError("Edition identifier changed " + key)
                    CUBES[key] = (pid, *CUBES["counts"][1:])
                    SOURCES[key] = CUBES[key][:3]
                for name, (pid, *_) in SOURCES.items():
                    run["step"] = name
                    atomic(DATA / "run.json", run)
                    print(name, flush=True)
                    old = current.get("tables", {}).get(name, {})
                    cache = read(DATA / "metadata" / (name + ".json"), {})
                    raw, info = acquire(pid, cache or old, offline, Path(tmp))
                    if (
                        cache.get("sha256") == info["sha256"]
                        and cache.get("schema") == VERSION
                        and (not name.startswith("counts") or "naics" in cache)
                        and (DATA / cache["file"]).exists()
                    ):
                        item = cache
                        actual = digest(DATA / item["file"])
                        if item.get("parquet_hash", actual) != actual:
                            raise ValueError("Parquet checksum failed for " + name)
                        item["parquet_hash"] = actual
                    else:
                        item = transform(name, raw, info, Path(tmp), db)
                    if old and (
                        item["latest"] < old["latest"] or item["first"] > old["first"]
                    ):
                        raise ValueError(
                            "History or latest period regressed for " + name
                        )
                    if old and old["sha256"] != item["sha256"]:
                        db.read_parquet(str(DATA / old["file"])).create_view(
                            "prior", replace=True
                        )
                        db.read_parquet(str(DATA / item["file"])).create_view(
                            "fresh", replace=True
                        )
                        from pipelines.revisions import ledger

                        count, filename = ledger(
                            db,
                            DATA / "revisions",
                            old["sha256"],
                            item["sha256"],
                            old["latest"],
                        )
                        run["revisions"][name] = count
                        run.setdefault("ledgers", {})[name] = filename
                    atomic(DATA / "metadata" / (name + ".json"), item)
                    tables[name] = item
                for k, item in tables.items():
                    if k.startswith("counts"):
                        ref = tables["counts"]
                        item["same_dimensions"] = all(
                            item[f] == ref[f]
                            for f in ("options", "measures", "regions", "naics")
                        )
                        atomic(DATA / "metadata" / (k + ".json"), item)
                from analytics.build import build

                snap = digest_bytes(
                    json.dumps(tables, sort_keys=True).encode()
                    + (ROOT / "analytics/build.py").read_bytes()
                )
                dest = DATA / "processed" / snap
                if dest.exists():
                    for required in (
                        "annual",
                        "gaps",
                        "routes",
                        "spending",
                        "output_data",
                    ):
                        if not (dest / (required + ".parquet")).is_file():
                            raise ValueError("Incomplete processed version " + snap)
                if not dest.exists():
                    run["step"] = "analytics"
                    atomic(DATA / "run.json", run)
                    output = Path(tmp) / "output"
                    output.mkdir()
                    build(db, tables, output)
                    output.replace(dest)
                new = dict(tables=tables, version=snap)
                atomic(DATA / "metadata" / (snap + ".json"), new)
                atomic(DATA / "current.json", new)
                run.update(status="success", version=snap, changed=current != new)
        except Exception as e:
            run.update(
                status="failed",
                error=str(e) + " " + str(getattr(e, "stderr", "") or ""),
            )
            traceback.print_exc()
            raise
        finally:
            run["end"] = now()
            atomic(DATA / "run.json", run)
            with (DATA / "history.jsonl").open("a") as f:
                f.write(json.dumps(run) + "\n")


def digest_bytes(b):
    return hashlib.sha256(b).hexdigest()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--offline", action="store_true")
    refresh(parser.parse_args().offline)
