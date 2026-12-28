"""Import a reviewed transcription with an unchanged Statistics Canada attachment."""

import argparse
import csv
import shutil
from pathlib import Path

from analytics.classification import ROOT, observations, validate
from analytics.explore import connect
from pipelines.refresh import atomic, digest, digest_bytes, now


def publish(year, region, metric, source, weights, reference):
    if not reference.strip():
        raise ValueError(
            "Statistics Canada release or correspondence reference required"
        )
    with connect() as (snap, sql):
        old, new = observations(sql, year, region, metric)
        with weights.open(encoding="utf-8-sig") as f:
            reader = csv.DictReader(f)
            if reader.fieldnames != ["before", "after", "weight"]:
                raise ValueError("Expected before,after,weight")
            rows = list(reader)
        validate(rows, old, new)
        trade_hash = snap["tables"]["trade"]["sha256"]
    version = digest_bytes(
        str(
            (
                year,
                region,
                metric,
                reference,
                digest(source),
                digest(weights),
                trade_hash,
            )
        ).encode()
    )
    dest = ROOT / version
    dest.mkdir(parents=True, exist_ok=True)
    for path, key in [(source, "official"), (weights, "allocations.csv")]:
        if not (dest / key).exists():
            shutil.copyfile(path, dest / key)
        if digest(path) != digest(dest / key):
            raise ValueError("Evidence hash mismatch")
    data = dict(
        year=year,
        region=region,
        metric=metric,
        source=reference,
        version=version,
        rows=rows,
        trade_hash=trade_hash,
        loaded=now(),
    )
    atomic(dest / "manifest.json", data)
    atomic(ROOT / f"{year}-{region}-{metric}.json", data)
    return version


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for k, t in [
        ("year", int),
        ("region", str),
        ("metric", str),
        ("source", Path),
        ("weights", Path),
        ("reference", str),
    ]:
        p.add_argument("--" + k, required=True, type=t)
    p.add_argument("--reviewed-official-weights", action="store_true", required=True)
    args = vars(p.parse_args())
    args.pop("reviewed_official_weights")
    print(publish(**args))
