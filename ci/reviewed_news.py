"""Reviewed publication facts, kept separate from hourly retrieval receipts."""
import json
from pathlib import Path
from datetime import datetime,timezone,timedelta

PATH=Path(__file__).resolve().parents[1]/'data/reviewed-news.mjs'
_module=PATH.read_text(encoding='utf-8').strip()
if not _module.startswith('export default ') or not _module.endswith(';'):
    raise ValueError('Unexpected reviewed news module format')
REVIEWED=json.loads(_module[len('export default '):-1])


def reviewed_source_row(feed,row):
    for article in REVIEWED['articles']:
        if article['feed']!=feed or article['url']!=row.get('url'):
            continue
        try:
            actual=datetime.fromisoformat(row['published_at'])
            expected=article['date']
            matches=(actual.date().isoformat()==expected if article.get('date_kind')=='date' else
                     actual==datetime.fromisoformat(expected))
            if not matches:continue
        except (TypeError,ValueError,KeyError):continue
        return dict(row,title_ja=article['title'][0],title=article['title'][1],change=article['change'],why=article['why'],
                    symbols=article['symbols'],category=article['category'],publisher=article['publisher'],
                    technical_log=False,reviewed_at=article['reviewed_at'],first_retrieved_at=article['first_retrieved_at'],**({'date_kind':'date'} if article.get('date_kind')=='date' else {}))
    return row


def editorial_facts():
    for article in REVIEWED['articles']:
        published=article['date'] if len(article['date'])>10 else article['date']+'T00:00:00+00:00'
        yield dict(url=article['url'],title=article['title'],change=article['change'],why=article['why'],
                   symbols=article['symbols'],symbol=article['symbols'][0],published_at=published,
                   retrieved_at=article['first_retrieved_at'],reviewed_at=article['reviewed_at'],
                   category=article['category'],state='published',**({'date_kind':'date'} if article.get('date_kind')=='date' else {}))


def editorial_health(sources,edition,now):
    pending=set()
    for source in sources.values():
        for row in source.get('items',[]):
            try:
                published=datetime.fromisoformat(row['published_at'])
                if (published.tzinfo is not None and row.get('date_kind')!='date' and
                    now-timedelta(hours=72)<=published<=now and (not row.get('change') or not row.get('why'))):
                    pending.add(row['url'])
            except (TypeError,ValueError,KeyError):continue
    return dict(latest_editorial_publication=max((row['date'] for row in edition),default=None),
                unreviewed_timed_candidates_72h=len(pending),candidate_basis='timed source items, including technical logs; not published editorial news')
