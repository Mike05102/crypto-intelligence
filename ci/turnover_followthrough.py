"""Prospective daily first recorded 30-day-volume ratio; observed 24h outcome.

The provider median is saved before the outcome exists. This is separate
from CI-S01 (its own strict 20-day baseline), not an execution backtest.
"""
from math import isfinite
from statistics import mean,median
from datetime import datetime,timezone
from html import escape
from ci.network_signals import timestamp
from ci.reference_archive import SLOT
from ci.turnover import DAY,slot_samples,MAX_SAMPLE_AGE
from ci.sources import SPECTRUM_LIVE

def number(x):
    return type(x) in (int,float) and isfinite(x)

def summarize(rows,built_at):
    cutoff=timestamp(built_at)
    samples=slot_samples([r for r in rows if 0<r['observed']<=r['retrieved']<=cutoff
                         and r['retrieved']-r['observed']<=MAX_SAMPLE_AGE])
    days=DAY//SLOT
    seen=set();groups={'high':[],'other':[]};states={'pending':0,'missing':0}
    first=None;last=None
    for slot,r in sorted(samples.items()):
        for sym,base in sorted(r.get('provider_median30',{}).items()):
            key=(sym,r['observed']//DAY)
            if key in seen or sym not in r['values'] or not number(base) or base<=0:continue
            price,volume,_=r['values'][sym]
            if not number(price) or price<=0 or not number(volume) or volume<0:continue
            seen.add(key)
            first=r['observed'] if first is None else min(first,r['observed'])
            last=r['observed'] if last is None else max(last,r['observed'])
            future=samples.get(slot+days)
            if (not future or abs(future['observed']-r['observed']-DAY)>2700
                or future['observed']<=r['retrieved'] or sym not in future['values']
                or not number(future['values'][sym][0]) or future['values'][sym][0]<=0):
                states['pending' if cutoff<(slot+days+1)*SLOT else 'missing']+=1
                continue
            change=future['values'][sym][0]/price-1
            if not isfinite(change):
                states['missing']+=1;continue
            groups['high' if volume/base>=2 else 'other'].append((key[1],change))
    stats={}
    for k,values in groups.items():
        n=len(values);nd=len({d for d,_ in values})
        stats[k]=dict(n=n,days=nd,up=sum(c>0 for _,c in values),
                      mean=mean(c for _,c in values) if n else None,
                      median=median(c for _,c in values) if n else None)
    return dict(registered=len(seen),first=first,last=last,**states,**stats,
                threshold=2,window_hours=24,tolerance_minutes=45,source_url=SPECTRUM_LIVE)

def render(market,language):
    s=(market or {}).get('turnover_archive',{}).get('followthrough')
    if not s or not s.get('registered'):return ''
    ja=language=='ja'
    h=s['high'];o=s['other']
    title='出来高2倍の翌日を追跡' if ja else 'Track the day after 2× turnover'
    heading=f'<h2>{title}</h2>'
    if h['days']<7 or o['days']<7:
        summary=(f'事前に記録した{s["registered"]}銘柄・日の観測のうち、翌日の比較成立{h["n"]+o["n"]}件。集計期間が7日以上になるまで成績を表示しません。'
                 if ja else f'Of {s["registered"]} asset-day observations registered in advance, {h["n"]+o["n"]} have comparable next-day prices. Results are shown once each group spans at least seven distinct days.')
        table=''
    else:
        summary=(f'翌日比較が成立した{h["n"]+o["n"]}件（欠測{s["missing"]}、判定待ち{s["pending"]}）。'
                 if ja else f'{h["n"]+o["n"]} comparable next-day observations; {s["missing"]} missing, {s["pending"]} pending.')
        cols=('倍率','比較数','上昇率','翌日中央値') if ja else ('Ratio','Count','Positive','Next-day median')
        table='<table class="search-report-table"><thead><tr>'+''.join(f'<th scope="col">{c}</th>' for c in cols)+'</tr></thead><tbody>'
        for label,g in [('≥ 2×',h),('< 2×',o)]:
            table+=f'<tr><th scope="row">{label}</th><td>{g["n"]}</td><td>{g["up"]/g["n"]:.1%}</td><td>{g["median"]:+.2%}</td></tr>'
        table+='</tbody></table>'
    note=('CoinSpectrumの公表30日中央値をその時点で保存し、銘柄ごとUTC日最初の観測を約24時間後（±45分）に同じ提供元で比較。未観測は除外。CI-S01の20日基準とは別の参考観測です。銘柄間の相関があり、将来予測や実売買成績ではありません。'
          if ja else 'The provider’s published 30-day median is retained before the outcome. First observation per asset and UTC day; compare the same source approximately 24 hours later (±45 minutes). Missing observations are excluded. Distinct from the formal CI-S01 20-day rule; correlated asset observations are not forecasts or executable returns.')
    label='元観測データ' if ja else 'Archived source observations'
    return (f'<section id="turnover-followthrough">{heading}<p>{escape(summary)}</p>{table}'
            f'<details class="source-details"><summary>{"集計方法・出典" if ja else "Method and source"}</summary><p>{escape(note)} '
            f'<a href="/turnover-observations.json">{label}</a> · <a href="{SPECTRUM_LIVE}">CoinSpectrum · CC BY 4.0</a></p></details></section>')
