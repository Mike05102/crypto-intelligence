"""Retain the first available network measurements used for a formal check."""
import json
from datetime import datetime, timezone
from pathlib import Path

from ci.network_signals import timestamp

ARCHIVE = Path('data/timed-signal-inputs')
LIMIT = 8 * 1024 * 1024


def read(path):
    return json.loads(path.read_text(encoding='utf-8')) if path.exists() else []


def merge(inputs, *, persist=False, root=ARCHIVE):
    records = {}
    for path in sorted(root.glob('????.json')):
        records[path] = {key(rule, row): [rule, row] for rule, row in read(path)}
    timed = {rule: [] for rule in ('CI-S03', 'CI-S04')}
    changed = set()
    for rule in timed:
        for row in inputs.get(rule, []):
            if not row.get('available_at'):
                timed[rule].append(row)
                continue
            moment = datetime.fromtimestamp(timestamp(row['observed_at']), timezone.utc)
            path = root / f'{moment.year}.json'
            archive = records.setdefault(path, {})
            identity = key(rule, row)
            if identity not in archive:
                archive[identity] = [rule, row]
                changed.add(path)
    for path, archive in records.items():
        values = list(archive.values())
        if persist and path in changed:
            payload = json.dumps(values, separators=(',', ':'), allow_nan=False) + '\n'
            if len(payload.encode()) > LIMIT:
                raise ValueError('Timed signal archive exceeds its yearly budget')
            root.mkdir(parents=True, exist_ok=True)
            temporary = path.with_suffix('.tmp')
            temporary.write_text(payload, encoding='utf-8')
            temporary.replace(path)
        for rule, row in values:
            timed[rule].append(row)
    return {**inputs, **timed}


def key(rule, row):
    return rule, row['symbol'], row['observed_at'], row.get('category') or row.get('scope')
