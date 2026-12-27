"""Reviewed publication facts, kept separate from hourly retrieval receipts."""
import json
from pathlib import Path
from datetime import datetime,timezone,timedelta
from urllib.parse import urlsplit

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


def independent_edition(now, reviewed=REVIEWED):
    """Original primary-source facts independently checked by the editor.

    Their receipt never advances the scheduled collector's checked_at or source
    counters; date-only publications retain their original precision.
    """
    rows=[]
    for article in reviewed['articles']:
        if article.get('independent_review') is not True:continue
        try:
            published=datetime.fromisoformat(article['date'])
            if published.tzinfo is None:published=published.replace(tzinfo=timezone.utc)
            received=datetime.fromisoformat(article['first_retrieved_at']);reviewed_at=datetime.fromisoformat(article['reviewed_at'])
            address=urlsplit(article['url'])
            if (received.tzinfo is None or reviewed_at.tzinfo is None or not now-timedelta(days=14)<=published<=received<=reviewed_at<=now
                or address.scheme!='https' or not address.netloc or address.username or address.password):continue
            if len(article['date'])==10 and article.get('date_kind')!='date':continue
        except (KeyError,TypeError,ValueError):continue
        rows.append(dict({k:v for k,v in article.items() if k!='feed'},symbols=sorted(set(article['symbols'])),credit=None))
    return rows


def editorial_facts(now=None):
    now=now or datetime.now(timezone.utc)
    independent={article['url'] for article in independent_edition(now)}
    for article in REVIEWED['articles']:
        if article.get('independent_review') is True and article['url'] not in independent:continue
        published=article['date'] if len(article['date'])>10 else article['date']+'T00:00:00+00:00'
        yield dict(url=article['url'],title=article['title'],change=article['change'],why=article['why'],
                   symbols=article['symbols'],symbol=next(iter(article['symbols']),None),published_at=published,
                   retrieved_at=article['first_retrieved_at'],reviewed_at=article['reviewed_at'],
                   category=article['category'],state='published',publisher=article['publisher'],first_retrieved_at=article['first_retrieved_at'],
                   independent_review=article.get('independent_review',False),references=article.get('references',[]),**({'date_kind':'date'} if article.get('date_kind')=='date' else {}))


def editorial_health(sources,edition,now,project_ids=None):
    pending=set()
    for source in sources.values():
        for row in source.get('items',[]):
            try:
                published=datetime.fromisoformat(row['published_at'])
                if (published.tzinfo is not None and row.get('date_kind')!='date' and
                    now-timedelta(hours=72)<=published<=now and (not row.get('change') or not row.get('why'))):
                    pending.add(row['url'])
            except (TypeError,ValueError,KeyError):continue
    independent=[row for row in edition if row.get('independent_review') is True]
    observed={name for name,source in sources.items() if source.get('status')=='observed'}
    coverage=dict(source_observed=len(observed),source_expected=len(sources),unavailable_sources=sorted(set(sources)-observed))
    if project_ids is not None:
        editorials=set(sources)-set(project_ids)
        coverage.update(editorial_source_expected=len(editorials),editorial_source_observed=len(editorials&observed))
    return dict(latest_editorial_publication=max((row['date'] for row in edition),default=None),
                independently_reviewed_articles=len(independent),latest_independent_review=max((row['reviewed_at'] for row in independent),default=None),
                **coverage,unreviewed_timed_candidates_72h=len(pending),candidate_basis='timed source items, including technical logs; not published editorial news')
