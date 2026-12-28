"""Version the finest CIMT grain. Never combine alternative HS levels or export concepts."""

import argparse
import csv
import fcntl
import json
import re
import shutil
import tempfile
import zipfile
from email.utils import parsedate_to_datetime
from pathlib import Path

import duckdb

from pipelines.refresh import DATA, atomic, curl, digest, now, read

ROOT = DATA / "customs"
CATALOGUE = "https://open.canada.ca/data/api/3/action/package_search?q=CIMT&rows=100"
BASE = "https://www150.statcan.gc.ca/n1/pub/71-607-x/2021004/zip/"
FLOWS = {"Imp": "Imports", "Dom_Exp": "Domestic exports", "Tot_Exp": "Total exports"}
DETAIL = {"Imp": "014", "Dom_Exp": "016", "Tot_Exp": "017"}


def catalogue(doc):
    links = {}
    for record in doc["result"]["results"]:
        for r in record["resources"]:
            url = r["url"]
            match = re.fullmatch(
                re.escape(BASE) + r"CIMT-CICM_(Imp|Dom_Exp|Tot_Exp)_(\d{4})\.zip", url
            )
            if match:
                links[(int(match[2]), match[1])] = url
    if not links:
        raise ValueError("CIMT catalogue format changed")
    return links


def archive(url, dest, cache=None, old=None):
    dest.mkdir(exist_ok=True, parents=True)
    with tempfile.TemporaryDirectory(dir=dest) as d:
        path = Path(d) / "file"
        header = Path(d) / "header"
        if cache and cache[0].is_file():
            shutil.copyfile(cache[0], path)
            shutil.copyfile(cache[1], header)
        else:
            args = (
                ["-H", "If-None-Match: " + old["etag"]]
                if old and old.get("etag")
                else []
            )
            code = curl(
                *args, "-D", str(header), "-o", str(path), "-w", "%{http_code}", url
            )
            if code == "304" and digest(DATA / old["raw"]) == old["sha256"]:
                return old
            if code != "200":
                raise ValueError("Incomplete response " + url)
        h = {
            line.split(": ", 1)[0].lower(): line.split(": ", 1)[1]
            for line in header.read_text().splitlines()
            if ": " in line
        }
        sha = digest(path)
        raw = dest / (sha + Path(url).suffix)
        if not raw.exists():
            path.replace(raw)
        if digest(raw) != sha:
            raise ValueError("Archive damaged " + url)
        return dict(
            url=url,
            raw=str(raw.relative_to(DATA)),
            sha256=sha,
            etag=h.get("etag"),
            retrieved=now(),
            published=parsedate_to_datetime(h["last-modified"]).date().isoformat()
            if "last-modified" in h
            else None,
        )


