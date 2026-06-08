from dataclasses import dataclass
from decimal import Decimal
import xml.etree.ElementTree as ET


def _text(node: ET.Element, tag: str) -> str:
    child = node.find(tag)
    if child is None or child.text is None:
        return ""
    return child.text.strip()


def parse_kofia_headlist(xml_text: str) -> dict[str, str]:
    """
    Parse getHeadList response.

    Returns:
        {
            "3월": "val1",
            "6월": "val2",
            ...
            "1년": "val4",
            "3년": "val8",
            "5년": "val10",
        }
    """
    root = ET.fromstring(xml_text)
    rows = root.findall(".//BISBndSrtPrcDayDTO")

    mapping = {}
    value_index = 1

    for row in rows:
        maturity = _text(row, "remainTrmCtgy")
        if maturity:
            mapping[maturity] = f"val{value_index}"
            value_index += 1

    return mapping


def parse_kofia_select_day(xml_text: str) -> list[dict[str, str]]:
    """
    Parse selectDay response into row dictionaries.
    """
    root = ET.fromstring(xml_text)
    rows = []

    for dto in root.findall(".//BISBndSrtPrcDayDTO"):
        row = {
            "largeCategoryMrk": _text(dto, "largeCategoryMrk"),
            "typeNmMrk": _text(dto, "typeNmMrk"),
            "creditRnkMrk": _text(dto, "creditRnkMrk"),
            "sigaBrnCd": _text(dto, "sigaBrnCd"),
            "koreanShotNm": _text(dto, "koreanShotNm"),
            "reportCompCd": _text(dto, "reportCompCd"),
        }

        for i in range(1, 21):
            row[f"val{i}"] = _text(dto, f"val{i}")

        rows.append(row)

    return rows


def extract_financial_bond_aaa(
    select_day_xml: str,
    headlist_xml: str,
    maturities: list[str] | None = None,
) -> dict[str, Decimal]:
    """
    Extract 금융채 AAA / 무보증 / 1Y, 3Y, 5Y from KOFIA valuation XML.
    """
    if maturities is None:
        maturities = ["1년", "3년", "5년"]

    maturity_to_field = parse_kofia_headlist(headlist_xml)
    rows = parse_kofia_select_day(select_day_xml)

    target_rows = [
        row
        for row in rows
        if row["largeCategoryMrk"] == "금융채 I(은행채)"
        and row["typeNmMrk"] == "무보증"
        and row["creditRnkMrk"] == "AAA"
        and row["sigaBrnCd"] == "5030110"
    ]

    if len(target_rows) != 1:
        raise ValueError(
            f"Expected exactly one 금융채 I(은행채)/무보증/AAA/5030110 row, "
            f"found {len(target_rows)}"
        )

    target = target_rows[0]
    result = {}

    for maturity in maturities:
        if maturity not in maturity_to_field:
            raise ValueError(f"Missing maturity in headlist: {maturity}")

        field = maturity_to_field[maturity]
        raw_value = target.get(field, "")

        if not raw_value:
            raise ValueError(f"Missing value for maturity {maturity} in field {field}")

        result[maturity] = Decimal(raw_value)

    return result


# ---------------------------------------------------------------------------
# KOFIA final quote parser
# ---------------------------------------------------------------------------

FINAL_QUOTE_TARGETS = {
    "3000": "국고채 3년",
    "3007": "국고채 5년",
    "3013": "국고채 10년",
    "3009": "회사채 AA-(무보증3년)",
}


@dataclass(frozen=True)
class KofiaFinalQuoteResult:
    item_code: str
    display_name: str
    korean_name: str
    english_name: str | None
    current: Decimal
    previous: Decimal
    change_value: Decimal
    change_bp: Decimal
    source_date: str | None


def _decimal_from_text(value: str) -> Decimal:
    cleaned = value.strip()

    if not cleaned:
        raise ValueError("Expected numeric value but got empty value")

    return Decimal(cleaned.replace(",", ""))


def parse_kofia_final_quote_list_day(
    xml_text: str,
    source_date: str | None = None,
) -> dict[str, KofiaFinalQuoteResult]:
    """
    Parse KOFIA final quotation yield listDay XML.

    Target item codes:
      3000 = 국고채권(3년)
      3007 = 국고채권(5년)
      3013 = 국고채권(10년)
      3009 = 회사채(무보증3년)AA-

    Observed field mapping:
      val1  = Korean name
      val4  = current / final quote yield
      val5  = change in percentage points
      val6  = previous
      val9  = English name
      val20 = item code
    """
    root = ET.fromstring(xml_text)

    results: dict[str, KofiaFinalQuoteResult] = {}

    for row in root.findall(".//BISComDspDatDTO"):
        item_code = _text(row, "val20")

        if item_code not in FINAL_QUOTE_TARGETS:
            continue

        korean_name = _text(row, "val1")
        english_name = _text(row, "val9")

        current = _decimal_from_text(_text(row, "val4"))
        previous = _decimal_from_text(_text(row, "val6"))
        change_value = _decimal_from_text(_text(row, "val5"))
        change_bp = change_value * Decimal("100")

        results[item_code] = KofiaFinalQuoteResult(
            item_code=item_code,
            display_name=FINAL_QUOTE_TARGETS[item_code],
            korean_name=korean_name,
            english_name=english_name or None,
            current=current,
            previous=previous,
            change_value=change_value,
            change_bp=change_bp,
            source_date=source_date,
        )

    missing = sorted(set(FINAL_QUOTE_TARGETS) - set(results))
    if missing:
        raise ValueError(f"Missing KOFIA final quote target item codes: {missing}")

    return results