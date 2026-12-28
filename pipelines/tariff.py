"""Read the dated Canadian Customs Tariff and the matching country schedule."""

import re
from datetime import date
from urllib.parse import urljoin

from bs4 import BeautifulSoup
from openpyxl import load_workbook

from pipelines.customs import archive
from pipelines.refresh import DATA, atomic, digest, now, read

ROOT = DATA / "tariff"
BASE = "https://www.cbsa-asfc.gc.ca/trade-commerce/tariff-tarif/"


def schedule(rows, eligible):
    """Read columns by name. CBSA adds and removes columns within one edition."""
    rows = iter(rows)
    header = next(rows)
    column = {name: i for i, name in enumerate(header) if name}
    # The General Tariff applies by default, so no country lists it.
    treatments = eligible | {"GT"}
    descriptions = ("DESC1", "DESC2", "DESC3")
    required = {"TARIFF", "EFF_DATE_RATE", "FOOTNOTE", *descriptions} | treatments
    if missing := required - column.keys():
        raise ValueError(
            "Tariff schema changed, missing columns: " + ", ".join(sorted(missing))
        )
    treatments = [name for name in header if name in treatments]
    rates = {}
    lines = {}
    for row in rows:
        code = str(row[column["TARIFF"]]).replace(".", "")
        if not code.isdigit():
            continue
        text = [row[column[k]] for k in descriptions]
        if len(code) == 10:
            lines[code] = str(text[0])
        effective = row[column["EFF_DATE_RATE"]]
        if len(code) != 8 or not effective:
            continue
        if code in rates:
            raise ValueError("Duplicate tariff item " + code)
        rates[code] = dict(
            description=" ".join(str(v) for v in text if v),
            effective=effective.date().isoformat(),
            footnote=row[column["FOOTNOTE"]],
            rates={k: str(row[column[k]]) for k in treatments if row[column[k]]},
        )
    if empty := set(treatments) - {k for i in rates.values() for k in i["rates"]}:
        raise ValueError("Tariff treatments without rates: " + ", ".join(sorted(empty)))
    return rates, lines


def refresh(offline=False, year=None):
    year = year or date.today().year
    old = read(ROOT / "current.json", {})
    if offline:
        if not old or any(
            digest(DATA / i["raw"]) != i["sha256"] for i in old["sources"]
        ):
            raise ValueError("Missing or damaged tariff snapshot")
        return
    menu = archive(f"{BASE}{year}/menu-eng.html", ROOT)
    soup = BeautifulSoup((DATA / menu["raw"]).read_bytes(), "html.parser")
    titles = soup.select("h2.panel-title")
    version = (
        re.search(
            r"T(\d{4})(-\d+)?.*?(\d{4}-\d{2}-\d{2})",
            titles[0].get_text(" ", strip=True),
        )
        if titles
        else None
    )
    if not version or int(version[1]) != year:
        raise ValueError("Check current CBSA edition")
    suffix = version[2] or ""
    start = version[3]
    link = soup.find("a", href=re.compile(f"/01-99/01-99-{year}{suffix}-eng.xlsx$"))
    if not link:
        raise ValueError("Current tariff workbook unavailable")
    url = urljoin(menu["url"], link["href"])
    if not url.startswith(BASE):
        raise ValueError("Unexpected tariff host")
    excel = archive(url, ROOT)
    countries = archive(f"{BASE}{year}/html/countries-pays{suffix}-eng.html", ROOT)
    doc = BeautifulSoup((DATA / countries["raw"]).read_bytes(), "html.parser")
    origins = {}
    for row in doc.select("tr")[1:]:
        name, code, mfn, gpt, ldct, other = [
            c.get_text(" ", strip=True) for c in row.select("th,td")
        ]
        prefs = [
            k for k, v in zip(("MFN", "GPT", "LDCT"), (mfn, gpt, ldct)) if v == "yes"
        ]
        origins[name] = dict(code=code, eligible=prefs + re.findall("[A-Z]{2,}", other))
    book = load_workbook(DATA / excel["raw"], read_only=True, data_only=True)
    rates, lines = schedule(
        book.active.values, {t for o in origins.values() for t in o["eligible"]}
    )
    book.close()
    if len(origins) < 150 or len(rates) < 1000 or len(lines) < 1000:
        raise ValueError("Tariff coverage incomplete")
    data = dict(
        start=start,
        checked=now()[:10],
        edition="T" + str(year) + suffix,
        sources=[menu, excel, countries],
        origins=origins,
        items=rates,
        lines=lines,
    )
    atomic(ROOT / (excel["sha256"] + ".json"), data)
    atomic(ROOT / "current.json", data)


if __name__ == "__main__":
    refresh()
