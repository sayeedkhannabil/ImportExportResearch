"""Compare the same period and coordinate. Store old and new values plus quality flags."""

import tempfile
import zipfile

import duckdb

from pipelines.customs import archive
from pipelines.refresh import DATA, atomic


def ledger(db, folder, previous, latest, through):
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / f"{previous}-{latest}.parquet"
    db.execute(
        """create or replace temp table differences as
        select coalesce(p.REF_DATE,f.REF_DATE) as period,coalesce(p.COORDINATE,f.COORDINATE) as coordinate,
        p.VECTOR as previous_vector,f.VECTOR as current_vector,p.VALUE as previous_value,f.VALUE as current_value,
        p.STATUS as previous_status,f.STATUS as current_status,p.UOM as previous_unit,f.UOM as current_unit,
        p.SCALAR_FACTOR as previous_scale,f.SCALAR_FACTOR as current_scale,
        case when p.VECTOR is null then 'added' when f.VECTOR is null then 'removed' else 'revised' end as change
        from prior p full join fresh f using(REF_DATE,COORDINATE) where coalesce(p.REF_DATE,f.REF_DATE)<=?
        and (p.VALUE is distinct from f.VALUE or p.STATUS is distinct from f.STATUS or p.UOM is distinct from f.UOM or p.SCALAR_FACTOR is distinct from f.SCALAR_FACTOR or p.VECTOR is null or f.VECTOR is null)""",
        [through],
    )
    db.table("differences").write_parquet(str(target.with_suffix(".tmp")))
    target.with_suffix(".tmp").replace(target)
    return db.execute("select count(*) from differences").fetchone()[0], target.name


def replay():
    root = DATA / "revisions"
    info = archive(
        "https://www150.statcan.gc.ca/n1/tbl/csv/16100015-eng.zip", root / "raw"
    )
    with (
        tempfile.TemporaryDirectory(dir=root) as tmp,
        zipfile.ZipFile(DATA / info["raw"]) as z,
        duckdb.connect() as db,
    ):
        f = z.extract("16100015.csv", tmp)
        db.read_csv(f, all_varchar=True).create_view("releases")
        dates = [
            r[0]
            for r in db.sql(
                """select distinct strptime(Release,'%B %d, %Y')::date as d from releases order by d desc limit 2"""
            ).fetchall()
        ][::-1]
        for view, day in zip(["prior", "fresh"], dates):
            # Release is the last dimension and deliberately changes the vector.
            db.execute(
                f"""create temp table {view} as select * replace(regexp_replace(COORDINATE,'[.][0-9]+$','') as COORDINATE) from releases where strptime(Release,'%B %d, %Y')::date=? and VALUE is not null""",
                [day],
            )
            if db.sql(
                f"select 1 from {view} group by REF_DATE,COORDINATE having count(*)>1"
            ).fetchone():
                raise ValueError("Ambiguous release coordinates")
        through = db.sql("select max(REF_DATE) from prior").fetchone()[0]
        n, file = ledger(db, root, *[d.strftime("%Y%m%d") for d in dates], through)
        if not n:
            raise ValueError("No revisions in replay")
        result = dict(
            info,
            previous=str(dates[0]),
            latest=str(dates[1]),
            through=through,
            rows=n,
            file=file,
        )
        atomic(root / "replay.json", result)
        return result


if __name__ == "__main__":
    print(replay())
