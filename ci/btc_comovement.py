"""Historical BTC versus non-BTC daily returns, with explicitly separate feeds."""
from html import escape
from statistics import median
from datetime import datetime
from ci.briefing import href,name_map,timestamp
from ci.btc_coinlore_daily import compute as btc_data
from ci.drawdown_report import select_window,DAY
from ci.market_comovement import log_changes,relation
from ci.sources import COINLORE_CREDIT,COINLORE_DOCS

def compute(market):
    if not market or not market.get('history') or not market.get('registry',{}).get('venue_notices'):
        return None
    btc=btc_data(market)
    other=select_window(market,days=60,include_prices=True)
    if not btc or not other or btc['end']!=other['end'] or btc['end']!=btc['target']:
        return None
    required=range(other['start'],other['end']+1,DAY)
    closes={row['end']:row['close'] for row in btc['source']['rows']}
    if len(required)!=61 or not all(t in closes for t in required):
        return None
    reference=log_changes([closes[t] for t in required])
    short=reference[-30:]
    up=sum(x>0 for x in short);down=sum(x<0 for x in short);flat=30-up-down
    records=[row for row in other['rows'] if row['symbol'] not in {'BTC','WBTC'}]
    rows=[]
    for record in records:
        own=log_changes(record['prices'])
        a=relation(short,own[-30:]);b=relation(reference,own)
        if not a or not b:continue
        rows.append(dict(symbol=record['symbol'],corr30=a['corr'],corr60=b['corr'],
                         co_up=sum(x>0 and y>0 for x,y in zip(short,own[-30:])),
                         co_down=a['co_down'],source=record['attribution'],retrieved_at=record['retrieved_at']))
    if not rows:return None
    return dict(start=other['start'],end=other['end'],eligible=other['eligible'],cohort=len(records),wrapped_excluded=sum(row["symbol"]=="WBTC" for row in other["rows"]),
                btc_retrieved=btc['source']['retrieved_at'],btc_saved_count=btc['closes'],
                btc_saved_missing=btc['missing'],up=up,down=down,flat=flat,rows=rows)

