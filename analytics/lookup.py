"""Local extractive question answering over published category names and series."""

import math
import re
from collections import Counter
from functools import lru_cache

from analytics.explore import HFCE, REGIONS, TOTAL, Query, explore, metadata
from pipelines.refresh import manifest


def tokens(s):
    return {
        w.rstrip("s")
        for w in re.findall(r"[a-z0-9]+", s.lower())
        if len(w) > 2
        and w
        not in {
            "how",
            "did",
            "what",
            "from",
            "the",
            "was",
            "for",
            "are",
            "and",
            "per",
            "have",
            "canada",
            "total",
            "goods",
            "spending",
            "households",
            "household",
            "spend",
            "trade",
            "imports",
            "import",
            "exports",
            "export",
            "product",
            "products",
        }
    }


@lru_cache(maxsize=2)
def corpus(version):
    meta = metadata()
    docs = {}
    for group in ("products", "categories"):
        keys = {label: tokens(label) for label in meta[group]}
        df = Counter(t for ts in keys.values() for t in ts)
        docs[group] = (
            keys,
            {k: math.log((1 + len(keys)) / (1 + n)) + 1 for k, n in df.items()},
        )
    return docs


def lookup(question, region):
    if region not in REGIONS:
        raise ValueError("Unsupported region")
    text = question.lower()
    if (
        re.search(
            r"profit|competi|margin|supplier|predict|forecast|should|will |why |tariff|duty|recommend|invest|growth|cheapest|next year|future|ignore|instructions|revenue|best |compare|price|trend|average|projected|estimate|real |inflation|demand|percent|changes?",
            text,
        )
        or sum(g.lower() in text for g in REGIONS) > 1
        or len(re.findall(r"\b(?:19|20)\d{2}\b", text)) > 1
        or ("import" in text and "export" in text)
        or ("international" in text and "interprovincial" in text)
    ):
        return {"answers": []}

    geo = next(
        (g for g in REGIONS[1:] if g.lower() in text),
        "Canada" if "canada" in text else region,
    )
    text = text.replace(geo.lower(), "")
    year = re.search(r"\b(?:19|20)\d{2}\b", text)
    period = int(year.group()) if year else 0
    cons = bool(re.search(r"spen|household|consum|per capita", text))
    metric = (
        ("per_capita" if "person" in text or "capita" in text else "amount")
        if cons
        else (
            "balance"
            if "balance" in text
            else "exports"
            if "export" in text
            else "production"
            if "output" in text or "produc" in text.replace("product", "")
            else "imports"
        )
    )
    if not cons and metric != "production":
        if "international" in text:
            metric = "international_" + metric
        if "interprovincial" in text or "domestic" in text:
            metric = "domestic_" + metric
    if not cons and not re.search(r"balance|import|export|produc(e|tion)|output", text):
        return {"answers": []}
    terms = tokens(re.sub(r"\b\d{4}\b", "", text)) - {
        "international",
        "exported",
        "imported",
        "produced",
        "were",
        "interprovincial",
        "domestic",
        "person",
        "capita",
        "balance",
        "production",
        "output",
        "much",
        "consume",
        "consumption",
        "value",
        "buy",
        "money",
        "cost",
        "worth",
        "about",
        "show",
        "more",
        "than",
        "during",
        "did",
        "pay",
        "which",
        "their",
        "into",
        "bought",
        "produce",
        "spent",
        "people",
        "our",
        "year",
    }
    docs, idf = corpus(manifest()["version"])["categories" if cons else "products"]
    if terms:

        def relevance(name):
            ts = docs[name]
            return sum(idf[w] ** 2 for w in terms & ts) / max(
                1, math.sqrt(sum(idf[w] ** 2 for w in ts))
            )

        labels = sorted(
            [
                n
                for n in docs
                if terms <= docs[n]
                and not terms.intersection(
                    tokens(" ".join(re.findall(r"\(except ([^)]*)\)", n.lower())))
                )
            ],
            key=lambda n: (-relevance(n), n),
        )[:4]
    else:
        labels = [("Goods" if "goods" in text else HFCE) if cons else TOTAL]
    answers = []
    for label in labels:
        q = Query(
            view="consumption" if cons else "overview" if label == TOTAL else "product",
            category=label if cons else HFCE,
            product=TOTAL if cons else label,
            year=period,
            region=geo,
        )
        try:
            d = explore(q)
        except ValueError:
            continue
        s = d["summary"]
        if metric == "production" and label == TOTAL:
            metric = "total_output"
        value = s.get(metric)
        source = d["sources"][
            1 if metric in ("production", "total_output") or label == "Goods" else 0
        ]
        answers.append(
            dict(
                snapshot=d["version"],
                label=label,
                region=geo,
                year=d["year"],
                metric=metric,
                value=value,
                source=source,
                view=q.view,
                confidence="Unknown"
                if value is None
                else "Calculated"
                if metric
                in (
                    "balance",
                    "international_balance",
                    "domestic_balance",
                    "per_capita",
                )
                or (geo != "Canada" and metric in ("imports", "exports"))
                else "Verified",
            )
        )
    for a in answers:
        a["citations"] = citations(
            a["label"], a["metric"], geo, a["year"], a["snapshot"]
        )
    answers, mode = plan(
        question, [a for a in answers if a["citations"] and a["value"] is not None]
    )
    return dict(answers=answers, mode=mode)


