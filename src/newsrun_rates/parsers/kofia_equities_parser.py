import re
from decimal import Decimal, ROUND_HALF_UP


INDEX_CODE_MAP = {
    "kospi": {
        "label": "KOSPI",
        "value_key": "idx11",
        "change_key": "idx11_f",
    },
    "kosdaq": {
        "label": "KOSDAQ",
        "value_key": "idx12",
        "change_key": "idx12_f",
    },
}


def parse_decimal(value: str) -> Decimal:
    return Decimal(value.replace(",", "").strip())


def extract_js_value(text: str, key: str) -> str:
    """
    Extract values from KOFIA JS object pattern:
        idx11:'8639.41'
        idx11_f:'-162.08'
    """
    pattern = rf"{re.escape(key)}\s*:\s*'([^']*)'"
    match = re.search(pattern, text)

    if not match:
        raise ValueError(f"Could not find {key} in KOFIA FreeSIS indexlist script")

    return match.group(1)


def parse_freesis_market_panel(raw: str) -> dict:
    """
    Parse KOSPI/KOSDAQ from KOFIA FreeSIS injected JS endpoint.

    Source shape:
        var indexlist={
            idx11:'8639.41',
            idx11_f:'-162.08',
            idx12:'1049.73',
            idx12_f:'23.7',
            ...
        };

    Interpretation:
        current = idxXX
        point_change = idxXX_f
        previous = current - point_change
        pct_change = point_change / previous * 100
    """

    output = {}

    for item_key, meta in INDEX_CODE_MAP.items():
        current_raw = extract_js_value(raw, meta["value_key"])
        change_raw = extract_js_value(raw, meta["change_key"])

        current = parse_decimal(current_raw)
        point_change = parse_decimal(change_raw)
        previous = current - point_change

        if previous <= 0:
            raise ValueError(
                f"{meta['label']} previous close invalid: {previous}"
            )

        pct_change = (point_change / previous * Decimal("100")).quantize(
            Decimal("0.01"),
            rounding=ROUND_HALF_UP,
        )

        output[item_key] = {
            "label": meta["label"],
            "current": current,
            "previous": previous,
            "point_change": point_change,
            "pct_change": pct_change,
        }

    return output