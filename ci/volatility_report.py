"""Same-window daily-close volatility and observed large-move frequency."""
from datetime import datetime
from html import escape
from math import isfinite,log,sqrt
from statistics import median,stdev
from ci.drawdown_report import select_window,path_metrics
from ci.briefing import href,name_map,timestamp

DAYS=30
THRESHOLD=.05


def metrics(prices):
    if len(prices)!=DAYS+1 or any(type(x) not in (float,int) or not isfinite(x) or x<=0 for x in prices):
        return None
    ratios=[b/a for a,b in zip(prices,prices[1:])]
    if any(not isfinite(x) or x<=0 for x in ratios):return None
    logs=[log(x) for x in ratios]
    daily=stdev(logs)
    change=prices[-1]/prices[0]-1
    if not isfinite(change):return None
    return dict(daily=daily,annual=daily*sqrt(365),up=sum(x>=1+THRESHOLD for x in ratios),
                down=sum(x<=1-THRESHOLD for x in ratios),worst=min(ratios)-1,change=change)


def compute(market):
    if not market.get('history') or not market.get('registry',{}).get('venue_notices'):return None
    window=select_window(market,days=DAYS,include_prices=True)
    if not window:return None
    rows=[]
    for r in window['rows']:
        m=metrics(r['prices'])
        if m is not None:
            drawdown=path_metrics(r['prices'])
            if drawdown is not None:rows.append(dict(symbol=r['symbol'],reference=r['attribution'],retrieved_at=r['retrieved_at'],max_drawdown=drawdown['max_drawdown'],**m))
    if len(rows)<10:return None
    return dict(start=window['start'],end=window['end'],eligible=window['eligible'],rows=rows,
                median_daily=median(r['daily'] for r in rows),
                median_annual=median(r['annual'] for r in rows),any_down=sum(r['down']>0 for r in rows),
                median_down=median(r['down'] for r in rows))


def report(market,language,slugs=()):
    data=compute(market)
    if not data:return ''
    ja=language=='ja';rows=data['rows'];n=len(rows)
    heading='仮想通貨のボラティリティ比較：30日の日々の値動きと大幅下落の日数' if ja else 'Crypto volatility comparison: 30 days of daily moves and large-loss days'
    summary=(f'国内個人口座の現物取扱根拠を確認済みの{data["eligible"]}銘柄中、同じ31日分の確定USD終値が揃う{n}銘柄を比較。日次ボラティリティ中央値は{data["median_daily"]:.2%}（参考年率{data["median_annual"]:.2%}）。1日で5%以上下落した銘柄は{data["any_down"]}/{n}、下落日数の中央値は{data["median_down"]:g}日です。'
             if ja else f'Compare {n} of {data["eligible"]} assets with documented Japan individual spot access and 31 consecutive closed USD prices on the same dates. Median daily volatility: {data["median_daily"]:.2%} (annualized reference {data["median_annual"]:.2%}). {data["any_down"]}/{n} assets had at least one daily loss of 5% or more; median loss-day count: {data["median_down"]:g}.')
    examples=[]
    for s in ('ETH','XRP','SOL'):
        r=next((r for r in rows if r['symbol']==s),None)
        if r:
            examples.append(f'{s} 日次{r["daily"]:.2%}・5%以上下落{r["down"]}日・30日{r["change"]:+.2%}' if ja else f'{s}: daily {r["daily"]:.2%}, {r["down"]} loss days of 5% or more, 30-day return {r["change"]:+.2%}')
    absent=('BTCは適格な確定日足が揃わず今回の比較対象外です。' if ja else 'BTC is excluded because complete eligible daily closes are unavailable.') if not any(r['symbol']=='BTC' for r in rows) else ''
    method=('ボラティリティは上昇・下落の方向ではなく日々の変化率のばらつき。終値Pの対数収益 rₜ=ln(Pₜ/Pₜ₋₁)、日次標本標準偏差 σ=sqrt(Σ(rₜ−平均r)²/29) を使用。30日間の値から参考年率 σ×√365 も表示しますが、1年間の予想値ではありません。5%以上の上昇・下落日数は単純日次騰落率で別に数え、最悪日も単純騰落率です。日中高安・取引手数料・円換算・別配信や欠損補完を含みません。低い日次σでも継続下落はあり得ます。移行・取引停止等がある銘柄では価格比較の解釈にも注意が必要です。予測ではなく、共通期間の歴史的観測です。' if ja else
            'Volatility describes the dispersion, not direction, of daily moves. Log return rₜ=ln(Pₜ/Pₜ₋₁); daily sample standard deviation σ=sqrt(Σ(rₜ−mean r)²/29). The annualized comparison σ×√365 is a convention, not a one-year forecast. Gain/loss day counts use simple daily returns at +5%/−5% or beyond; the worst day is also a simple return. No intraday extrema, fees, JPY conversion, alternate feed or gap filling. Low daily σ can coexist with sustained losses. Interpret prices carefully during token migration or trading suspensions. These are common-window historical observations, not predictions.')
    names=name_map(market['registry']);cells=[]
    for r in sorted(rows,key=lambda r:(-r['daily'],r['symbol'])):
        symbol=r['symbol'];name=symbol+(' '+names.get(symbol,'') if ja else '')
        base='/' if ja else '/en/'
        label=href(base+'assets/'+symbol.lower()+'/#historical-price-risk',name) if symbol.lower() in slugs else escape(name)
        cells.append(f'<tr data-volatility-symbol="{escape(symbol,quote=True)}" data-volatility-name="{escape(name,quote=True)}"><th scope="row">{label}<br>{href(r["reference"],"日足出典" if ja else "Daily source")}</th>'
                     f'<td>{r["daily"]:.2%}<br><small>{"年率" if ja else "Annualized"} {r["annual"]:.2%}</small></td><td>+{r["up"]} / −{r["down"]}</td><td>{r["worst"]:+.2%}</td><td>{r["change"]:+.2%}</td></tr>')
    labels=('銘柄','日次σ','±5%の日数','最悪日','30日') if ja else ('Asset','Daily σ','±5% days','Worst day','30d return')
    columns=''.join(f'<th scope="col">{escape(label)}</th>' for label in labels)
    retr=[datetime.fromisoformat(r['retrieved_at']) for r in rows]
    return (f'<section id="volatility"><h2>{escape(heading)}</h2><p class="research-answer" data-volatility-count="{n}" data-volatility-loss-assets="{data["any_down"]}">{escape(summary)}</p>'
            f'<p>{escape(" · ".join(examples))} {escape(absent)}</p><p>{"観測区間" if ja else "Observation window"}: {timestamp(data["start"],language)} – {timestamp(data["end"],language)} · '
            f'{"取得時刻" if ja else "Retrieval"}: {timestamp(min(retr).isoformat(),language)} – {timestamp(max(retr).isoformat(),language)} · {href("https://cryptokeyhole.com/data-access/","CryptoKeyhole · CC BY 4.0")}</p><p>{escape(method)}</p>'
            f'<details><summary>{n}{"銘柄の値動きを比較" if ja else " assets to compare"}</summary><div id="volatility-filter" hidden><label for="volatility-query">{"銘柄を検索" if ja else "Find an asset"}</label> <input id="volatility-query" type="search" autocomplete="off"><p id="volatility-count" role="status" aria-live="polite"></p></div><table class="search-report-table" id="volatility-table"><thead><tr>{columns}</tr></thead><tbody>{"".join(cells)}</tbody></table></details><script type="module" src="/drawdown-filter.mjs"></script></section>')
