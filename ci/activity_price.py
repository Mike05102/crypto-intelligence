"""Dated same-provider spot turnover ratios versus price direction, not signals."""
from datetime import datetime,timedelta
from html import escape
from math import isfinite
from statistics import median
from ci.briefing import href, name_map, spot_symbols, timestamp
from ci.sources import SPECTRUM_LIVE
from ci.spectrum import IDENTITIES,APPROVED_SLUG_ALIASES, VOLUME_RECORDING_START

MIN_SAMPLE=10
MAX_AGE=timedelta(minutes=15)
FLAT=.0001
HIGH=1.5


def sample(market):
    now=datetime.fromisoformat(market['built_at'])
    eligible=spot_symbols(market['registry']['venue_notices'])
    pool=[]
    for symbol,row in market.get('rolling_turnover',{}).items():
        if symbol not in eligible or row.get('source_url')!=SPECTRUM_LIVE:continue
        try:
            observed=datetime.fromisoformat(row['time']);retrieved=datetime.fromisoformat(row['retrieved_at'])
            ctx=row['price_context'];prior=datetime.fromisoformat(ctx['prior_at'])
            vals=[row['volume_usd_24h'],row['volume_median_usd_30d'],row['amount_usd'],ctx['prior_usd']]
            if (not now-MAX_AGE<=observed<=retrieved+timedelta(seconds=1)<=now+timedelta(seconds=1)
                or not timedelta(hours=23)<=observed-prior<=timedelta(hours=24)
                or row.get('volume_median_days')!=30 or observed.date()<VOLUME_RECORDING_START+timedelta(days=30)
                or type(row['venues']) is not int or row['venues']<3 or any(type(x) not in (float,int) or not isfinite(x) or x<=0 for x in vals)
                or ctx['slug'] not in {IDENTITIES.get(symbol),*APPROVED_SLUG_ALIASES.get(symbol,())}):continue
            volume,base,price,p0=vals;ratio=volume/base;change=price/p0-1
            if (not isfinite(ratio) or not isfinite(change) or type(ctx['reported_change_pct']) not in (int,float)
                or not isfinite(ctx['reported_change_pct']) or abs(100*change-ctx['reported_change_pct'])>.005001):continue
            group='up' if change>FLAT else 'down' if change<-FLAT else 'flat'
            pool.append(dict(symbol=symbol,observed=observed,retrieved=retrieved,prior=prior,volume=volume,baseline=base,ratio=ratio,change=change,group=group))
        except (ValueError,TypeError,KeyError,OverflowError):continue
    if not pool:return None
    newest=max(row['observed'] for row in pool)
    # Identical single published edition, not a stitched moving comparison.
    rows=[row for row in pool if row['observed']==newest]
    if len(rows)<MIN_SAMPLE:return None
    counts={g:sum(r['group']==g for r in rows) for g in ('up','down','flat')}
    high={g:sum(r['group']==g and r['ratio']>=HIGH for r in rows) for g in counts}
    return dict(rows=rows,eligible=len(eligible),counts=counts,high=high,observed=newest,
                retrieved=max(r['retrieved'] for r in rows),prior_start=min(r['prior'] for r in rows),prior_end=max(r['prior'] for r in rows),median=median(r['ratio'] for r in rows))


