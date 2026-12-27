"""Render quantity-to-yen reference calculations with explicit source clocks."""
from datetime import date, datetime, timezone
from decimal import Decimal, InvalidOperation
from html import escape
from math import isfinite, isclose
from ci.sources import ECB_FX, SPECTRUM_LIVE

QUANTITIES = {
    'BTC': ('0.001','0.01','0.1'),
    'ETH': ('0.01','0.1','1'),
    'XRP': ('1','10','100'),
    'SOL': ('1','10','100'),
    'ADA': ('1','10','100'),
    'DOGE': ('1','10','100'),
}

def observation(market, symbol):
    """Require a matched original USD observation and reconciled saved ECB conversion."""
    if not market or symbol not in QUANTITIES:
        return None
    try:
        usd = market['indicative_usd'][symbol]
        jpy = market['indicative_jpy'][symbol]
        if usd['source_url'] != SPECTRUM_LIVE or jpy['source_url'] != ECB_FX:
            return None
        observed, received, fx_received, built = [datetime.fromisoformat(v) for v in
            (usd['time'],usd['retrieved_at'],jpy['rate_retrieved_at'],market['built_at'])]
        if not all(v.utcoffset() is not None for v in (observed,received,fx_received,built)):
            return None
        if not observed <= received <= built or not fx_received <= built:
            return None
        fx_day=date.fromisoformat(jpy['fx_day'])
        if not 0 <= (observed.astimezone(timezone.utc).date()-fx_day).days <= 7:
            return None
        amounts=(usd['amount_usd'],jpy['amount_jpy'])
        if any(type(v) not in (int,float) or not isfinite(v) or v <= 0 for v in amounts):
            return None
        dollars, yen, usd_eur, jpy_eur=map(lambda v:Decimal(str(v)),(*amounts,jpy['usd_per_eur'],jpy['jpy_per_eur']))
        if any(not v.is_finite() or v<=0 for v in (dollars,yen,usd_eur,jpy_eur)):
            return None
        if not isclose(float(dollars*jpy_eur/usd_eur),float(yen),rel_tol=1e-10):
            return None
        return {'observed': observed.isoformat(),'received':received.isoformat(),'fx_received':fx_received.isoformat(),
                'fx_day':fx_day.isoformat(),'usd_eur':usd_eur,'jpy_eur':jpy_eur,'yen':yen}
    except (KeyError, TypeError, ValueError, InvalidOperation, OverflowError):
        return None

def render(market,symbol,language):
    from ci.briefing import href, timestamp
    data=observation(market,symbol)
    if not data:
        return ''
    ja=language=='ja'; base='/' if ja else '/en/'
    # Significant digits avoid implying arbitrary precision for a reference quote.
    def fmt(value):
        return format(Decimal(format(value,'.6g')),',f')
    title=f'{symbol}の日本円参考価格・数量換算' if ja else f'{symbol} indicative JPY price and quantity conversion'
    note=('海外複数市場のUSD価格をECB公表為替で円換算した保存時点の参考額。現在値や国内円建て約定価格ではありません。数量換算はこの同一観測値の単純な掛け算で、手数料・スプレッドを含みません。他の出典・時点の参考価格とは一致しないことがあります。'
          if ja else 'Saved indicative value, converting a multi-venue USD observation using a published ECB exchange rate. Not a current or executable domestic JPY quote. Quantity conversions multiply this same observation, excluding fees and spreads. Other feeds or observation times can differ.')
    rate=f'ECB {data["fx_day"]} · 1 EUR = {data["usd_eur"]} USD = {data["jpy_eur"]} JPY'
    rows=''.join(f'<tr><th scope="row">{q} {symbol}</th><td>¥{fmt(data["yen"]*Decimal(q))}</td></tr>' for q in QUANTITIES[symbol])
    return (f'<section id="asset-price-reference"><h2>{escape(title)}</h2>'
            f'<p><data value="{data["yen"]}">1 {symbol} ≈ ¥{fmt(data["yen"])}</data> · {timestamp(data["observed"],language)} · {href(SPECTRUM_LIVE,"CoinSpectrum · CC BY 4.0")}</p>'
            f'<p>{href(ECB_FX,rate)} · {("価格取得" if ja else "Price retrieved")} {timestamp(data["received"],language)} · {("為替取得" if ja else "FX retrieved")} {timestamp(data["fx_received"],language)}</p>'
            f'<p>{escape(note)}</p><table><thead><tr><th scope="col">{("数量" if ja else "Quantity")}</th><th scope="col">{("参考円換算" if ja else "Indicative JPY")}</th></tr></thead><tbody>{rows}</tbody></table>'
            f'<p>{href(base+"?lang="+language+"#signals/"+symbol+"/chart",("価格推移チャート" if ja else "Price history chart"))} · {href(base+"#market-table",("他の銘柄の参考価格" if ja else "Other assets’ reference prices"))}</p></section>')
