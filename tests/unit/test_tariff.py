from datetime import datetime

import pytest

from pipelines.tariff import schedule

FIXED = [
    "TARIFF",
    "EFF_DATE_DESC",
    "CHANGE_DESC",
    "EFF_DATE_RATE",
    "CHANGE_RATE",
    "SUB_CHAP",
    "DESC1",
    "DESC2",
    "DESC3",
    "FOOTNOTE",
    "UOM",
]


def sheet(**columns):
    day = datetime(2026, 12, 1)
    item = ["0101.21.00", day, "0", day, "1", "", "Horses", "Pure-bred", "", "", ""]
    line = ["0101.21.00.00", day, "0", None, "", "", "Animals", "", "", "", "NMB"]
    return [
        (*FIXED, *columns),
        (*item, *columns.values()),
        (*line, *[""] * len(columns)),
    ]


@pytest.mark.parametrize("trailing", [{"CAD": "", "row_id": "3"}, {"row_id": "3"}, {}])
def test_last_treatment_survives_trailing_column_changes(trailing):
    rows = sheet(MFN="5%", GT="35%", CPUKT="Free", IDT="2%", **trailing)
    rates, lines = schedule(rows, {"MFN", "CPUKT", "IDT"})
    assert rates["01012100"] == dict(
        description="Horses Pure-bred",
        effective="2026-12-01",
        footnote="",
        rates={"MFN": "5%", "GT": "35%", "CPUKT": "Free", "IDT": "2%"},
    )
    assert lines == {"0101210000": "Animals"}


def test_missing_or_empty_treatment_stops_the_import():
    with pytest.raises(ValueError, match="missing columns: IDT"):
        schedule(sheet(MFN="5%", GT="35%", row_id="3"), {"MFN", "IDT"})
    with pytest.raises(ValueError, match="without rates: IDT"):
        schedule(sheet(MFN="5%", GT="35%", IDT="", row_id="3"), {"MFN", "IDT"})
