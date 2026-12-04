"""Today's date for the farmers (Bangladesh, UTC+6, no daylight saving): the server's own clock may be UTC, which is
still 'yesterday' for the first six hours of a Bangladesh morning."""
from datetime import date, datetime, timedelta, timezone

BD_TZ = timezone(timedelta(hours=6), "Asia/Dhaka")


def bd_today() -> date:
    return datetime.now(BD_TZ).date()