def transform(year, flow, info, folder):
    size = 10 if flow == "Imp" else 8
    with (
        tempfile.TemporaryDirectory(dir=folder) as d,
        zipfile.ZipFile(DATA / info["raw"]) as z,
        duckdb.connect(
            config={
                "threads": 3,
                "memory_limit": "1200MB",
                "temp_directory": d + "/spill",
            }
        ) as db,
    ):

        def member(pattern):
            matches = [n for n in z.namelist() if pattern.lower() in n.lower()]
            if len(matches) != 1:
                raise ValueError(f"Expected one {pattern} file")
            return matches[0]

        file = Path(d) / "detail.csv"
        with z.open(member("ODPFN" + DETAIL[flow] + "_")) as f, file.open("wb") as w:
            shutil.copyfileobj(f, w)
        columns = [
            "period",
            "hs",
            "country",
            "province",
            "state",
            "amount",
            "qty",
            "unit",
        ]
        header = [
            "YearMonth",
            "HS" + str(size),
            "Country",
            "Province",
            "State",
            "Value",
            "Quantity",
            "Unit of Measure",
        ]
        if flow == "Tot_Exp":
            columns.remove("province")
            header.remove("Province")
        with file.open(encoding="utf-8-sig") as f:
            if [s.split("/")[0] for s in next(csv.reader(f))] != header:
                raise ValueError("Unexpected HS fields")
        db.read_csv(
            str(file), header=True, all_varchar=True, names=columns
        ).create_view("src")
        for dim, pattern in [
            ("codes", f"HS{size}Desc"),
            ("places", "CtyDesc"),
            ("units", "UOMDesc"),
            ("provinces", "ProvDesc"),
        ]:
            rows = []
            if any(pattern.lower() in n.lower() for n in z.namelist()):
                raw_metadata = z.read(member(pattern))
            elif dim != "codes":
                index = read(ROOT / "index.json", {})
                dictionary = index[max(k for k in index if k.endswith("-Imp"))]
                info["dictionaries"] = dictionary["sha256"]
                with zipfile.ZipFile(DATA / dictionary["raw"]) as ref:
                    raw_metadata = ref.read(
                        next(n for n in ref.namelist() if pattern.lower() in n.lower())
                    )
            else:
                raise ValueError("No effective-dated HS descriptions")
            for line in raw_metadata.decode("cp1252", errors="replace").splitlines():
                if not line.strip():
                    continue
                code = (
                    line[3:5]
                    if dim == "provinces"
                    else line[: 10 if dim == "codes" else 3].strip()
                )
                lo, hi = line[11:17], line[18:24]
                if not (lo.isdigit() and hi.isdigit()):
                    raise ValueError("Invalid CIMT validity range")
                if lo[:4] <= str(year) <= hi[:4]:
                    offset = 29 if dim == "codes" else 25
                    rows.append(
                        (
                            code,
                            lo,
                            hi,
                            line[offset : offset + 82].strip(),
                            line[25:28].strip(),
                        )
                    )
            db.execute(
                f"create table {dim} (code varchar,lo varchar,hi varchar,label varchar,uom varchar)"
            )
            # Bulk insert small effective-dated dictionaries.
            db.execute(
                f"insert into {dim} select unnest(?),unnest(?),unnest(?),unnest(?),unnest(?)",
                list(zip(*rows)),
            )
        province = "'Canada'" if flow == "Tot_Exp" else "coalesce(p.label,s.province)"
        join = (
            ""
            if flow == "Tot_Exp"
            else "left join provinces p on province=p.code and period between p.lo and p.hi"
        )
        target = Path(d) / "result.parquet"
        db.execute(f"""copy (select period,hs,country,{province} as region,state,amount::bigint as amount,qty::bigint as quantity,unit,
            h.label as description,h.lo as valid_from,h.hi as valid_to,h.uom as declared_unit,c.label as partner,u.label as unit_name
            from src s left join codes h on hs=h.code and period between h.lo and h.hi
            left join places c on country=c.code and period between c.lo and c.hi
            left join units u on unit=u.code and period between u.lo and u.hi {join}) to '{target}' (format parquet,compression zstd)""")
        db.read_parquet(str(target)).create_view("facts")
        n, lo, hi, bad, missing = db.execute(
            """select count(*),min(period),max(period),count(*) filter(where amount is null or region is null or country is null or hs is null or not regexp_full_match(hs,?) or period is null or not regexp_full_match(period,?)),count(*) filter(where description is null or partner is null or unit_name is null or unit is distinct from declared_unit) from facts""",
            ["[0-9]{" + str(size) + "}", str(year) + "(0[1-9]|1[012])"],
        ).fetchone()
        if not n or bad or n != db.execute("select count(*) from src").fetchone()[0]:
            raise ValueError(f"CIMT coverage drift {n} rows, {bad} invalid")
        if db.execute(
            "select 1 from facts group by period,hs,country,region,state having count(*)>1 limit 1"
        ).fetchone():
            raise ValueError("Duplicate CIMT key")
        regions, partners, units = db.execute(
            "select list(distinct region order by region),list(distinct coalesce(partner,country) order by coalesce(partner,country)),list(distinct unit order by unit) from facts"
        ).fetchone()
        out = folder / (info["sha256"] + ".parquet")
        target.replace(out)
        return dict(
            info,
            year=year,
            flow=flow,
            first=lo,
            latest=hi,
            rows=n,
            unmatched=missing,
            regions=regions,
            partners=partners,
            units=units,
            file=str(out.relative_to(DATA)),
            parquet_hash=digest(out),
        )


def refresh(history=False, cache=None, offline=False):
    ROOT.mkdir(exist_ok=True, parents=True)
    with (ROOT / "lock").open("w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        index = read(ROOT / "index.json", {})
        if offline:
            for item in index.values():
                if any(
                    digest(DATA / item[k]) != item[h]
                    for k, h in [("raw", "sha256"), ("file", "parquet_hash")]
                ):
                    raise ValueError("Damaged customs partition")
            if not index:
                raise ValueError("Load CIMT online first")
            return
        doc = json.loads(
            (cache / "CIMT.json").read_text() if cache else curl(CATALOGUE)
        )
        links = catalogue(doc)
        latest = max(y for y, _ in links)
        for year in sorted({y for y, _ in links}, reverse=True):
            if year < latest - 1 and not history:
                continue
            new = {}
            for flow in FLOWS:
                url = links[year, flow]
                key = f"{year}-{flow}"
                old = index.get(key)
                if old and cache and (DATA / old["file"]).exists():
                    continue
                local = None
                if cache:
                    p = cache / "archive" / url.split("/")[-1]
                    local = (
                        (cache / (flow + ".zip"), cache / (flow + ".h"))
                        if year == latest
                        else (p, Path(str(p) + ".h"))
                    )
                info = archive(url, ROOT / "raw", local, old)
                if (
                    old
                    and info["sha256"] == old["sha256"]
                    and digest(DATA / old["file"]) == old["parquet_hash"]
                ):
                    continue
                print(key, flush=True)
                item = transform(year, flow, info, ROOT)
                if old and (
                    old["latest"] > item["latest"] or old["first"] < item["first"]
                ):
                    raise ValueError("CIMT coverage regressed")
                atomic(ROOT / (info["sha256"] + ".json"), item)
                new[key] = item
            if new:
                index.update(new)
                atomic(ROOT / "index.json", index)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--history", action="store_true")
    parser.add_argument("--offline", action="store_true")
    parser.add_argument("--cache", type=Path)
    refresh(**vars(parser.parse_args()))
