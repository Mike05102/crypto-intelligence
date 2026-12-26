"""Independent licensed BTC daily observations, never a primary history input."""
import hashlib
import json
import os
from datetime import datetime,timezone
from html import escape
from math import isfinite
from pathlib import Path
from urllib.request import Request,urlopen
from urllib.error import URLError
from ci.sources import COINLORE_BTC_DAILY,COINLORE_DOCS,COINLORE_CREDIT,require_approved
from ci.briefing import href,timestamp
from ci.drawdown_report import DAY,path_metrics
from ci.volatility_report import metrics

CACHE=Path('data/coinlore-btc-daily.json')
LIMIT=90
MAX_BYTES=64*1024


def parse(body, retrieved):
    if not isinstance(body,bytes) or not 1<=len(body)<=MAX_BYTES or retrieved.tzinfo is None:
        raise ValueError('Invalid BTC source receipt')
    payload=json.loads(body);meta=payload['meta'];rows=payload['data']
    if meta.get('coin_id')!='90' or meta.get('interval')!='1d' or meta.get('limit')!=LIMIT or not isinstance(rows,list) or not 1<=len(rows)<=LIMIT:
        raise ValueError('Unexpected BTC candle identity or interval')
    result=[];seen=set();prior=None
    for row in rows:
        label=row['time']
        if not isinstance(label,str) or not label.endswith('T00:00:00Z'):
            raise ValueError('Unexpected UTC daily candle label')
        start=datetime.fromisoformat(label);end=int(start.timestamp())+DAY
        if start.tzinfo is None or end>retrieved.timestamp() or end in seen or (prior is not None and end>=prior):
            raise ValueError('Incomplete, duplicated or unordered candle')
        seen.add(end);prior=end
        try:
            if any(type(row[k]) is not str for k in ('open','high','low','close')):
                raise ValueError('Expected provider decimal price strings')
            o,h,l,c=(float(row[k]) for k in ('open','high','low','close'))
        except (TypeError,ValueError,OverflowError) as e:
            raise ValueError('Invalid price data') from e
        if not all(isfinite(x) and x>0 for x in (o,h,l,c)) or not l<=min(o,c)<=max(o,c)<=h:
            raise ValueError('Invalid OHLC ranges')
        result.append(dict(end=end,close=c))
    return list(reversed(result))


def record(cache,now):
    if cache.get('version')!=1 or cache.get('source_url')!=COINLORE_BTC_DAILY:return None
    try:
        retrieved=datetime.fromisoformat(cache['retrieved_at'])
        if retrieved.tzinfo is None or retrieved>now:return None
        body=cache['body'].encode('utf-8')
        if hashlib.sha256(body).hexdigest()!=cache['source_sha256']:return None
        rows=parse(body,retrieved)
    except (TypeError,KeyError,ValueError,OverflowError,AttributeError):return None
    return dict(version=1,source_url=COINLORE_BTC_DAILY,coin_id='90',interval='1d',
                retrieved_at=retrieved.isoformat(),source_sha256=cache['source_sha256'],
                state='saved_observation',rows=rows)


def read(path=CACHE,now=None):
    try:return record(json.loads(path.read_text(encoding='utf-8')),now or datetime.now(timezone.utc))
    except (OSError,ValueError,TypeError,AttributeError):return None


def write_cache(cache,path):
    target=path.with_suffix('.tmp')
    payload=json.dumps(cache,ensure_ascii=False,separators=(',', ':'))+'\n'
    if len(payload.encode())>2*MAX_BYTES:raise ValueError('Excess BTC daily cache')
    target.write_text(payload,encoding='utf-8');target.replace(path)


def fetch_once():
    require_approved(COINLORE_BTC_DAILY)
    with urlopen(Request(COINLORE_BTC_DAILY,headers={'User-Agent':'Crypto-Intelligence/1.0 daily reference'}),timeout=15) as response:
        if response.status!=200 or response.url!=COINLORE_BTC_DAILY:raise ValueError('Unexpected BTC source response')
        body=response.read(MAX_BYTES+1)
    return body,datetime.now(timezone.utc)


def refresh(path=CACHE,now=None,fetch=fetch_once,environment=None):
    """Only first UTC six-hour scheduled refresh, once/day including failures."""
    now=now or datetime.now(timezone.utc);env=os.environ if environment is None else environment
    if env.get('GITHUB_EVENT_NAME')!='schedule' or env.get('GITHUB_RUN_ATTEMPT')!='1' or not 0<=now.hour<6:
        return 'skipped'
    try:cache=json.loads(path.read_text(encoding='utf-8'))
    except (OSError,ValueError):return 'skip_missing_cache'
    if not isinstance(cache,dict):return 'skip_invalid_cache'
    day=now.date().isoformat()
    if cache.get('last_attempt_date')==day:return 'already_attempted'
    if not record(cache,now):return 'skip_invalid_cache'
    old=record(cache,now)
    # Reserve the actual day before initiating any request. Keep the old
    # observation and original retrieval timestamp if this one attempt fails.
    cache=dict(cache,last_attempt_date=day,last_attempt_status='unavailable')
    try:write_cache(cache,path)
    except (OSError,ValueError,TypeError):return 'skip_cache_write_error'
    try:
        body,retrieved=fetch()
        rows=parse(body,retrieved)
        if rows[-1]['end']<old['rows'][-1]['end'] or retrieved<now or retrieved.date()!=now.date():
            raise ValueError('Backward or invalid observation clock')
        cache.update(body=body.decode('utf-8'),retrieved_at=retrieved.isoformat(),
                     source_sha256=hashlib.sha256(body).hexdigest(),last_attempt_status='observed')
        write_cache(cache,path)
        return 'observed'
    except Exception:
        # Optional research data never abort a standard price/news build.
        return 'unavailable'


