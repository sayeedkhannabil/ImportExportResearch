import csv
import io
import zipfile

import pytest

from analytics.explore import HFCE, Query, connect, explore
from pipelines.refresh import DATA, REGIONS, manifest

BENCHMARK = {
    "international_imports": 22262420000,
    "international_exports": 14043638000,
    "domestic_imports": 13347699000,
    "domestic_exports": 15357542000,
    "imports": 35610119000,
    "exports": 29401180000,
    "balance": -6208939000,
}


def test_original_snapshot_arithmetic():
    b = BENCHMARK
    assert b["international_imports"] + b["domestic_imports"] == b["imports"]
    assert b["international_exports"] + b["domestic_exports"] == b["exports"]
    assert b["exports"] - b["imports"] == b["balance"]


def test_official_zip_against_api_grain():
    meta = manifest()["tables"]["trade"]
    with zipfile.ZipFile(DATA / meta["raw"]) as z:
        with z.open(meta["id"] + ".csv") as f:
            raw = {
                r[3]: int(r[11]) * 1000
                for r in csv.reader(io.TextIOWrapper(f, encoding="utf-8-sig"))
                if r[0] == "2023" and r[1] == "Manitoba" and r[4] == "Total goods"
            }
    s = explore(Query(year=2023))["summary"]
    for key, value in BENCHMARK.items():
        assert s[key] == value
    assert s["international_imports"] == raw["International imports"]
    assert s["domestic_exports"] == raw["Interprovincial exports"]


def test_coverage_national_and_regions():
    rows = explore(Query(view="regions", year=2023))["rows"]
    assert set(r["region"] for r in rows) == set(REGIONS[1:])
    assert all(
        r["balance"] == r["domestic_balance"] + r["international_balance"] for r in rows
    )
    ca = explore(Query(region="Canada", year=2023))["summary"]
    assert ca["domestic_imports"] is ca["domestic_exports"] is None
    assert (
        ca["imports"] == ca["international_imports"]
        and ca["balance"] == ca["international_balance"]
    )
    assert ca["supply_available"] == sum(r["supply_available"] for r in rows)
    assert ca["dependency"] is None
    assert explore(Query(region="Canada", view="opportunities"))["total"] > 0


def test_no_overlap_and_price_basis():
    top = explore(Query(view="consumption", year=2023))
    cats = [r["category"] for r in top["rows"]]
    assert (
        "Food" not in cats
        and "Food and non-alcoholic beverages" in cats
        and HFCE not in cats
    )
    assert top["summary"]["amount"] == 52955000000
    assert top["summary"]["per_capita"] == pytest.approx(
        52955000000 / top["summary"]["population"]
    )
    assert (
        explore(Query(view="consumption", basis="2017 constant prices", year=2023))[
            "summary"
        ]["share"]
        is None
    )


def test_routes_and_residuals():
    routes = explore(
        Query(
            view="domestic",
            origins="Ontario|Quebec|Alberta",
            year=2023,
            detail=True,
            search="clothing|textile",
        )
    )["rows"]
    assert {r["origin"] for r in routes} == {"Ontario", "Quebec", "Alberta"}
    assert all(r["destination"] == "Manitoba" for r in routes)
    assert routes[0]["amount"] == 2401000 and routes[0]["origin"] == "Alberta"
    with connect() as (_, sql):
        assert not sql("select * from routes where origin=destination limit 1")
        assert (
            sql(
                "select residual from gaps where region='Manitoba' and year=2023 and flow='Interprovincial imports'"
            )[0]["residual"]
            == 79137000
        )
        assert not sql(
            "select * from annual where year in (2013,2014,2022) and product!=? and import_growth is not null limit 1",
            "Total goods",
        )


def test_partial_products_do_not_rank():
    rows = explore(Query(view="products", limit=500, year=2023))["rows"]
    full = explore(Query(view="products", partial=True, limit=500, year=2023))["rows"]
    assert len(full) > len(rows) > 100
    assert all(
        r["imports"] == r["domestic_imports"] + r["international_imports"] for r in rows
    )
    assert any(r["imports"] is None and r["quality"] == "Partial" for r in full)


def test_unchanged_data_scalar_and_confidentiality():
    with connect() as (_, sql):
        assert not sql(
            """select * from manufacturing where STATUS in ('x','F','..') and amount is not null limit 1"""
        )
        assert (
            sql("select count(*) n from manufacturing where SCALAR_FACTOR='units'")[0][
                "n"
            ]
            > 0
        )
        assert not sql(
            "select * from manufacturing where amount is not null and amount!=cast(nullif(VALUE,'') as decimal(24,4))*if(SCALAR_FACTOR='units',1,1000) limit 1"
        )
