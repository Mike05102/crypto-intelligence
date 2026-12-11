"""Retain native SOL turnover separately from CoinSpectrum's spot universe."""
import json
from pathlib import Path
from urllib.error import URLError

from ci.market import get, numeric
from ci.network_signals import timestamp
from ci.reference_archive import SLOT, SLOTS
from ci.sources import SOL_TURNOVER

ARCHIVE = Path('data/sol-turnover.json')
MAX_AGE = 1800


def collect(now):
    try:
        body, received = get(SOL_TURNOVER, 300)
        document = json.loads(body)
        row = document['data']['11733']
        observed = row['last_updated']
        retrieved = timestamp(received)
        if (document['metadata']['error'] is not None or row['id'] != 11733 or row['website_slug'] != 'solana'
                or row['symbol'] != 'SOL' or type(observed) is not int
                or not observed <= retrieved <= now.timestamp() + 60
                or not 0 <= now.timestamp() + 60 - observed <= MAX_AGE):
            return None
        return dict(observed=observed, retrieved=retrieved, usd=numeric(row['quotes']['USD']['volume_24h'], price=True))
    except (KeyError, TypeError, ValueError, TimeoutError, URLError):
        return None


def read(path=ARCHIVE):
    if not path.exists():
        return []
    archive = json.loads(path.read_text(encoding='utf-8'))
    if archive['version'] != 1 or len(archive['rows']) > SLOTS:
        raise ValueError('Invalid SOL turnover archive')
    return archive['rows']


def append(rows, observation, built_at):
    slot = timestamp(built_at) // SLOT
    recent = {row['observed'] // SLOT: row for row in rows if row['observed'] // SLOT > slot - SLOTS}
    if observation and observation['observed'] // SLOT == slot:
        recent.setdefault(slot, observation)
    return [recent[key] for key in sorted(recent)]


def update(snapshot, path=ARCHIVE):
    rows = append(read(path), snapshot.get('sol_turnover'), snapshot['built_at'])
    if not rows:
        return
    temporary = path.with_suffix('.tmp')
    temporary.write_text(json.dumps(dict(version=1, rows=rows), separators=(',', ':'), allow_nan=False) + '\n', encoding='utf-8')
    temporary.replace(path)


if __name__ == '__main__':
    update(json.loads(Path('dist/market.json').read_text(encoding='utf-8')))
