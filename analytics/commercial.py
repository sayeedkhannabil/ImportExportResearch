"""Commercial inputs are explicitly researcher supplied. Never infer profits from imports."""

from bisect import bisect_right
from datetime import date
from decimal import ROUND_CEILING
from decimal import Decimal as D
from statistics import pstdev
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class Order(BaseModel):
    model_config = ConfigDict(
        extra="forbid", allow_inf_nan=False, validate_default=True
    )
    purchase: D = Field(ge=0)
    exchange: D = Field(default=1, gt=0)
    direction: Literal["CAD per foreign", "Foreign per CAD"] = "CAD per foreign"
    quantity: int = Field(gt=0)
    moq: int = Field(default=1, ge=0)
    freight: D = Field(default=0, ge=0)
    duty: D = Field(default=0, ge=0)
    brokerage: D = Field(default=0, ge=0)
    taxes: D = Field(default=0, ge=0)
    domestic: D = Field(default=0, ge=0)
    packaging: D = Field(default=0, ge=0)
    storage: D = Field(default=0, ge=0)
    processing: D = Field(default=0, ge=0)
    marketing: D = Field(default=0, ge=0)
    returns: D = Field(default=0, ge=0, le=100)
    sale: D = Field(ge=0)
    fixed: D = Field(default=0, ge=0)


def calculate(x: Order):
    q = x.quantity
    purchase = (
        x.purchase * x.exchange
        if x.direction == "CAD per foreign"
        else x.purchase / x.exchange
    )
    inventory = purchase * q + x.freight + x.duty + x.brokerage + x.taxes + x.domestic
    landed = inventory / q
    net = x.sale * (1 - x.returns / 100)
    gross = net - landed
    limit = gross - x.processing - x.packaging
    contribution = limit - x.marketing
    fixed = x.fixed + x.storage
    investment = inventory + fixed + q * (x.packaging + x.marketing)
    profit = (net - x.processing - x.packaging - x.marketing) * q - inventory - fixed

    def pct(n, d):
        return 100 * n / d if d > 0 else None

    flags = []
    if q < x.moq:
        flags.append("Order below MOQ")
    if contribution <= 0:
        flags.append("Nonpositive contribution. No finite break-even.")
    if not net:
        flags.append("Margins unavailable without net revenue.")
    if not investment:
        flags.append("ROI unavailable without investment.")
    return dict(
        inventory_cash=inventory,
        investment=investment,
        landed_unit=landed,
        gross_profit=gross * q,
        gross_margin=pct(gross, net),
        contribution_unit=contribution,
        contribution_margin=pct(contribution, net),
        break_even=int((fixed / contribution).to_integral_value(rounding=ROUND_CEILING))
        if contribution > 0
        else None,
        operating_profit=profit,
        roi=pct(profit, investment),
        max_acquisition=limit,
        flags=flags,
    )


WEIGHTS = {
    "Economic": {
        "Demand": 25,
        "Growth": 20,
        "Dependency": 20,
        "Stability": 15,
        "Concentration": 10,
        "Intensity": 10,
    },
    "Commercial": {
        "Margin": 25,
        "Capital fit": 20,
        "Competition": 15,
        "Logistics": 15,
        "Repeat purchase": 10,
        "Regulatory ease": 10,
        "Operations": 5,
    },
    "Evidence": {
        "Official source": 15,
        "Freshness": 10,
        "History": 10,
        "Classification fit": 10,
        "Completeness": 10,
        "Supplier quote": 15,
        "Competitor research": 10,
        "Customer validation": 20,
    },
}


def validate_weights(w):
    if w.keys() != WEIGHTS.keys():
        raise ValueError("Three score groups required")
    for k, v in w.items():
        if (
            not isinstance(v, dict)
            or v.keys() != WEIGHTS[k].keys()
            or any(type(x) not in [int, float] or not 0 <= x <= 100 for x in v.values())
            or abs(sum(v.values()) - 100) > 1e-6
        ):
            raise ValueError(k + " weights must be nonnegative and total 100")


def weighted(weights, criteria):
    contributions = {
        k: round(criteria[k] * v / 100, 4) if criteria.get(k) is not None else None
        for k, v in weights.items()
    }
    coverage = sum(v for k, v in weights.items() if criteria.get(k) is not None)
    return {
        "score": round(
            100 * sum(c for c in contributions.values() if c is not None) / coverage, 1
        )
        if coverage
        else None,
        "coverage": coverage,
        "contributions": contributions,
    }


def score(rows, weights, records, budget, model):
    validate_weights(weights)
    demands = sorted(
        r["supply_available"]
        for r in rows
        if r.get("supply_available") is not None and r["supply_available"] > 0
    )

    def clamp(x):
        return min(100, max(0, x))

    for r in rows:
        note = records.get((r["region"], r["product"]), {})
        history = r.pop("history", None) or []
        demand = r.get("supply_available")
        growth = r.get("demand_growth")
        econ = {}
        if demand and demand > 0:
            econ["Demand"] = 100 * bisect_right(demands, demand) / len(demands)
        if growth is not None:
            econ["Growth"] = clamp(50 + 2 * growth)
        if r.get("dependency") is not None:
            econ["Dependency"] = clamp(r["dependency"])
        if len(history) >= 3 and min(history) > 0:
            econ["Stability"] = clamp(
                100 - 200 * pstdev(history) / (sum(history) / len(history))
            )
        if r.get("hhi") is not None and 99 <= (r.get("coverage") or 0) <= 101:
            econ["Concentration"] = 100 * (
                r["hhi"] if model == "Import substitution" else 1 - r["hhi"]
            )
        if r.get("intensity") is not None:
            econ["Intensity"] = clamp(r["intensity"] * 50)
        commercial = {
            k: clamp(float(v))
            for k, v in note.get("ratings", {}).items()
            if v is not None and v != ""
        }
        capital = note.get("capital")
        if capital is not None:
            commercial["Capital fit"] = (
                100 if capital <= budget else 100 * budget / capital
            )
        quality = {
            "Official source": 100,
            "Freshness": clamp(100 - 20 * (date.today().year - r["year"])),
            "History": min(len(history) * 20, 100),
            "Completeness": 25
            * sum(
                r[k] is not None
                for k in ["imports", "exports", "production", "supply_available"]
            ),
        }
        for k, field in [
            ("Supplier quote", "quote"),
            ("Competitor research", "competitor"),
            ("Customer validation", "validation"),
            ("Classification fit", "fit"),
        ]:
            evidence_type = {
                "quote": "Supplier",
                "competitor": "Competitor",
                "validation": "Interview",
            }.get(field)
            checked = any(
                o["kind"] == evidence_type
                and o["checked"]
                and (not o.get("expires") or o["expires"] >= date.today().isoformat())
                for o in note.get("observations", [])
            )
            if checked or note.get(field, "").strip():
                quality[k] = 100
        detail = {
            g: weighted(weights[g], criteria)
            for g, criteria in zip(WEIGHTS, [econ, commercial, quality])
        }
        r.update(
            {k.lower(): s["score"] for k, s in detail.items()},
            capital=capital,
            details=detail,
            model=model,
            stage=note.get("stage", "Discovered"),
            confidence="Provisional"
            if any(s["coverage"] < 100 for s in detail.values())
            else "Estimated",
        )
