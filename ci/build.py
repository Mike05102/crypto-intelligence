"""Create a local research artifact. External data publication is gated separately."""
import json
import os
import re
import shutil
from decimal import Decimal
from pathlib import Path

from ci.forward import read as read_forward_ledger, summarize as summarize_forward
from ci.market import collect
from ci.reference_archive import coverage, read as read_reference_archive
from ci.refresh_receipt import read as read_refresh_receipt
from ci.signals import analyze
from ci.site import metadata


def serialize(value):
    if isinstance(value, Decimal):
        return str(value)
    raise TypeError(type(value).__name__)


def write_histories(output, history):
    directory = output / 'history'
    directory.mkdir(exist_ok=True)
    files = {}
    for symbol, series in history.items():
        if not re.fullmatch(r'[A-Z0-9]{2,15}', symbol):
            raise ValueError('Invalid market history identifier')
        filename = f'{symbol}.json'
        files[filename] = json.dumps(series, ensure_ascii=False, allow_nan=False, separators=(',', ':'))
        rows = series['rows']
        history[symbol] = {**series, 'row_count': len(rows), 'rows': rows[-90:],
                           'history_path': f'history/{filename}'}
    for stale in directory.glob('*.json'):
        if stale.name not in files:
            stale.unlink()
    for filename, content in files.items():
        (directory / filename).write_text(content, encoding='utf-8')


def main():
    market = collect()
    market['reference_archive'] = coverage(read_reference_archive())
    market['signals'] = analyze(market)
    market['signals']['forward'] = summarize_forward(read_forward_ledger(), market['history'])
    market.pop('signal_inputs', None)
    output = Path('dist')
    output.mkdir(exist_ok=True)
    write_histories(output, market['history'])
    payload = json.dumps(market, ensure_ascii=False, allow_nan=False, default=serialize, separators=(',', ':'))
    if len(payload.encode()) > 8 * 1024 * 1024:
        raise SystemExit('Market snapshot exceeds the configured artifact budget')
    shutil.copytree('web', output, dirs_exist_ok=True)
    guide_slugs = metadata(output, market['registry'])
    revision = os.getenv('CF_PAGES_COMMIT_SHA') or os.getenv('GITHUB_SHA', '')
    if revision and not re.fullmatch(r'[0-9a-f]{40}', revision):
        raise ValueError('Invalid Git revision')
    (output / 'snapshot.json').write_text(json.dumps(dict(revision=revision or None,
        built_at=market['built_at'], sources=list(market['sources']), guide_slugs=guide_slugs,
        refresh=read_refresh_receipt())) + '\n', encoding='utf-8')
    temporary = output / 'market.tmp'
    temporary.write_text(payload, encoding='utf-8')
    temporary.replace(output / 'market.json')
    print(f"{len(market['registry']['operators'])} FSA operators; "
          f"{len({row['symbol'] for row in market['quotes']})} quoted symbols; "
          f"{sum(history is not None for history in market['history'].values())} daily series; "
          f"{len(market['signals']['events'])} observed rule events")


if __name__ == '__main__':
    main()
