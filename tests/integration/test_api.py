import csv
import io
import json

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine

from apps.api import main
from database.store import Base
from pipelines import refresh

client = TestClient(main.app)
headers = {"x-research": "local"}


def test_csv_and_paging():
    args = dict(view="products", year=2023, search="clothing", limit=1)
    r = client.get("/api/explore", params=args).json()
    rows = list(
        csv.DictReader(io.StringIO(client.get("/api/export", params=args).text))
    )
    assert len(rows) == r["total"] > 1 and len(r["rows"]) == 1
    assert all("clothing" in row["product"].lower() and row["sources"] for row in rows)
    assert int(rows[0]["imports"]) == r["rows"][0]["imports"]
    assert (
        rows[1]["product"]
        == client.get("/api/explore", params=dict(args, page=2)).json()["rows"][0][
            "product"
        ]
    )
    history = list(
        csv.DictReader(io.StringIO(client.get("/api/export?year=2023").text))
    )
    assert (
        int(
            next(
                r for r in history if r["series"] == "history" and r["year"] == "2023"
            )["balance"]
        )
        == -6208939000
    )


@pytest.fixture(autouse=True)
def isolated_store(monkeypatch, tmp_path):
    engine = create_engine("sqlite:///" + str(tmp_path / "test.db"))
    Base.metadata.create_all(engine)
    monkeypatch.setattr(main, "engine", engine)
    yield
    engine.dispose()


def test_research_and_scores():
    item = {
        "region": "Manitoba",
        "kind": "Product",
        "title": "Example",
        "payload": {
            "product": "Infant clothing [MPG31B002]",
            "capital": 3000,
            "notes": "Test",
            "ratings": {"Margin": 60},
        },
    }
    assert client.post("/api/research", json=item).status_code == 403
    saved = client.post("/api/research", json=item, headers=headers).json()
    assert client.get("/api/research").json()[0]["id"] == saved["id"]
    data = client.get("/api/explore?view=opportunities&search=infant").json()
    r = next(r for r in data["rows"] if r["product"] == item["payload"]["product"])
    assert r["commercial"] is not None and r["details"]["Commercial"]["coverage"] == 45
    assert not client.get(
        "/api/explore?view=opportunities&search=MPG31B002&budget=2500"
    ).json()["rows"]
    assert (
        client.delete("/api/research/" + saved["id"], headers=headers).status_code
        == 200
    )
    assert not client.get("/api/research").json()


def test_api_guards_and_customs():
    assert client.get("/api/explore?region=Unknown").status_code == 422
    assert (
        client.get("/api/explore?view=customs&direction=Re-export").status_code == 422
    )
    assert (
        client.get("/api/explore?view=comparison&selections=[1,2,3,4,5,6]").status_code
        == 422
    )
    r = client.get("/api/explore?view=customs&year=2023").json()
    assert len(r["rows"]) > 10 and 99 <= r["summary"]["coverage"] <= 101
    assert all(row["partner"] != "All countries" for row in r["rows"])
    assert (
        client.post(
            "/api/calculate",
            headers=headers,
            json={"purchase": 8, "quantity": 100, "sale": 15},
        ).json()["operating_profit"]
        == 700
    )


def test_failed_refresh_is_atomic(tmp_path, monkeypatch):
    old = refresh.manifest()
    monkeypatch.setattr(refresh, "DATA", tmp_path)
    refresh.atomic(tmp_path / "current.json", old)

    def fail(*args):
        raise ValueError("simulated source drift")

    monkeypatch.setattr(refresh, "acquire", fail)
    with pytest.raises(ValueError, match="source drift"):
        refresh.refresh()
    assert refresh.manifest() == old
    assert json.loads((tmp_path / "run.json").read_text())["status"] == "failed"


def test_offline_replay_same_snapshot(tmp_path, monkeypatch):
    import os
    import shutil

    source = refresh.DATA
    for folder in ["metadata", "raw", "parquet", "processed"]:
        (tmp_path / folder).mkdir()
    for name, info in refresh.manifest()["tables"].items():
        shutil.copyfile(
            source / "metadata" / (name + ".json"),
            tmp_path / "metadata" / (name + ".json"),
        )
        for k in ["file", "raw"]:
            dst = tmp_path / info[k]
            dst.parent.mkdir(exist_ok=True)
            os.link(source / info[k], dst)
    monkeypatch.setattr(refresh, "DATA", tmp_path)
    import analytics.build

    monkeypatch.setattr(analytics.build, "DATA", tmp_path)
    refresh.refresh(True)
    first = refresh.manifest()
    refresh.refresh(True)
    assert (
        first == refresh.manifest()
        and len(list((tmp_path / "processed").iterdir())) == 1
    )
    assert len(list((tmp_path / "parquet").glob("*.parquet"))) == len(refresh.SOURCES)


def test_fact_lookup():
    response = client.get(
        "/api/lookup", params={"question": "What was the 2023 Manitoba trade balance?"}
    )
    answer = response.json()["answers"][0]
    assert answer["value"] == -6208939000
    assert (
        answer["source"].endswith("1210010101") and answer["confidence"] == "Calculated"
    )
    assert not client.get(
        "/api/lookup", params={"question": "Who is the cheapest supplier?"}
    ).json()["answers"]


@pytest.mark.parametrize(
    "feed",
    [
        "retail",
        "wholesale",
        "manufacturing",
        "business",
        "counts",
        "income",
        "gdp",
        "freight",
    ],
)
def test_indicator_coverage(feed):
    args = {
        "view": "indicators",
        "feed": feed,
        "region": "Canada" if feed == "freight" else "Manitoba",
    }
    data = client.get("/api/explore", params=args).json()
    assert data["total"] > 0 and len({r["period"] for r in data["rows"]}) == len(
        data["rows"]
    )
    assert any(r["amount"] is not None for r in data["rows"])
    if feed == "freight":
        assert all(r["unit"] == "Index, 2021=100" for r in data["rows"])


def test_explicit_name_exclusions_and_attribution():
    query = {
        "view": "opportunities",
        "exclude": "truck|vehicle|petroleum|fuel|aircraft",
    }
    data = client.get("/api/explore", params=query).json()
    assert len(data["rows"]) > 0
    assert all(
        not any(word in r["product"].lower() for word in query["exclude"].split("|"))
        for r in data["rows"]
    )
    assert "Statistics Canada" in data["attribution"]
