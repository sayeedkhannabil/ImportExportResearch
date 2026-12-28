"""A series is one exact category and measure within an independent cube."""

NAICS = "North American Industry Classification System (NAICS)"
# Source ID, CSV dimensions, scalar, category, measure, default category
CUBES = {
    "retail": (
        "20100056",
        [NAICS, "Sales", "Adjustments"],
        "thousands",
        NAICS,
        "Sales",
        "Retail trade [44-45]",
    ),
    "wholesale": (
        "20100074",
        [NAICS, "Adjustments"],
        "thousands",
        NAICS,
        "Adjustments",
        "Wholesale trade [41]",
    ),
    "manufacturing": (
        "16100048",
        ["Principal statistics", "Seasonal adjustment", NAICS],
        "thousands",
        NAICS,
        "Seasonal adjustment",
        "Manufacturing [31-33]",
    ),
    "business": (
        "33100270",
        ["Industry", "Business dynamics measure"],
        "units",
        "Industry",
        "Business dynamics measure",
        "Business sector industries [T004]",
    ),
    "counts": (
        "33101174",
        ["Employment size", NAICS],
        "units",
        NAICS,
        "Employment size",
        "Total, all industries [1]",
    ),
    "income": (
        "36100224",
        ["Estimates"],
        "millions",
        "Estimates",
        None,
        "Household disposable income",
    ),
    "gdp": (
        "36100711",
        ["Prices", NAICS],
        "millions",
        NAICS,
        "Prices",
        "All industries [T001]",
    ),
    "freight": (
        "18100281",
        [NAICS],
        "units",
        NAICS,
        None,
        "Truck transportation [484]",
    ),
}
MONTHLY = {
    "cpi",
    "customs",
    "freight",
    "retail",
    "wholesale",
    "manufacturing",
    "business",
}

CUBES.update(
    {
        "capacity": (
            "16100012",
            [NAICS, "Principal statistics"],
            "units",
            NAICS,
            "Principal statistics",
            "Manufacturing [31-33]",
        ),
        "inputs": (
            "12100100",
            ["Country Code", "Value added exports variable", "Industry", "Aggregation"],
            "thousands",
            "Industry",
            "Value added exports variable",
            "Total industries",
        ),
    }
)
MONTHLY.add("capacity")


def editions(catalogue):
    import re

    result = {}
    for item in catalogue:
        match = re.fullmatch(
            r"Canadian Business Counts, with employees, (June|December) (\d{4})",
            item["cubeTitleEn"].strip(),
        )
        if match and int(match[2]) >= 2023:
            key = "counts" + match[2] + ("06" if match[1] == "June" else "12")
            pid = str(item["productId"])
            if not re.fullmatch(r"\d{8}", pid) or (
                key in result and result[key] != pid
            ):
                raise ValueError("Ambiguous employer edition")
            if pid != "33101174":
                result[key] = pid
    return result


for edition, pid in {
    "202306": "33100717",
    "202312": "33100806",
    "202406": "33100761",
    "202412": "33100764",
    "202506": "33101014",
    "202512": "33101095",
}.items():
    CUBES["counts" + edition] = (pid, *CUBES["counts"][1:])
