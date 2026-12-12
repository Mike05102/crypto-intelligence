"""Record signals when first observed, before sampling any subsequent return."""
import json
import re
from datetime import datetime, timezone
from pathlib import Path

from ci.signals import RULES, close_prices, evaluate, observed_return, recovery_regimes

DAY = 86400
RETENTION_DAYS = 90
MAX_OBSERVATION_AGE = 2 * DAY
LEDGER = Path('data/forward-ledger.json')
ARCHIVE = Path('data/forward-history')


def read(path=LEDGER):
    if not path.exists():
        return []
    document = json.loads(path.read_text(encoding='utf-8'))
    if document['version'] != 1:
        raise ValueError('Unknown forward ledger version')
    return document['records']


def merge(records, events, captured_at):
    cutoff = captured_at - RETENTION_DAYS * DAY
    retained = {(record['id'], record['symbol'], record.get('observed_end', record['time'])): record
                for record in records if record['captured_at'] >= cutoff}
    for event in events:
        rule, symbol, observed = event['id'], event['symbol'], event['time']
        if (rule not in RULES or not re.fullmatch(r'[A-Z0-9]{2,15}', symbol)
                or not captured_at - MAX_OBSERVATION_AGE <= observed <= captured_at):
            continue
        key = rule, symbol, event.get('observed_end', observed)
        provenance = {field: event[field] for field in ('observed_end', 'price_symbol') if field in event}
        retained.setdefault(key, dict(id=rule, symbol=symbol, time=observed,
                                      captured_at=captured_at, values=event['values'],
                                      sources=event.get('sources', []),
                                      retrieved_at=event.get('retrieved_at'), **provenance))
    return sorted(retained.values(), key=lambda row: (row['captured_at'], row['id'], row['symbol'], row['time']))


def summarize(records, histories, cutoff=None):
    cutoff = cutoff if cutoff is not None else int(datetime.now(timezone.utc).timestamp())
    entries = [dict(row, entry=(row['captured_at'] // DAY + 1) * DAY) for row in records]
    entries.sort(key=lambda row: row['entry'])
    groups = {}
    for row in entries:
        groups.setdefault((row['symbol'], row['id']), []).append(row)
    by_asset = {}
    for (symbol, rule), rows in groups.items():
        names = {row.get('price_symbol', symbol) for row in rows} | {'BTC'}
        prices = {name: histories[name] for name in names & histories.keys()}
        results = evaluate(rows, prices, rules=(rule,), before_exit=cutoff + 1)[rule]
        by_asset.setdefault(symbol, {})[rule] = dict(
            registered=len(rows), latest_capture=max(row['captured_at'] for row in rows),
            settled=[result for result in results if result['count']])
    results = evaluate(entries, histories, before_exit=cutoff + 1)
    prices = close_prices(histories)
    statuses = {}
    for rule, evaluated in results.items():
        candidates = [row for row in entries if row['id'] == rule]
        statuses[rule] = {}
        for row in evaluated:
            hours = row['hours']
            if hours not in (24, 72, 168, 720):
                continue
            waiting = sum(entry['entry'] + hours * 3600 > cutoff for entry in candidates)
            measurable = sum(observed_return(entry, hours, prices, before_exit=cutoff + 1) is not None for entry in candidates)
            statuses[rule][hours] = dict(registered=len(candidates), waiting=waiting,
                missing_prices=len(candidates) - waiting - measurable, measured=measurable, evaluated=row['count'])
    return dict(retention_days=RETENTION_DAYS,
                counts={rule: sum(row['id'] == rule for row in entries) for rule in RULES},
                first_capture=min((row['captured_at'] for row in entries), default=None),
                latest_capture=max((row['captured_at'] for row in entries), default=None),
                by_asset=by_asset,
                results=results, statuses=statuses,
                recovery_regimes=recovery_regimes(entries, histories))


def save(path, records, limit):
    payload = json.dumps(dict(version=1, records=records), separators=(',', ':'), allow_nan=False) + '\n'
    if len(payload.encode()) > limit:
        raise ValueError('Forward ledger exceeds its storage budget')
    temporary = path.with_suffix('.tmp')
    temporary.write_text(payload, encoding='utf-8')
    temporary.replace(path)


def preserve(root, records):
    by_year = {}
    for row in records:
        year = datetime.fromtimestamp(row['captured_at'], timezone.utc).year
        by_year.setdefault(year, []).append(row)
    root.mkdir(parents=True, exist_ok=True)
    for year, candidates in by_year.items():
        path = root / f'{year}.json'
        retained = {}
        for row in [*read(path), *candidates]:
            reference = row['id'], row['symbol'], row.get('observed_end', row['time'])
            retained.setdefault(reference, row)
        save(path, list(retained.values()), 8 * 1024 * 1024)


def update(snapshot, path=LEDGER, *, archive=None):
    # Use the job clock, so an older snapshot cannot be backdated into the ledger.
    captured_at = int(datetime.now(timezone.utc).timestamp())
    previous = read(path)
    records = merge(previous, snapshot['signals']['events'], captured_at)
    if archive is not None:
        preserve(archive, [*previous, *records])
    save(path, records, 512 * 1024)
    print(f'{len(records)} rolling prospective detections')


if __name__ == '__main__':
    snapshot = json.loads(Path('dist/market.json').read_text(encoding='utf-8'))
    archive = json.loads(Path('dist/signal-events.json').read_text(encoding='utf-8'))
    if archive['built_at'] != snapshot['built_at']:
        raise ValueError('Signal archive and market snapshot have different build times')
    snapshot['signals']['events'] = archive['events']
    update(snapshot, archive=ARCHIVE)
