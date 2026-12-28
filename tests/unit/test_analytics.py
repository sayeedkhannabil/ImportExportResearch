from decimal import Decimal as D

import polars as pl
import pytest
from pydantic import ValidationError

from analytics.commercial import WEIGHTS, Order, calculate, validate_weights, weighted
from analytics.explore import cagr, partner_totals, vintage
from pipelines.refresh import normalized


@pytest.mark.parametrize("scale", [1, 1000, 1000000])
def test_values(scale):
    frame = pl.DataFrame(
        {
            "VALUE": ["0", "12.5", "", "", "0", "", "", "1"],
            "STATUS": ["", "", "..", "x", "0s", "...", "F", "E"],
        }
    )
    actual = frame.select(normalized(scale)).to_series().to_list()
    assert actual == [0, D("12.5") * scale, None, None, None, None, None, scale]
    assert frame["STATUS"][2] != frame["STATUS"][3]


def test_growth_breaks_and_invalid_bases():
    assert vintage(2021) != vintage(2022)
    assert vintage(2022) == vintage(2023)
    for a, b, n in [
        (0, 123, 2),
        (-1, 1, 1),
        (None, 10, 1),
        (10, None, 2),
        (1, 2, 0),
        (10, -1, 2),
    ]:
        assert cagr(a, b, n) is None
    assert cagr(100, 121, 2) == pytest.approx(10)


def test_missing_periods_and_invalid_share():
    data = [
        dict(
            period="2025-0" + str(m),
            year=2025,
            partner=p,
            amount=0,
            prior=0,
            vector="v",
        )
        for p in ["All countries", "China"]
        for m in (1, 2)
    ]
    out = {}
    r = partner_totals(data[:-1], 2025, 0, out)[0]
    assert r["amount"] is r["growth"] is r["share"] is out["summary"]["hhi"] is None


def test_weights():
    validate_weights(WEIGHTS)
    with pytest.raises(ValueError):
        validate_weights(dict(WEIGHTS, Economic=dict(WEIGHTS["Economic"], Demand=35)))
    result = weighted({"a": 25, "b": 75}, {"a": 80})
    assert result == {
        "score": 80,
        "coverage": 25,
        "contributions": {"a": 20, "b": None},
    }
    assert weighted({"a": 100}, {})["score"] is None


def test_calculator_decimal_defaults_and_inputs():
    assert (
        calculate(Order(sale=15, purchase=8, quantity=100))["operating_profit"] == 700
    )
    r = calculate(
        Order(
            purchase="10.00",
            exchange="0.8",
            direction="Foreign per CAD",
            quantity=100,
            moq=150,
            freight=50,
            duty=10,
            brokerage=20,
            domestic=15,
            taxes=5,
            packaging=1,
            processing=".5",
            marketing=2,
            storage=100,
            fixed=100,
            returns=10,
            sale=30,
        )
    )
    assert r["inventory_cash"] == 1350 and r["landed_unit"] == D("13.50")
    assert (
        r["contribution_unit"] == 10
        and r["operating_profit"] == 800
        and r["break_even"] == 20
    )
    assert r["investment"] == 1850 and r["max_acquisition"] == 12
    assert "Order below MOQ" in r["flags"]
    r = calculate(Order(sale=0, purchase=0, quantity=1))
    assert r["roi"] is r["gross_margin"] is r["break_even"] is None
    with pytest.raises(ValidationError):
        Order(sale=1, purchase=1, quantity=0)
