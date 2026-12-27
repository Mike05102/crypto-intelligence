"""Compare already-published USD reference feeds without treating them as quotes."""
from datetime import datetime
from math import isfinite
from html import escape
from statistics import median
from ci.briefing import href, timestamp
from ci.sources import MARKET_TICKERS, SPECTRUM_LIVE

ASSETS=('BTC','ETH','XRP','SOL','ADA','DOGE')
MAX_GAP_SECONDS=600
MAX_AGE_SECONDS=3600

def compare(market):
    if not market:
        return []
    try:
        built=datetime.fromisoformat(market['built_at'])
        if built.utcoffset() is None:
            return []
    except (KeyError,TypeError,ValueError):
        return []
    result=[]
    for symbol in ASSETS:
        try:
            a=market['latest_tickers'][symbol]
            b=market['indicative_usd'][symbol]
            if a['source_url']!=MARKET_TICKERS or b['source_url']!=SPECTRUM_LIVE:
                continue
            prices=(a['amount_usd'],b['amount_usd'])
            if any(type(v) not in (float,int) or not isfinite(v) or v<=0 for v in prices):
                continue
            t1,r1,t2,r2=(datetime.fromisoformat(v) for v in (a['time'],a['retrieved_at'],b['time'],b['retrieved_at']))
            if not all(t.utcoffset() is not None for t in (t1,r1,t2,r2)):
                continue
            if not (t1<=r1<=built and t2<=r2<=built):
                continue
            if max((built-t1).total_seconds(),(built-t2).total_seconds())>MAX_AGE_SECONDS:
                continue
            gap=abs((t2-t1).total_seconds())
            change=prices[1]/prices[0]-1
            if gap>MAX_GAP_SECONDS or not isfinite(change):
                continue
            result.append({'symbol':symbol,'a':prices[0],'b':prices[1],'t1':t1.isoformat(),'t2':t2.isoformat(),
                           'r1':r1.isoformat(),'r2':r2.isoformat(),'gap':gap,'change':change})
        except (KeyError,TypeError,ValueError,OverflowError):
            continue
    return result

def render(market, language):
    rows=compare(market)
    if not rows:
        return ''
    ja=language=='ja'; base='/' if ja else '/en/'
    title='なぜ仮想通貨の価格はサイトによって違う？同じUSD参考価格の実測比較' if ja else 'Why do crypto prices differ by website? Observed USD reference price comparison'
    med=median(abs(r['change']) for r in rows)
    summary=(f'既存の2配信で同じ銘柄の正規USD観測が揃った{len(rows)}/{len(ASSETS)}銘柄を比較。絶対差の中央値は{med:.3%}でした。' if ja else
             f'Compare {len(rows)} of {len(ASSETS)} assets with valid saved USD observations in both feeds. Median absolute difference: {med:.3%}.')
    method=('Alternative.me（A）の公表USD価格とCoinSpectrum（B）の複数市場USD参考中央値を比較。差＝(B÷A−1)×100%。保存ビルド時点から1時間以内、両観測の時間差10分以内、同一銘柄かつUSDのみ。時刻が近いだけで完全な同時刻・同じ集計市場ではありません。古いcatalog等は除外しています。'
            if ja else 'Compare Alternative.me published USD reference (A) with CoinSpectrum multi-venue USD median (B). Difference = (B/A−1)×100%. Each observation was within one hour of the saved build and the pair within ten minutes, for the same asset in USD. They are not perfectly simultaneous and may aggregate different markets; old catalog values are excluded.')
    limitation=('二つの参考配信の観測差であり、現在価格、取引所間スプレッド、売買価格、裁定利益ではありません。価格表示が異なる要因には対象市場・集計方法・観測時刻・通貨換算があります。この表から原因を一意には特定できません。国内の値段は各業者の買値・売値・数量・手数料を確認してください。'
                if ja else 'This is a difference between two reference observations, not a current price, exchange spread, executable bid/ask or arbitrage profit. Differences can reflect market coverage, aggregation, observation time and currency conversion; this table cannot identify one cause. For domestic quotes, check each operator’s bid/ask, quantity and fees.')
    cols=('銘柄','A USD・観測','B USD・観測','B−A 比率・時刻差') if ja else ('Asset','A USD, observed','B USD, observed','B vs A, time gap')
    cells=''.join(f'<tr data-feed-asset="{r["symbol"]}"><th scope="row">{href(base+"assets/"+r["symbol"].lower()+"/",r["symbol"])}</th>'
                  f'<td>USD {r["a"]:,.7g}<br>{timestamp(r["t1"],language)}</td><td>USD {r["b"]:,.7g}<br>{timestamp(r["t2"],language)}</td>'
                  f'<td>{r["change"]:+.3%}<br>{r["gap"]:.0f}{"秒" if ja else "s"}</td></tr>' for r in rows)
    source=href('https://alternative.me/crypto/api/','Alternative.me')+' · '+href('https://coin-spectrum.com/api/','CoinSpectrum · CC BY 4.0')+' · '+href('/market.json','保存観測JSON' if ja else 'Saved observations JSON')
    faq=href('https://bitflyer.com/ja-jp/faq/4-9','bitFlyer：表示価格と購入価格等の違い（公式）' if ja else 'bitFlyer official FAQ: indicative and purchase prices (Japanese)')
    guide=href(base+'guides/japan-crypto-spot-check/','国内円価格を確かめる手順' if ja else 'How to verify a Japan JPY quote')
    return (f'<section id="price-feed-comparison" data-feed-count="{len(rows)}"><h3>{escape(title)}</h3><p>{escape(summary)}</p>'
            f'<div class="world-scroll" role="region" aria-label="{escape(title,quote=True)}" tabindex="0"><table><thead><tr>'+
            ''.join(f'<th scope="col">{escape(c)}</th>' for c in cols)+f'</tr></thead><tbody>{cells}</tbody></table></div>'
            f'<p>{escape(method)}</p><p>{escape(limitation)}</p><p class="market-meta">{source} · {faq} · {guide}</p></section>')
