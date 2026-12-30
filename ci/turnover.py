"""Retain observed multi-venue rolling turnover without filling missing slots."""
import json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from statistics import median
from math import isfinite

from ci.network_signals import timestamp
from ci.reference_archive import SLOT, SLOTS
from ci.sources import SPECTRUM_LIVE

ARCHIVE = Path('data/turnover-observations.json')
DAILY = Path('data/turnover-daily')
DAY = 86400
MAX_SAMPLE_AGE = 15 * 60
MAX_BYTES = 2 * 1024 * 1024
DAILY_MAX_BYTES = 4 * 1024 * 1024


def read(path=ARCHIVE, *, max_rows=SLOTS):
    if not path.exists():
        return []
    archive = json.loads(path.read_text(encoding='utf-8'))
    if archive['version'] != 1 or len(archive['rows']) > max_rows:
        raise ValueError('Invalid rolling turnover archive')
    return archive['rows']


def saved_rows(path=DAILY):
    parts = sorted([*path.glob('????.json'), *path.glob('????-[1-3].json')])
    return [row for part in parts for row in read(part, max_rows=366)]


def save_daily(rows, path=DAILY):
    partitions = {}
    for slot, row in slot_samples(rows).items():
        year = datetime.fromtimestamp(row['observed'], timezone.utc).year
        phase = slot % (DAY // SLOT)
        name = f'{year}-{phase}.json' if phase else f'{year}.json'
        partitions.setdefault(name, []).append(row)
    path.mkdir(parents=True, exist_ok=True)
    for name, samples in partitions.items():
        file = path / name
        first = {row['observed'] // DAY: row for row in samples}
        first.update({row['observed'] // DAY: row for row in read(file, max_rows=366)})
        write([first[day] for day in sorted(first)], file, limit=DAILY_MAX_BYTES)


def merge(rows, incoming, until):
    """Keep the already published sample in each slot and fill only empty slots."""
    cutoff = timestamp(until)
    slot = cutoff // SLOT
    retained = {row['observed'] // SLOT: row for row in incoming
                if 0 < row['observed'] <= row['retrieved'] <= cutoff
                and row['retrieved'] - row['observed'] <= MAX_SAMPLE_AGE}
    retained.update({row['observed'] // SLOT: row for row in rows})
    return [retained[key] for key in sorted(retained) if slot - SLOTS < key <= slot]


def append(rows, turnover, built_at, *, ranking_symbols=()):
    cutoff = timestamp(built_at)
    slot = cutoff // SLOT
    if any(row['observed'] // SLOT == slot for row in rows):
        return rows
    valid = {symbol: item for symbol, item in turnover.items()
             if item['source_url'] == SPECTRUM_LIVE and timestamp(item['time']) // SLOT == slot
             and 0 <= cutoff - timestamp(item['time']) <= MAX_SAMPLE_AGE
             and timestamp(item['time']) <= timestamp(item['retrieved_at']) <= cutoff}
    if not valid:
        return rows
    observed = {timestamp(item['time']) for item in valid.values()}
    if len(observed) != 1:
        raise ValueError('Turnover values came from different publications')
    row = dict(observed=observed.pop(), retrieved=max(timestamp(item['retrieved_at']) for item in valid.values()),
               values={symbol: [item['amount_usd'], item['volume_usd_24h'], item['venues']]
                       for symbol, item in sorted(valid.items())})
    # Keep the provider's actual 30-day median at the observation time,
    # exclusively for the prospectively registered comparison. Never retrofit
    # earlier snapshots with a later median or current venue eligibility.
    eligible=set(ranking_symbols)
    medians={symbol:item['volume_median_usd_30d'] for symbol,item in valid.items()
             if symbol in eligible and item.get('volume_median_days')==30
             and type(item.get('volume_median_usd_30d')) in (int,float)
             and isfinite(item['volume_median_usd_30d']) and item['volume_median_usd_30d']>0
             and type(item['amount_usd']) in (int,float) and isfinite(item['amount_usd']) and item['amount_usd']>0
             and type(item['volume_usd_24h']) in (int,float) and isfinite(item['volume_usd_24h']) and item['volume_usd_24h']>=0}
    if medians:row['provider_median30']=medians
    return sorted([*(item for item in rows if item['observed'] // SLOT > slot - SLOTS), row],
                  key=lambda item: item['observed'])


def slot_samples(rows):
    return {row['observed'] // SLOT: row for row in rows}


def comparable(row, current):
    return (row is not None and abs(row['observed'] % DAY - current['observed'] % DAY) <= 2700
            and row['retrieved'] <= current['observed'])


def baseline_progress(rows):
    samples = slot_samples(rows)
    if not samples:
        return {}
    per_day = DAY // SLOT
    recent = max(samples)
    progress = {}
    for slot in range(recent - per_day + 1, recent + 1):
        if not (current := samples.get(slot)):
            continue
        eligible = set(current['values'])
        for offset in range(1, 21):
            for symbol in eligible:
                progress[symbol] = max(progress.get(symbol, 0), offset)
            prior = samples.get(slot - offset * per_day)
            if not comparable(prior, current):
                break
            eligible.intersection_update(prior['values'])
    return progress


def observations(rows):
    # Use the first eligible sample per symbol each UTC day. Only compare
    # consecutive observations in the same six-hour slot, within 45 minutes.
    samples = slot_samples(rows)
    per_day = DAY // SLOT
    observed_on = {}
    for slot, current in sorted(samples.items()):
        previous = [samples.get(slot - offset * per_day) for offset in range(20, 0, -1)]
        if any(not comparable(row, current) for row in previous):
            continue
        for symbol, (price, volume, markets) in current['values'].items():
            if observed_on.get(symbol) == slot // per_day or any(symbol not in row['values'] for row in previous):
                continue
            baseline = median(row['values'][symbol][1] for row in previous)
            if baseline <= 0:
                continue
            observed_on[symbol] = slot // per_day
            yield symbol, current['observed'], current['retrieved'], dict(
                volume_ratio=volume / baseline, volume=volume,
                close_change=price / previous[-1]['values'][symbol][0] - 1,
                market_count=markets, baseline=baseline, close=price, slot_utc=(slot % per_day) * (SLOT // 3600))


def coverage(rows):
    last = {symbol: row['observed'] for row in rows for symbol in row['values']}
    slots = {row['observed'] // SLOT for row in rows}
    gaps = sorted(set(range(max(slots) - 27, max(slots) + 1)) - slots) if slots else []
    return dict(slots=len(rows), latest=rows[-1]['observed'] if rows else None, slot_hours=SLOT // 3600,
                by_asset=dict(Counter(symbol for row in rows for symbol in row['values'])),
                last_by_asset=last, missing_recent_slots=[slot * SLOT for slot in gaps], source_url=SPECTRUM_LIVE)


def write(rows, path, *, limit=MAX_BYTES):
    payload = json.dumps(dict(version=1, rows=rows), separators=(',', ':'), allow_nan=False) + '\n'
    if len(payload.encode()) > limit:
        raise ValueError('Turnover archive exceeds its size budget')
    temporary = path.with_suffix('.tmp')
    temporary.write_text(payload, encoding='utf-8')
    temporary.replace(path)


def update(snapshot, path=ARCHIVE):
    write(append(read(path), snapshot['rolling_turnover'], snapshot['built_at']), path)


if __name__ == '__main__':
    update(json.loads(Path('dist/market.json').read_text(encoding='utf-8')))