def report(market,language):
    if not market.get('registry',{}).get('venue_notices'):return ''
    s=sample(market)
    if not s:return ''
    ja=language=='ja';n=len(s['rows']);high=sum(s['high'].values())
    head='出来高増加と価格方向を同時に比較' if ja else 'Compare trading activity and price direction'
    text=(f'国内現物取扱資料を確認した{s["eligible"]}銘柄中、{n}銘柄の同時点を比較。出来高の通常水準比の中央値は{s["median"]:.2f}倍、1.5倍以上は{high}銘柄。' if ja else
          f'One edition covers {n} of {s["eligible"]} assets with documented individual-account spot access in Japan. Median activity ratio: {s["median"]:.2f}×; {high} assets at least 1.5×.')
    groups=[('up','上昇','Up'),('down','下落','Down'),('flat','横ばい','Flat')]
    stats=''.join(f'<li data-activity-direction="{g}">{j if ja else e}: {s["high"][g]}/{s["counts"][g]} {"銘柄" if ja else "assets"}</li>' for g,j,e in groups)
    note=('表示は各方向のうち出来高比1.5倍以上の銘柄数/方向別全銘柄数。比率は24時間USD現物出来高 ÷ 同じ配信元の直近30日の日次出来高中央値です。価格方向も同一配信元のUSD中央値と23〜24時間前の同配信元価格から計算。±0.01%以内は横ばい。国内取扱資料の確認、厳密な銘柄識別と3市場以上を条件とし、同じ配信時点、集計時15分以内の観測のみ。1.5倍は説明用区分で、急騰予測・買い圧力・シグナル検出ではありません。海外集計を含み、国内約定量や時価総額ではありません。' if ja else
          'Counts show assets at or above 1.5× / all assets in each price direction. Activity ratio = reported 24-hour USD spot turnover / the same provider’s median daily turnover over 30 days. Price direction uses the same provider’s USD median and a prior sample 23–24 hours earlier. Flat: ±0.01%. Requires documented Japan spot access, exact asset identity, three or more venues and a single edition no older than 15 minutes at calculation. The 1.5× threshold is descriptive, not a prediction, buy-pressure measure or signal. Includes international venues, not Japan-only execution volume or market capitalization.')
    names=name_map(market['registry']);rows=[]
    for r in sorted(s['rows'],key=lambda r:(-r['ratio'],r['symbol'])):
        name=r['symbol']+(' '+names.get(r['symbol'],'') if ja else '')
        rows.append(f'<tr data-activity-symbol="{escape(r["symbol"],quote=True)}" data-activity-price-name="{escape(name,quote=True)}"><th scope="row">{escape(name)}</th><td>{r["ratio"]:.2f}×</td><td>{r["change"]:+.2%}</td><td>${r["volume"]:,.0f}</td></tr>')
    labels=('銘柄','出来高比','価格騰落','24h USD出来高') if ja else ('Asset','Activity ratio','Price move','24h USD turnover')
    columns=''.join(f'<th scope="col">{escape(label)}</th>' for label in labels)
    return (f'<section id="activity-price"><h2>{head}</h2><p class="research-answer" data-activity-count="{n}">{escape(text)}</p>'
            f'<p>{"方向別の1.5倍以上 / 全銘柄" if ja else "At least 1.5× / all assets by price direction"}</p><ul>{stats}</ul>'
            f'<p>{"保存観測時点" if ja else "Saved observation"}: {timestamp(s["observed"].isoformat(),language)} · {"取得" if ja else "Retrieved"} {timestamp(s["retrieved"].isoformat(),language)} · {href("https://coin-spectrum.com/api/","CoinSpectrum · CC BY 4.0")}</p>'
            f'<p>{"価格比較起点の範囲" if ja else "Prior price time range"}: {timestamp(s["prior_start"].isoformat(),language)} – {timestamp(s["prior_end"].isoformat(),language)}</p><p>{escape(note)}</p>'
            f'<details id="activity-price-results"><summary>{n}{"銘柄を比較" if ja else " assets to compare"}</summary><div id="activity-price-filter" hidden><label for="activity-price-query">{"銘柄を検索" if ja else "Find an asset"}</label> <input type="search" id="activity-price-query" autocomplete="off"><p id="activity-price-count" role="status" aria-live="polite"></p></div><table class="search-report-table" id="activity-price-table"><thead><tr>{columns}</tr></thead><tbody>{"".join(rows)}</tbody></table></details><script type="module" src="/drawdown-filter.mjs"></script></section>')