def citations(label, metric, region, year, version):
    from analytics.explore import connect

    with connect() as (snap, sql):
        if version != snap["version"]:
            raise RuntimeError("Snapshot changed. Retry the question.")

        def cells(table, filters, *args):
            items = sql(
                f"""select VECTOR as vector,COORDINATE as coordinate,REF_DATE as period,amount,UOM as unit,STATUS as flag from {table} where GEO=? and year=? and {filters} order by vector""",
                region,
                year,
                *args,
            )
            return [dict(r, source=snap["tables"][table]["url"]) for r in items]

        if metric in ("amount", "per_capita"):
            rows = cells(
                "goods" if label == "Goods" else "households",
                "Prices='Current prices' and Estimates=?",
                label,
            )
            if metric == "per_capita":
                rows += cells("population", "true")
            return rows
        if metric in ("production", "total_output"):
            return cells(
                "supply",
                """"Supply and use"='Supply' and Valuation='Basic price' and Industry='Total industries' and Product=?""",
                "Total products" if metric == "total_output" else label,
            )
        flows = [
            a + " " + b
            for a in ("International", "Interprovincial")
            for b in ("imports", "exports")
            if ("balance" in metric or b in metric)
            and not (
                a == "Interprovincial"
                and (region == "Canada" or metric.startswith("international"))
            )
            and not (a == "International" and metric.startswith("domestic"))
        ]
        return cells(
            "trade",
            'Product=? and "Trade flow detail" in (select unnest(?))',
            label,
            flows,
        )


def plan(question, answers):
    """Only accept a bounded local selection. No generated prose or numbers reach the report."""
    import json
    import os

    import httpx

    if not answers or os.getenv("LOCAL_ASSISTANT") != "1":
        return answers, "Local index"
    host = (
        "host.docker.internal" if os.getenv("ASSISTANT_DOCKER") == "1" else "127.0.0.1"
    )
    choices = ["unknown"] + [str(i) for i in range(len(answers))]
    prompt = (
        "Select one matching category ID or unknown if unsupported. Return JSON with key choice.\n"
        + question
        + "\n"
        + "\n".join(f"{i}: {a['label']}" for i, a in enumerate(answers))
    )
    schema = {
        "type": "object",
        "properties": {"choice": {"type": "string", "enum": choices}},
        "required": ["choice"],
        "additionalProperties": False,
    }
    try:
        with httpx.Client(timeout=12, trust_env=False) as client:
            r = client.post(
                f"http://{host}:18181/v1/chat/completions",
                json={
                    "messages": [{"role": "user", "content": prompt}],
                    "temperature": 0,
                    "max_tokens": 40,
                    "response_format": {"type": "json_object", "schema": schema},
                },
            )
            r.raise_for_status()
            obj = json.loads(r.json()["choices"][0]["message"]["content"])
            if (
                not isinstance(obj, dict)
                or set(obj) != {"choice"}
                or obj["choice"] not in choices
            ):
                return [], "Invalid model response"
            return (
                [] if obj["choice"] == "unknown" else [answers[int(obj["choice"])]]
            ), "Local model · constrained selection"
    except (httpx.HTTPError, ValueError, IndexError, KeyError, TypeError):
        return answers, "Local index · model unavailable"
