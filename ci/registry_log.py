"""Track changes in disclosed FSA listings across every registered operator."""
import json
from pathlib import Path

from ci.sources import FSA

ARCHIVE = Path('data/registry-observations.json')
MAX_EDITIONS = 12


def read(path=ARCHIVE):
    if not path.exists():
        return []
    payload = json.loads(path.read_text(encoding='utf-8'))
    if payload['version'] != 1 or len(payload['editions']) > MAX_EDITIONS:
        raise ValueError('Invalid FSA edition archive')
    return payload['editions']


def append(editions, registry):
    operators = {operator['id']: dict(name=operator['name'], assets=sorted(operator['assets']))
                 for operator in registry['operators']}
    if editions and (operators == editions[-1]['operators'] or registry['retrieved_at'] <= editions[-1]['retrieved_at']):
        return editions
    record = dict(edition=registry['observed_at'], retrieved_at=registry['retrieved_at'], operators=operators)
    return [*editions, record][-MAX_EDITIONS:]


def notes(editions):
    for before, after in zip(editions, editions[1:]):
        date = after['retrieved_at']
        for operator_id, current in after['operators'].items():
            previous = before['operators'].get(operator_id, {'assets': []})
            removed = sorted(set(previous['assets']) - set(current['assets']))
            added = sorted(set(current['assets']) - set(previous['assets']))
            if not (removed or added):
                continue
            name = current['name']
            plus, minus = ', '.join(added), ', '.join(removed)
            ja = '。'.join(text for text in (f'追加記載 {plus}' if plus else '', f'記載から外れた銘柄 {minus}' if minus else '') if text)
            en = '. '.join(text for text in (f'Newly reported: {plus}' if plus else '', f'No longer reported: {minus}' if minus else '') if text)
            yield dict(id=f'fsa-register-{operator_id}-{date}', symbol=None, symbols=sorted(set(added + removed)),
                       category='regulation', state='published', url=FSA, event_date=None,
                       published_at=date, retrieved_at=date, date_kind='observed',
                       title=[f'{name}の金融庁登録一覧の取扱記載が更新', f'FSA asset disclosures updated for {name}'],
                       change=[ja, en], why=['金融庁一覧は届出に基づく取扱記載。現物板・販売所の売買開始や停止には業者の公表を照合する。',
                                             'The FSA register records reported handling. Venue notices establish opening and suspension dates for each trading mode.'],
                       next=['業者が公表する開始・終了日時と販売所・取引所の区分を確認する。',
                             'Check opening and closing times and the trading mode in the operator’s notice.'])


def update(registry, path=ARCHIVE):
    rows = append(read(path), registry)
    payload = json.dumps(dict(version=1, editions=rows), ensure_ascii=False, separators=(',', ':')) + '\n'
    if len(payload.encode()) > 512 * 1024:
        raise ValueError('Registry archive exceeds its size budget')
    temporary = path.with_suffix('.tmp')
    temporary.write_text(payload, encoding='utf-8')
    temporary.replace(path)


if __name__ == '__main__':
    update(json.loads(Path('dist/market.json').read_text(encoding='utf-8'))['registry'])
