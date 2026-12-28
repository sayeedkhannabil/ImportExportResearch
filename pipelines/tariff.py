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
    rates = {}
    lines = {}
    book = load_workbook(DATA / excel["raw"], read_only=True, data_only=True)
    rows = iter(book.active.values)
    header = next(rows)
    if header[0] != "TARIFF" or header[11] != "MFN":
        raise ValueError("Tariff schema changed")
    for row in rows:
        code = str(row[0]).replace(".", "")
        if not code.isdigit():
            continue
        if len(code) == 10:
            lines[code] = str(row[6])
        if len(code) != 8 or not row[3]:
            continue
        if code in rates:
            raise ValueError("Duplicate tariff item " + code)
        rates[code] = dict(
            description=" ".join(str(v) for v in row[6:9] if v),
            effective=row[3].date().isoformat(),
            footnote=row[9],
            rates={k: str(v) for k, v in zip(header[11:-2], row[11:-2]) if v},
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
