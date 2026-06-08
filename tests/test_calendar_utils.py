from datetime import date, datetime
from zoneinfo import ZoneInfo

from newsrun_rates.calendar_utils import (
    is_korea_business_day,
    previous_business_day,
    resolve_kofia_valuation_source_date,
)


KST = ZoneInfo("Asia/Seoul")


def test_is_korea_business_day_normal_weekday():
    assert is_korea_business_day(date(2026, 6, 2)) is True


def test_is_korea_business_day_excludes_weekend():
    assert is_korea_business_day(date(2026, 6, 6)) is False


def test_is_korea_business_day_excludes_known_holiday():
    # 2026-06-03 is Local Election Day / 지방선거일 (manual override)
    assert is_korea_business_day(date(2026, 6, 3)) is False


def test_is_korea_business_day_excludes_national_holiday():
    # 2026-10-03 is National Foundation Day / 개천절 (from holidays.KR)
    assert is_korea_business_day(date(2026, 10, 3)) is False


def test_is_korea_business_day_excludes_liberation_day():
    # 2026-08-17 is substitute holiday for Liberation Day (8/15 falls on a Saturday)
    assert is_korea_business_day(date(2026, 8, 17)) is False


def test_previous_business_day_normal_weekday_after_holiday():
    # Thu 2026-06-04 should skip Wed 2026-06-03 holiday
    assert previous_business_day(date(2026, 6, 4)) == date(2026, 6, 2)


def test_previous_business_day_skips_weekend():
    # Monday 2026-06-01 should go back to Friday 2026-05-29
    assert previous_business_day(date(2026, 6, 1)) == date(2026, 5, 29)


def test_resolve_kofia_valuation_source_date_before_1800_kst_after_holiday():
    now = datetime(2026, 6, 4, 10, 9, tzinfo=KST)

    assert resolve_kofia_valuation_source_date(now) == date(2026, 6, 2)


def test_resolve_kofia_valuation_source_date_after_1800_kst_on_business_day():
    now = datetime(2026, 6, 4, 18, 1, tzinfo=KST)

    assert resolve_kofia_valuation_source_date(now) == date(2026, 6, 4)