def compute(market):
    source=market.get('btc_coinlore_daily')
    if not source or source.get('version')!=1 or source.get('source_url')!=COINLORE_BTC_DAILY or source.get('coin_id')!='90' or source.get('interval')!='1d' or source.get('state')!='saved_observation':return None
    try:
        now=datetime.fromisoformat(market['built_at']);retrieved=datetime.fromisoformat(source['retrieved_at'])
        rows=source['rows']
        if retrieved.tzinfo is None or retrieved>now or not 61<=len(rows)<=LIMIT:return None
        by_end={}
        for r in rows:
            end=r['end'];close=r['close']
            if type(end)is not int or end%DAY or end>retrieved.timestamp() or end in by_end or type(close) not in (float,int) or not isfinite(close) or close<=0:return None
            by_end[end]=close
        target=int(now.timestamp())//DAY*DAY-2*DAY
        newest=max(by_end);end=min(target,newest)
        required=range(end-60*DAY,end+1,DAY)
        if not all(t in by_end for t in required):return None
        prices=[by_end[t] for t in required]
        v=metrics(prices[-31:]);dd=path_metrics(prices[-31:])
        if not(v and dd):return None
        returns=[prices[-1]/prices[-d-1]-1 for d in (7,30,60)]
        if any(not isfinite(x) for x in returns):return None
        return dict(source=source,end=end,newest=newest,target=target,returns=returns,volatility=v['daily'],
                    loss_days=v['down'],max_drawdown=dd['max_drawdown'],closes=len(rows),missing=(max(by_end)-min(by_end))//DAY+1-len(rows))
    except (KeyError,TypeError,ValueError,OverflowError):return None


def report(market,language):
    data=compute(market)
    if not data:return ''
    ja=language=='ja';source=data['source'];a,b,c=data['returns']
    heading='ビットコイン（BTC）の7日・30日・60日価格変動：別配信の観測' if ja else 'Bitcoin (BTC) 7-, 30- and 60-day price moves: independent reference'
    values=(('7日騰落率','30日騰落率','60日騰落率','30日の日次ボラティリティ','30日最大終値下落率','30日の5%以上下落日数') if ja else
            ('7-day return','30-day return','60-day return','30-day daily volatility','30-day maximum closing drawdown','30-day loss days ≥5%'))
    nums=(f'{a:+.2%}',f'{b:+.2%}',f'{c:+.2%}',f'{data["volatility"]:.2%}',f'{-data["max_drawdown"]:.2%}',f'{data["loss_days"]}/30')
    measures=''.join(f'<dt>{escape(k)}</dt><dd>{escape(v)}</dd>' for k,v in zip(values,nums))
    state=(('他銘柄の研究と同じ設定終了日ですが、価格提供元は別です。母集団・シグナルに加えていません。' if ja else 'The ending date matches the other-asset study cutoff, but the price provider differs. BTC is not inserted into that cohort or signals.')
           if data['end']==data['target'] else ('保存版に共通終了日がないため、取得できた古い日を終了日とします。他銘柄の最新研究期間とは異なります。' if ja else 'The saved data do not reach the common cutoff; this ends at the last available date and differs from the other-asset study.'))
    note=(f'CoinLoreのBTC ID 90、保存された確定UTC日足{data["closes"]}件（保存範囲内の欠損{data["missing"]}日）。必要な61連続終値の期間だけで算出し、欠損・日中値・別配信による補完なし。日次ボラティリティは対数収益の標本標準偏差。現在価格や予測ではありません。'
          if ja else f'CoinLore BTC ID 90: {data["closes"]} saved completed UTC candles ({data["missing"]} missing dates within the saved range). Requires 61 consecutive closes, with no intraday values, gap filling or other feed. Daily volatility is sample standard deviation of log returns. Not current price or a forecast.')
    base='/' if ja else '/en/'
    return (f'<section id="btc-independent-daily"><h2>{escape(heading)}</h2><dl class="market-basics-terms">{measures}</dl>'
            f'<p>{escape(state)}</p><p>{"共通終了日" if ja else "Comparison end"} {timestamp(data["end"],language)} · {"保存版の最新終値時点" if ja else "Latest close in saved edition"} {timestamp(data["newest"],language)} · {"取得" if ja else "Retrieved"} {timestamp(source["retrieved_at"],language)}</p>'
            f'<p>{escape(note)} {href(COINLORE_CREDIT,"Data provided by CoinLore")} · {href(COINLORE_DOCS,"API・利用条件" if ja else "API and terms")}</p>'
            f'<p>{href(base+"price-move-research/#return-windows","他銘柄の7・30・60日騰落率" if ja else "Other assets: 7-, 30- and 60-day returns")} · {href(base+"price-move-research/#volatility","他銘柄のボラティリティ" if ja else "Other assets: volatility")}</p></section>')


if __name__=='__main__':
    print('CoinLore BTC standalone daily cache:',refresh())
