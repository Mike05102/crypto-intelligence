"""Independent CoinLore indicative USD observations, never used in existing analytics."""
import json
from datetime import datetime, timedelta, timezone
from math import isfinite
from urllib.error import URLError

from ci.coinlore_identity import IDENTITIES, PRICE_URL
from ci.http import download

MAX_AGE=timedelta(hours=1)


def metric(value, *, positive=False, minimum=0):
    if isinstance(value,bool) or not isinstance(value,(str,float,int)):
        return None
    try:
        number=float(value)
    except (ValueError,OverflowError):
        return None
    if not isfinite(number) or number < minimum or (positive and number <= 0):
        return None
    return number


def parse(payload,retrieved,now,identities=IDENTITIES):
    meta=payload['meta']
    actual=datetime.fromisoformat(meta['synced_at'])
    acquired=datetime.fromisoformat(retrieved)
    if not now-MAX_AGE <= actual <= acquired <= now or meta.get('vs') != ['USD']:
        raise ValueError('CoinLore quote synchronization date or USD scope is invalid')
    raw=payload['data']
    if not isinstance(raw,dict):
        raise ValueError('CoinLore quotes must be an ID dictionary')
    observations={}
    for symbol,expected in identities.items():
        row=raw.get(expected['id'])
        if not isinstance(row,dict) or any(row.get(key)!=expected[key] for key in ('id','symbol','name','nameid')):
            continue
        price=metric((row.get('prices') or {}).get('USD'),positive=True) if isinstance(row.get('prices'),dict) else None
        if price is None:
            continue
        cap=metric(row['market_cap'].get('USD'),positive=True) if isinstance(row.get('market_cap'),dict) else None
        volume=metric(row['volume_24h'].get('USD')) if isinstance(row.get('volume_24h'),dict) else None
        change=metric(row.get('percent_change_24h'),minimum=-100)
        observations[symbol]=dict(id=expected['id'],nameid=expected['nameid'],name=expected['name'],
                                  kind=expected['kind'],amount_usd=price,cap_usd=cap,volume_usd_24h=volume,
                                  change_24h=change/100 if change is not None else None)
        if expected['kind']=='canonical_token':
            observations[symbol]['canonical_contract']=dict(expected['canonical_contract'])
    return dict(version=1,state='observed' if observations else 'not_observed',source_url=PRICE_URL,
                requested=len(identities),synced_at=meta['synced_at'],retrieved_at=retrieved,
                observations=observations)


def collect(fetch=download):
    from ci.sources import require_approved
    require_approved(PRICE_URL)
    try:
        body,retrieved=fetch(PRICE_URL,ttl=300,timeout=20,max_attempts=1,
                             extra_headers={'User-Agent':'Crypto-Intelligence/1.0 research'})
        return parse(json.loads(body),retrieved,datetime.now(timezone.utc))
    except (ValueError,TypeError,KeyError,OverflowError,URLError,TimeoutError,OSError):
        return dict(version=1,state='unavailable',source_url=PRICE_URL,requested=len(IDENTITIES),
                    synced_at=None,retrieved_at=None,observations={})
