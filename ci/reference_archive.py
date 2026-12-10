"""Retain actual multi-venue USD reference observations at a bounded cadence."""
import json
from collections import Counter
from pathlib import Path

from ci.network_signals import timestamp
from ci.sources import SPECTRUM_LIVE

ARCHIVE = Path('data/reference-observations.json')
SLOT = 21600
SLOTS = 90 * 4
MAX_BYTES = 2 * 1024 * 1024


def read(path=ARCHIVE):
    if not path.exists():
        return []
    document = json.loads(path.read_text(encoding='utf-8'))
    if document['version'] != 1 or len(document['observations']) > SLOTS:
        raise ValueError('Invalid reference observation archive')
    return document['observations']


def append(rows, quotes, built_at):
    cutoff = timestamp(built_at)
    slot = cutoff // SLOT
    if any(timestamp(row['time']) // SLOT == slot for row in rows):
        return rows
    # A feed outage creates a gap. Use the source clock and keep the first
    # observation saved for the actual six-hour slot, even on reruns.
    active = {symbol: quote for symbol, quote in quotes.items()
              if quote['source_url'] == SPECTRUM_LIVE and
              0 <= cutoff - timestamp(quote['time']) <= 900 and timestamp(quote['time']) // SLOT == slot}
    if not active:
        return rows
    times = {quote['time'] for quote in active.values()}
    if len(times) != 1:
        raise ValueError('Mixed generation times in the same reference snapshot')
    retrieval = max((quote['retrieved_at'] for quote in active.values()), key=timestamp)
    row = dict(time=times.pop(), retrieved_at=retrieval,
               prices={symbol: [quote['amount_usd'], quote['venues']] for symbol, quote in sorted(active.items())})
    retained = [item for item in rows if timestamp(item['time']) // SLOT > slot - SLOTS]
    return sorted([*retained, row], key=lambda item: timestamp(item['time']))


def coverage(rows):
    return dict(first=rows[0]['time'] if rows else None, latest=rows[-1]['time'] if rows else None,
                slots=len(rows), slot_hours=6, source_url=SPECTRUM_LIVE,
                by_asset=dict(Counter(symbol for row in rows for symbol in row['prices'])))


def last_saved(rows, current, symbols, built_at):
    now = timestamp(built_at)
    missing = set(symbols) - current.keys()
    previous = {}
    for row in reversed(rows):
        if timestamp(row['time']) > now or timestamp(row['retrieved_at']) > now:
            continue
        if now - timestamp(row['time']) > 7 * 86400:
            break
        for symbol in missing & row['prices'].keys():
            amount, venues = row['prices'][symbol]
            previous[symbol] = dict(amount_usd=amount, venues=venues, time=row['time'],
                                    retrieved_at=row['retrieved_at'], source_url=SPECTRUM_LIVE)
        missing.difference_update(previous)
        if not missing:
            break
    return previous


def write(rows, path):
    payload = json.dumps(dict(version=1, observations=rows), separators=(',', ':'), allow_nan=False) + '\n'
    if len(payload.encode()) > MAX_BYTES:
        raise ValueError('Reference observation archive exceeds its storage budget')
    target = path.with_suffix('.tmp')
    target.write_text(payload, encoding='utf-8')
    target.replace(path)


def update(market, path=ARCHIVE):
    rows = append(read(path), market['indicative_usd'], market['built_at'])
    if rows:
        write(rows, path)


if __name__ == '__main__':
    update(json.loads(Path('dist/market.json').read_text(encoding='utf-8')))
