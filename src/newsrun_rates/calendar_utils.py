from __future__ import annotations

from datetime import date, datetime, time, timedelta
from functools import lru_cache
from zoneinfo import ZoneInfo

import holidays as holidays_lib


KST = ZoneInfo("Asia/Seoul")


# Ad-hoc Korean market closures NOT covered by holidays.KR (public holidays are handled above).
# Add a date here whenever KRX or the government announces an unscheduled closure
# (e.g. election days, special government-declared holidays).
#
# Maintenance: check these two sources each time an election or closure is announced:
#   NEC (election dates)  — https://www.nec.go.kr
#   KRX holiday calendar  — https://open.krx.co.kr  (search "시장 휴장일")
#
# Election day closures are declared by government decree, usually a few months in advance.
# Confirm the date against the KRX calendar before adding — KRX is authoritative for market closures.
_KOREA_EXTRA_HOLIDAYS: frozenset[date] = frozenset({
    date(2026, 6, 3),  # Local Election Day / 제9회 전국동시지방선거
})


@lru_cache(maxsize=10)
def _korea_holidays_for_year(year: int) -> frozenset[date]:
    standard: frozenset[date] = frozenset(holidays_lib.KR(years=year).keys())
    extra = frozenset(d for d in _KOREA_EXTRA_HOLIDAYS if d.year == year)
    return standard | extra


def normalize_to_kst(now: datetime | None = None) -> datetime:
    """
    Return a timezone-aware datetime in KST.

    If now is None, use current KST time.
    If now is naive, assume it is already KST.
    If now is timezone-aware, convert it to KST.
    """
    if now is None:
        return datetime.now(KST)

    if now.tzinfo is None:
        return now.replace(tzinfo=KST)

    return now.astimezone(KST)


def is_korea_business_day(d: date) -> bool:
    """
    Korea business-day helper.

    Excludes weekends, standard Korean public holidays (via holidays.KR),
    and ad-hoc exchange closures in _KOREA_EXTRA_HOLIDAYS (e.g. election days).
    """
    if d.weekday() >= 5:
        return False

    return d not in _korea_holidays_for_year(d.year)


def previous_business_day(d: date) -> date:
    """
    Return previous Korea business day before `d`.
    """
    d = d - timedelta(days=1)

    while not is_korea_business_day(d):
        d = d - timedelta(days=1)

    return d


def resolve_source_date_after_cutoff(
    cutoff: time,
    now: datetime | None = None,
) -> date:
    """
    Generic Korea source-date rule.

    If today is not a Korea business day:
        use previous Korea business day.

    If today is a Korea business day but current KST time is before cutoff:
        use previous Korea business day.

    If today is a Korea business day and current KST time is at/after cutoff:
        use today.

    This only resolves the expected source date. Validators should still compare
    this against the actual parsed source date from the source.
    """
    now = normalize_to_kst(now)
    today = now.date()

    if not is_korea_business_day(today):
        return previous_business_day(today)

    if now.time() < cutoff:
        return previous_business_day(today)

    return today


def resolve_kofia_freesis_equities_source_date(
    now: datetime | None = None,
) -> date:
    """
    Resolve expected source date for KOFIA FreeSIS KOSPI/KOSDAQ.

    Date rule:
        today_after_1530_kst

    Before 15:30 KST:
        use previous Korea business day.

    At/after 15:30 KST:
        use today if today is a Korea business day.
        otherwise use previous Korea business day.
    """
    return resolve_source_date_after_cutoff(time(15, 30), now)


def resolve_kofia_final_quote_source_date(
    now: datetime | None = None,
) -> date:
    """
    Resolve expected source date for KOFIA final quote rows.

    Date rule:
        today_after_1630_kst

    Used for:
    - 국고채 3년
    - 국고채 5년
    - 국고채 10년
    - 회사채 AA-(무보증3년)
    """
    return resolve_source_date_after_cutoff(time(16, 30), now)


def resolve_kofia_valuation_source_date(
    now: datetime | None = None,
) -> date:
    """
    Resolve expected source date for KOFIA valuation yield rows.

    Date rule:
        previous_business_day_if_before_1800_kst

    Before 18:00 KST:
        use previous Korea business day.

    At/after 18:00 KST:
        use today if today is a Korea business day.
        otherwise use previous Korea business day.
    """
    return resolve_source_date_after_cutoff(time(18, 0), now)


def resolve_smbs_source_date(
    now: datetime | None = None,
) -> date:
    """
    Resolve expected source date for SMBS FX rows.

    Date rule:
        today_after_0900_kst

    Before 09:00 KST:
        use previous Korea business day.

    At/after 09:00 KST:
        use today if today is a Korea business day.
        otherwise use previous Korea business day.
    """
    return resolve_source_date_after_cutoff(time(9, 0), now)


def resolve_source_date_by_rule(
    date_rule: str,
    now: datetime | None = None,
) -> date | None:
    """
    Resolve expected source date from config date_rule.

    Returns:
        date:
            For Korea-source date rules where this project can determine the
            expected source date.

        None:
            For sources where the client itself determines latest available data,
            such as FRED.

    Supported date rules:
    - today_after_0900_kst
    - today_after_1530_kst
    - today_after_1630_kst
    - previous_business_day_if_before_1800_kst
    - latest_available_us_business_day
    """
    if date_rule == "today_after_0900_kst":
        return resolve_smbs_source_date(now)

    if date_rule == "today_after_1530_kst":
        return resolve_kofia_freesis_equities_source_date(now)

    if date_rule == "today_after_1630_kst":
        return resolve_kofia_final_quote_source_date(now)

    if date_rule == "previous_business_day_if_before_1800_kst":
        return resolve_kofia_valuation_source_date(now)

    if date_rule == "latest_available_us_business_day":
        # FRED observations should be resolved inside the FRED client by taking
        # the latest and previous non-missing observations.
        return None

    raise ValueError(f"Unsupported date_rule: {date_rule}")


def parse_yyyymmdd(value: str) -> date:
    """
    Parse YYYYMMDD string into date.

    Example:
        "20260604" -> date(2026, 6, 4)
    """
    return datetime.strptime(value, "%Y%m%d").date()


def format_yyyymmdd(d: date) -> str:
    """
    Format date as YYYYMMDD.

    Example:
        date(2026, 6, 4) -> "20260604"
    """
    return d.strftime("%Y%m%d")


def parse_iso_date(value: str) -> date:
    """
    Parse ISO date string into date.

    Example:
        "2026-06-04" -> date(2026, 6, 4)
    """
    return date.fromisoformat(value)


def format_iso_date(d: date) -> str:
    """
    Format date as YYYY-MM-DD.

    Example:
        date(2026, 6, 4) -> "2026-06-04"
    """
    return d.isoformat()