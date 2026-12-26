"""Aligned daily return comovement against leave-one-out crypto peer means."""
from math import fsum, isfinite, log, sqrt
from statistics import median
from html import escape
from datetime import datetime
from ci.drawdown_report import select_window
from ci.briefing import href, name_map, timestamp


def log_changes(prices):
    return [log(b)-log(a) for a,b in zip(prices,prices[1:])]


def relation(peer, coin):
    if len(peer)!=len(coin) or len(peer)<30 or not all(isfinite(x) for x in peer+coin):
        return None
    n=len(peer)
    a,b=fsum(peer)/n,fsum(coin)/n
    dx,dy=[x-a for x in peer],[y-b for y in coin]
    v,w=fsum(x*x for x in dx),fsum(y*y for y in dy)
    # Constant series are undefined, not zero correlation.
    if v<=1e-20 or w<=1e-20:
        return None
    r=max(-1.,min(1.,fsum(x*y for x,y in zip(dx,dy))/sqrt(v*w)))
    peer_down=[y for x,y in zip(peer,coin) if x<0]
    return dict(corr=r,down_count=len(peer_down),co_down=sum(y<0 for y in peer_down),n=n)


def compute(market):
    # Same reviewed cohort, fixed common calendar, no price fallback. Each
    # asset is excluded from its own equal-weight peer reference on every day.
    sixty=select_window(market,days=60,include_prices=True)
    if not sixty or len(sixty['rows'])<11:return None
    records=sixty['rows'];series={r['symbol']:log_changes(r['prices']) for r in records}
    count=len(series)
    total=[fsum(values[i] for values in series.values()) for i in range(60)]
    rows=[]
    for record in records:
        symbol=record['symbol'];own=series[symbol]
        peers=[(total[i]-own[i])/(count-1) for i in range(60)]
        x=relation(peers[-30:],own[-30:]);y=relation(peers,own)
        if not x or not y:continue
        rows.append(dict(symbol=symbol,reference=record['attribution'],retrieved_at=record['retrieved_at'],
                         corr60=y['corr'],**x))
    if len(rows)<10:return None
    return dict(start=sixty['end']-30*86400,end=sixty['end'],start60=sixty['start'],eligible=sixty['eligible'],
                rows=rows,cohort=count,btc_present='BTC' in series,
                retrieved=[r['retrieved_at'] for r in records])


def comovement_report(market,language):
    if not market.get('registry',{}).get('venue_notices') or not market.get('history'):return ''
    report=compute(market)
    if not report:return ''
    ja=language=='ja';rows=report['rows'];n=len(rows);cohort=report['cohort']
    mid=median(r['corr'] for r in rows);high=sum(r['corr']>=.7 for r in rows)
    summary=(f'国内現物取扱の資料確認済み{report["eligible"]}銘柄のうち、同じ61日分の終値が揃う{cohort}銘柄を比較対象としました。各銘柄と自身を除いた他銘柄の日次平均騰落率との30日相関を計算できたのは{n}銘柄。中央値は{mid:+.2f}、0.70以上は{high}銘柄でした。' if ja else
             f'Of {report["eligible"]} assets with documented Japan spot access, {cohort} have the same 61 daily closes and form the comparison cohort. For {n} assets we can calculate correlation against the other assets: median 30-day correlation {mid:+.2f}, with {high} at 0.70 or higher.')
    missing=('BTCの日足は今回の比較対象に含まれません。BTCとの相関ではありません。' if ja else 'BTC is not included in this window; these are not correlations against Bitcoin.') if not report['btc_present'] else ''
    desc=('USD確定日足の対数騰落率 ln(当日終値/前日終値) を使用。銘柄ごとに自分自身を除いた残りの対数騰落率を均等加重平均し、その日次系列と銘柄自身のピアソン相関を30日、60日で算出します。+1に近いほど連動し、0付近は線形関係が弱く、−1は逆方向です。同時下落回数は、比較対象の平均が下がった日を分母にした実測値。30日と60日で同じ構成銘柄を使います。時価総額加重指数ではなく、欠損日や保存チャートを補完しません。分散ゼロは未算出。因果関係、将来の連動、リスク分散の保証ではありません。' if ja else
          'Use closed daily USD log returns, ln(close / previous close). For each asset, the daily equal-weight mean of the other assets is the reference; calculate Pearson correlation against it for both 30 and 60 days. Near +1 indicates similar daily moves, near zero a weak linear relation, and −1 opposite moves. Co-declines count days both fell among days the peer mean fell. Both windows use the same cohort. This is not a capitalization-weighted index. Missing days and saved chart fallback data are excluded; zero variance is undefined. These observations establish neither causation nor future behavior or diversification.')
    head='仮想通貨の市場連動性・同時下落の比較' if ja else 'Crypto market comovement and co-declines'
    labels=('銘柄','30日相関','60日相関','比較群下落日の同時下落') if ja else ('Asset','30d corr.','60d corr.','Co-down on peer down days')
    names=name_map(market['registry']);cells=[]
    for r in sorted(rows,key=lambda r:r['symbol']):
        name=r['symbol']+(' '+names.get(r['symbol'],'') if ja else '')
        cells.append(f'<tr data-comovement-symbol="{escape(r["symbol"],quote=True)}" data-market-comovement-name="{escape(name,quote=True)}"><th scope="row">{escape(name)}<br>{href(r["reference"],"日足出典" if ja else "Daily source")}</th><td>{r["corr"]:+.2f}</td><td>{r["corr60"]:+.2f}</td><td>{r["co_down"]}/{r["down_count"]}</td></tr>')
    retrievals=[datetime.fromisoformat(x) for x in report['retrieved']]
    columns=''.join(f'<th scope="col">{escape(label)}</th>' for label in labels)
    return (f'<section id="market-comovement"><h2>{head}</h2><p class="research-answer" data-comovement-count="{n}">{escape(summary)}</p>'
            f'<p>{escape(missing)}</p>'
            f'<p>30{"日" if ja else "d"}: {timestamp(report["start"],language)} – {timestamp(report["end"],language)}; 60{"日" if ja else "d"}: {timestamp(report["start60"],language)} – {timestamp(report["end"],language)}</p>'
            f'<p>{"取得範囲" if ja else "Retrieval range"}: {timestamp(min(retrievals).isoformat(),language)} – {timestamp(max(retrievals).isoformat(),language)} · {href("https://cryptokeyhole.com/data-access/","CryptoKeyhole · CC BY 4.0")}</p>'
            f'<p>{escape(desc)}</p><details id="market-comovement-results"><summary>{n}{"銘柄を比較" if ja else " assets to compare"}</summary><div id="market-comovement-filter" hidden><label for="market-comovement-query">{"銘柄を検索" if ja else "Find an asset"}</label> <input id="market-comovement-query" type="search" autocomplete="off"><p id="market-comovement-count" role="status" aria-live="polite"></p></div><table class="search-report-table" id="market-comovement-table"><thead><tr>{columns}</tr></thead><tbody>{"".join(cells)}</tbody></table></details><script type="module" src="/drawdown-filter.mjs"></script></section>')
