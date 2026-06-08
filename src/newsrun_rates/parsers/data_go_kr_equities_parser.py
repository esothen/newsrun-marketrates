from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP


# Map data.go.kr idxNm values to internal item_code keys.
INDEX_NAME_MAP = {
    "코스피": "kospi",
    "코스닥": "kosdaq",
}


def _parse_decimal(value: str) -> Decimal:
    return Decimal(value.replace(",", "").strip())


def parse_data_go_kr_equities(data: dict) -> dict:
    """
    Parse KOSPI/KOSDAQ from data.go.kr getStockMarketIndex JSON response.

    Expected shape (simplified):
        {
          "response": {
            "header": {"resultCode": "00", "resultMsg": "NORMAL SERVICE."},
            "body": {
              "items": {
                "item": [
                  {
                    "basDt": "20260602",
                    "idxNm": "코스피",
                    "clpr": "2642.36",   // close
                    "vs": "-12.34",      // point change
                    "fltRt": "-0.46",   // percent change (no "%" suffix)
                    ...
                  },
                  {
                    "basDt": "20260602",
                    "idxNm": "코스닥",
                    "clpr": "742.15",
                    "vs": "8.23",
                    "fltRt": "1.12",
                    ...
                  }
                ]
              }
            }
          }
        }

    Returns:
        {
            "kospi": {
                "label": "코스피",
                "current": Decimal,
                "previous": Decimal,
                "point_change": Decimal,
                "pct_change": Decimal,   # percent-unit, e.g. Decimal("-0.46")
                "base_date": "20260602",
            },
            "kosdaq": { ... },
        }

    Raises ValueError if resultCode is not "00" or required items are missing.
    """
    try:
        response = data["response"]
        header = response["header"]
    except (KeyError, TypeError) as exc:
        raise ValueError(f"Unexpected data.go.kr response structure: {exc}") from exc

    result_code = header.get("resultCode", "")
    if result_code != "00":
        result_msg = header.get("resultMsg", "")
        raise ValueError(f"data.go.kr API error {result_code}: {result_msg}")

    try:
        items_raw = response["body"]["items"]["item"]
    except (KeyError, TypeError) as exc:
        raise ValueError(f"Missing items in data.go.kr response: {exc}") from exc

    # API returns a single dict instead of a list when only one record matches.
    if isinstance(items_raw, dict):
        items_raw = [items_raw]

    output: dict = {}

    for item in items_raw:
        idx_nm = item.get("idxNm", "").strip()
        item_key = INDEX_NAME_MAP.get(idx_nm)

        if item_key is None:
            continue

        try:
            clpr = _parse_decimal(item["clpr"])
            vs = _parse_decimal(item["vs"])
            flt_rt = _parse_decimal(item["fltRt"])
        except (KeyError, Exception) as exc:
            raise ValueError(f"Could not parse fields for {idx_nm}: {exc}") from exc

        previous = clpr - vs

        if previous <= 0:
            raise ValueError(f"{idx_nm} previous close invalid: {previous}")

        pct_change = flt_rt.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

        output[item_key] = {
            "label": idx_nm,
            "current": clpr,
            "previous": previous,
            "point_change": vs,
            "pct_change": pct_change,
            "base_date": item.get("basDt", ""),
        }

    return output
