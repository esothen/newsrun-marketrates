from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
import html
from typing import Dict
from urllib.parse import parse_qsl


TARGET_CURRENCIES = ["USD", "CNH", "JPY", "EUR"]


@dataclass(frozen=True)
class SmbsFxResult:
    currency: str
    current: Decimal
    previous: Decimal
    change_value: Decimal
    change_pct: Decimal
    source_date: str | None


def _to_decimal(value: str) -> Decimal:
    clean = value.strip().replace(",", "").replace("+", "")

    # SMBS sometimes returns .92 instead of 0.92
    if clean.startswith("."):
        clean = "0" + clean

    if clean.startswith("-."):
        clean = clean.replace("-.", "-0.", 1)

    return Decimal(clean)


def _parse_flash_params(flash_text: str) -> dict[str, str]:
    """
    SMBS Flash response looks like:

      ?test0=test&amp;updown=0&amp;USD=1,515.60&amp;updown1=0&amp;&amp;diff1=4.3...

    It is basically an HTML-escaped query string.
    """
    decoded = html.unescape(flash_text).strip()

    if decoded.startswith("?"):
        decoded = decoded[1:]

    # There can be duplicate/empty keys because response contains &&.
    pairs = parse_qsl(decoded, keep_blank_values=True)

    return {key: value for key, value in pairs if key}


def _currency_diff_key(params: dict[str, str], currency: str) -> str:
    """
    Find the diffN key paired with a currency.

    The Flash response order is:
      USD=... updown1=... diff1=...
      JPY=... updown2=... diff2=...
      EUR=... updown3=... diff3=...
      ...
      CNH=... updown9=... diff9=...

    parse_qsl preserves order in Python, so walk keys and find the next diff key.
    """
    keys = list(params.keys())

    if currency not in params:
        raise ValueError(f"SMBS Flash response missing currency={currency}")

    start_idx = keys.index(currency)

    for key in keys[start_idx + 1 :]:
        if key.lower().startswith("diff"):
            return key

    raise ValueError(f"Could not find diff key for currency={currency}")


def parse_smbs_flash(
    flash_text: str,
    source_date: str | None = None,
) -> Dict[str, SmbsFxResult]:
    params = _parse_flash_params(flash_text)

    results: Dict[str, SmbsFxResult] = {}

    for currency in TARGET_CURRENCIES:
        if currency not in params:
            raise ValueError(f"SMBS Flash response missing required currency={currency}")

        diff_key = _currency_diff_key(params, currency)

        current = _to_decimal(params[currency])
        change_value = _to_decimal(params[diff_key])

        previous = current - change_value

        if current <= 0:
            raise ValueError(f"Invalid current value for {currency}: {current}")

        if previous <= 0:
            raise ValueError(f"Invalid previous value for {currency}: {previous}")

        change_pct = current / previous - Decimal("1")

        results[currency] = SmbsFxResult(
            currency=currency,
            current=current,
            previous=previous,
            change_value=change_value,
            change_pct=change_pct,
            source_date=source_date,
        )

    return results