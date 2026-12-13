"""Record which GitHub event actually published a refresh cycle."""
import json
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path


RECEIPT = Path('data/refresh-run.json')
SLOT_MARKER = Path('data/refresh-slot.txt')


def read():
    if not RECEIPT.exists():
        return None
    record = json.loads(RECEIPT.read_text(encoding='utf-8'))
    if record['slot'] != SLOT_MARKER.read_text(encoding='utf-8').strip():
        raise ValueError('Refresh record does not match the committed slot')
    if (record['trigger'] not in {'schedule', 'workflow_dispatch'}
            or not re.fullmatch(r'v2:\d{4}-\d\d-\d\d/[0-3]', record['slot'])
            or not re.fullmatch(r'[1-9][0-9]*', record['run_id'])):
        raise ValueError('Invalid refresh record')
    datetime.fromisoformat(record['recorded_at'])
    return record


def write(slot):
    previous = json.loads(RECEIPT.read_text(encoding='utf-8')) if RECEIPT.exists() else {}
    attempt = previous.get('deployment_attempt', 1) + 1 if previous.get('slot') == slot else 1
    record = dict(slot=slot, trigger=os.environ['GITHUB_EVENT_NAME'], run_id=os.environ['GITHUB_RUN_ID'],
                  recorded_at=datetime.now(timezone.utc).isoformat(), deployment_attempt=attempt)
    if event_path := os.getenv('GITHUB_EVENT_PATH'):
        event = json.loads(Path(event_path).read_text(encoding='utf-8'))
        if event.get('schedule'):
            record['cron'] = event['schedule']
        if str(event.get('inputs', {}).get('fallback')).lower() == 'true':
            record['requested_by'] = 'hourly_market_recovery'
    if record['trigger'] == 'workflow_dispatch' and previous:
        scheduled = previous if previous.get('trigger') == 'schedule' else previous.get('last_scheduled')
        if scheduled:
            record['last_scheduled'] = scheduled
    target = RECEIPT.with_suffix('.tmp')
    target.write_text(json.dumps(record, indent=2) + '\n', encoding='utf-8')
    target.replace(RECEIPT)
    read()


if __name__ == '__main__':
    write(sys.argv[1])
