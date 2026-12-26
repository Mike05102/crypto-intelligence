"""Keep an explicitly chart-only copy of verified, licensed closed-day observations."""
import gzip
import json
import math
from datetime import datetime
from pathlib import Path

from ci.sources import KEYHOLE_PRICE_SYMBOLS, SOURCES

ARCHIVE = Path('data/chart-history-archive.json.gz')
LIMIT = 90
DAY = 86400
MAX_BYTES = 2_000_000


def checked_record(symbol, record, now):
    """Reject unknown sources, unauthenticated times and non-finite or synthetic rows."""
    if symbol not in KEYHOLE_PRICE_SYMBOLS or not isinstance(record, dict):
        return None
    url = record.get('source_url')
    source = SOURCES.get(url, {}) if isinstance(url, str) else {}
    if (source.get('publisher') != 'CryptoKeyhole' or source.get('license') != 'CC BY 4.0'
            or source.get('title') != symbol.lower() + '.PriceUSD'
            or record.get('currency') != 'USD' or record.get('attribution') != source.get('attribution')
            or record.get('publisher') != source['publisher'] or record.get('license') != source['license']):
        return None
    try:
        retrieved = datetime.fromisoformat(record['retrieved_at'])
        if retrieved.tzinfo is None or retrieved > now:
            return None
        cutoff = retrieved.timestamp()
        rows = []
        for row in record['rows'][-LIMIT:]:
            end, close = row['end'], row['close']
            if (type(end) is not int or end <= 0 or end % DAY or end > cutoff
                    or (rows and end <= rows[-1]['end']) or type(close) not in (float, int)
                    or not math.isfinite(close) or close <= 0 or row.get('volume') is not None
                    or ('start' in row and row['start'] != end-DAY)):
                return None
            rows.append(dict(start=end-DAY, end=end, close=close, volume=None))
        if len(rows) < 2:
            return None
    except (KeyError, TypeError, ValueError, OverflowError, AttributeError):
        return None
    return dict(currency='USD', venue=None, source_url=url, attribution=source['attribution'],
                publisher=source['publisher'], license=source['license'], retrieved_at=record['retrieved_at'],
                rows=rows, display_only=True, archive_kind='saved_primary')


def merge(saved, observed, now):
    retained = {}
    for symbol in sorted(set(saved) | set(observed)):
        old = checked_record(symbol, saved.get(symbol), now)
        new = checked_record(symbol, observed.get(symbol), now)
        # A valid fresh upstream record wins. Do not throw away a newer final
        # close due to a partial response that ends earlier than the saved one.
        if old and new:
            retained[symbol] = max((old,new),
                key=lambda row: (row['rows'][-1]['end'], datetime.fromisoformat(row['retrieved_at'])))
        elif old or new:
            retained[symbol] = old or new
    return retained


def read(path=ARCHIVE):
    try:
        with gzip.open(path, 'rb') as handle:
            raw = handle.read(MAX_BYTES + 1)
        if len(raw) > MAX_BYTES:
            return {}
        archive = json.loads(raw)
        return archive['records'] if archive.get('version') == 1 and isinstance(archive.get('records'), dict) else {}
    except (OSError, EOFError, ValueError, AttributeError):
        return {}


def write(records, path=ARCHIVE):
    raw = json.dumps({'version':1,'records':records}, ensure_ascii=False,
                     allow_nan=False, sort_keys=True, separators=(',', ':')).encode()
    if len(raw) > MAX_BYTES:
        raise ValueError('Chart archive is larger than its configured limit')
    data = gzip.compress(raw, mtime=0)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)


def fallback(saved, primary, symbols, now):
    """Never insert preserved records in primary/research inputs or live prices."""
    return {symbol: record for symbol, row in saved.items()
            if symbol in symbols and symbol not in primary and (record := checked_record(symbol,row,now))}