def render(market,language):
    report=compute(market)
    if not report:return ''
    ja=language=='ja';base='/' if ja else '/en/';rows=report['rows'];n=len(rows)
    ranked=sorted(rows,key=lambda r:(-r['corr30'],r['symbol']))
    mid30=median(r['corr30'] for r in rows);mid60=median(r['corr60'] for r in rows)
    higher=sum(r['corr30']>=.7 for r in rows)
    heading='ビットコインとアルトコインの価格は連動する？BTCとの30日・60日相関' if ja else 'Do Bitcoin and altcoin prices move together? BTC 30- and 60-day correlations'
    summary=(f'国内個人現物の資料対象{report["eligible"]}銘柄中、BTC・WBTC以外で同じ61日分の確定USD終値が揃った{report["cohort"]}銘柄。両期間の相関を算出できた{n}銘柄の中央値は30日{mid30:+.2f}、60日{mid60:+.2f}。30日相関0.70以上は{higher}銘柄。'
             if ja else f'Of {report["eligible"]} assets with documented Japan individual spot access, {report["cohort"]} assets excluding BTC and WBTC have the same 61 closed USD observations. For {n} with both correlations defined, median 30-day correlation {mid30:+.2f}, 60-day {mid60:+.2f}; {higher} have 30-day correlation at least 0.70.')
    extremes=(f'30日相関の最高は{ranked[0]["symbol"]} {ranked[0]["corr30"]:+.2f}、最低は{ranked[-1]["symbol"]} {ranked[-1]["corr30"]:+.2f}。この期間の実測順位であり、銘柄の優劣・投資順位ではありません。' if ja else
              f'Highest 30-day correlation: {ranked[0]["symbol"]} {ranked[0]["corr30"]:+.2f}; lowest: {ranked[-1]["symbol"]} {ranked[-1]["corr30"]:+.2f}. Historical statistical order, not an asset quality or investment ranking.')
    up_total=sum(r['co_up'] for r in rows);down_total=sum(r['co_down'] for r in rows)
    up_den=n*report['up'];down_den=n*report['down']
    up_pct=f'{up_total/up_den:.1%}' if up_den else '—'
    down_pct=f'{down_total/down_den:.1%}' if down_den else '—'
    answer=(f'BTCが上がった日、対象銘柄も上がった割合は{up_pct}（{up_total}/{up_den}銘柄×日）。BTCが下がった日は{down_pct}（{down_total}/{down_den}銘柄×日）が同時下落。' if ja else
            f'On BTC up days, {up_pct} ({up_total}/{up_den} asset-days) also rose. On BTC down days, {down_pct} ({down_total}/{down_den} asset-days) also fell.')
    direction=(f'直近30日のBTC上昇日は{report["up"]}日、下落日は{report["down"]}日、変化ゼロは{report["flat"]}日。同方向日数の分母はBTC上昇日または下落日です。集計単位は銘柄×日、独立な試行回数ではありません。WBTCはBTC連動を目的とする別トークンとして集計から除外します。' if ja else
               f'In the last 30 days, BTC rose on {report["up"]}, fell on {report["down"]} and was exactly unchanged on {report["flat"]} days. Direction counts use BTC up or down days as their denominators. Asset-days are not independent trials. WBTC is excluded because it is designed to track BTC.')
    detail=('BTCはCoinLore ID 90の確定UTC日足、BTC以外はCryptoKeyholeの確定UTC USD終値。両配信のUTC終了日を厳密に揃え、ビルド日から2日前を共通終了日とする61連続終値だけを使用。BTC保存版に終了日や必要日がない場合は比較を出しません。対数収益 rₜ=ln(Pₜ/Pₜ₋₁)、ピアソン相関 ρ=Σ((x−平均x)(y−平均y))/√(Σ(x−平均x)²Σ(y−平均y)²)。分散ゼロは未算出、上昇/下落は対数収益の正/負、ゼロは別扱い。価格配信の集計方法が異なる限界があり、因果・将来の連動・分散効果を保証しません。既存の同一配信研究や売買シグナルには混ぜていません。' if ja else
            'BTC uses CoinLore ID 90 completed UTC candles; non-BTC assets use CryptoKeyhole closed UTC USD observations. Match their exact UTC ending boundaries and require 61 consecutive closes ending two days before build day. No result if the saved BTC source lacks that window. Log return rₜ=ln(Pₜ/Pₜ₋₁); Pearson ρ=Σ((x−mean x)(y−mean y))/√(Σ(x−mean x)²Σ(y−mean y)²). Zero variance is undefined; positive/negative returns indicate up/down, exact zero is separate. Different source aggregation methods limit comparability. No causation, future association, or diversification guarantee; not mixed into the same-feed research or trading signals.')
    names=name_map(market['registry'])
    cells=[]
    for r in ranked:
        s=r['symbol'];label=s+(' '+names.get(s,'') if ja else '')
        cells.append(f'<tr data-btc-correlation-symbol="{escape(s,quote=True)}"><th scope="row">{href(base+"assets/"+s.lower()+"/",label)}<br>{href(r["source"],"日足出典" if ja else "Daily source")}</th><td>{r["corr30"]:+.2f}</td><td>{r["corr60"]:+.2f}</td><td>{r["co_up"]}/{report["up"] if report["up"] else "—"}</td><td>{r["co_down"]}/{report["down"] if report["down"] else "—"}</td></tr>')
    headings=('銘柄','30日ρ','60日ρ','BTC上昇日の上昇','BTC下落日の下落') if ja else ('Asset','30d ρ','60d ρ','Up on BTC up days','Down on BTC down days')
    columns=''.join(f'<th scope="col">{escape(h)}</th>' for h in headings)
    retrievals=[datetime.fromisoformat(r['retrieved_at']) for r in rows]
    btc_scope=(f'BTC保存確定日足{report["btc_saved_count"]}件（保存範囲内欠損{report["btc_saved_missing"]}日）' if ja else f'BTC saved closes: {report["btc_saved_count"]} ({report["btc_saved_missing"]} missing days in saved range)')
    return (f'<section id="btc-altcoin-correlation"><h2>{escape(heading)}</h2><p class="research-answer" data-btc-correlation-count="{n}" data-co-up="{up_total}/{up_den}" data-co-down="{down_total}/{down_den}">{escape(answer)}</p><p>{escape(direction)}</p><p>{escape(summary)}</p><p>{escape(extremes)}</p>'
            f'<p>30d: {timestamp(report["end"]-30*DAY,language)} – {timestamp(report["end"],language)} · 60d: {timestamp(report["start"],language)} – {timestamp(report["end"],language)}</p>'
            f'<p>{escape(btc_scope)} · BTC {timestamp(report["btc_retrieved"],language)} · {href(COINLORE_CREDIT,"Data provided by CoinLore")} · {href(COINLORE_DOCS,"API & terms")}<br>'
            f'{"非BTC取得" if ja else "Non-BTC retrieval"}: {timestamp(min(retrievals).isoformat(),language)} – {timestamp(max(retrievals).isoformat(),language)} · {href("https://cryptokeyhole.com/data-access/","CryptoKeyhole · CC BY 4.0")}</p>'
            f'<p>{escape(detail)}</p><details id="btc-altcoin-correlation-results"><summary>{n}{"銘柄の相関・同方向日数（30日相関の高い順）" if ja else " assets, ranked by 30d correlation"}</summary>'
            f'<table class="search-report-table"><thead><tr>{columns}</tr></thead><tbody>{"".join(cells)}</tbody></table></details></section>')
