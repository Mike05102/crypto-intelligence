"""Commercially licensed historical candles with explicit currency and coverage."""
import csv
from datetime import date, datetime, time, timezone
from io import StringIO
from urllib.error import URLError

from ci.sources import MAKETO


def parse_maketo(body, now, *, window=None):
    from ci.market import numeric

    rows = []
    for item in csv.DictReader(StringIO(body.decode('utf-8-sig'))):
        start = int(datetime.combine(date.fromisoformat(item['date']), time(), timezone.utc).timestamp())
        close = numeric(item['close_usd'], price=True)
        low = numeric(item['low_usd'], price=True)
        high = numeric(item['high_usd'], price=True)
        if not low <= close <= high:
            raise ValueError('Close is outside the daily candle range')
        if start + 86400 <= now.timestamp():
            rows.append(dict(start=start, end=start + 86400, close=close, volume=None))
    if not rows or any(b['end'] <= a['end'] for a, b in zip(rows, rows[1:])):
        raise ValueError('Empty or unordered market series')
    recent = rows[-730:]
    if window is None:
        return recent
    start, end = window
    return [row for row in rows[:-730] if start <= row['end'] <= end] + recent


def collect_history(now, *, outcome_window=None):
    from ci.market import get

    try:
        body, retrieved = get(MAKETO, 21600)
        rows = parse_maketo(body, now, window=outcome_window)
    except (ValueError, KeyError, TypeError, URLError, TimeoutError):
        return {}
    return dict(BTC=dict(currency='USD', venue=None, source_url=MAKETO,
                         attribution='https://maketo.com/bitcoin/historical-returns', license='CC BY 4.0',
                         fetched_at=retrieved, retrieved_at=retrieved, rows=rows[-730:], outcome_rows=rows[:-730]))
