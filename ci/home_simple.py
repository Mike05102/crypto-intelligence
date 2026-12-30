"""A single useful saved market table and server-rendered TOP3, without JS."""
from datetime import datetime
from decimal import Decimal
from html import escape
from math import isfinite, isclose
from ci.briefing import href, instant, name_map, rank_gainers, signed, spot_symbols, timestamp
from ci.sources import MARKET_TICKERS


def render_saved_table(market, language, slugs):
    ja = language == 'ja'
    base = '/' if ja else '/en/'
    eligible = spot_symbols(market['registry']['venue_notices'])
    built = datetime.fromisoformat(market['built_at'])
    rows = []
    for slug in set(slugs):
        symbol = slug.upper()
        q = market.get('latest_tickers', {}).get(symbol, {})
        price = q.get('value')
        if (symbol not in eligible or q.get('source_url') != MARKET_TICKERS or
                type(price) not in (int, float) or not isfinite(price) or price <= 0):
            continue
        try:
            observed, retrieved = map(datetime.fromisoformat, (q['time'], q['retrieved_at']))
            if any(t.tzinfo is None for t in (built, observed, retrieved)) or not observed <= retrieved <= built:
                continue
        except (KeyError, ValueError, TypeError, OverflowError):
            continue
        cap, usd, supply = (q.get(k) for k in ('cap_usd','amount_usd','reported_circulating'))
        if not (all(type(v) in (int,float) and isfinite(v) and v>0 for v in (cap,usd,supply)) and isclose(cap,usd*supply,rel_tol=.02)):
            cap = None
        change=q.get('change_24h')
        if type(change) not in (int,float) or not isfinite(change) or change < -1:
            change=None
        rows.append((symbol,price,cap,change,observed))
    rows.sort(key=lambda row:(-(row[2] or 0),row[0]))
    if not rows:
        return ''
    labels = ('銘柄','時価総額 USD','参考円価格','24h騰落') if ja else ('Asset','Market cap USD','Price JPY','24h change')
    def fmt(v):
        return format(Decimal(format(v,'.6g')),',f')
    header='<thead><tr>'+''.join(f'<th scope="col">{label}</th>' for label in labels)+'</tr></thead>'
    def compact(v):
        for scale,suffix in ((1e12,'T'),(1e9,'B'),(1e6,'M'),(1e3,'K')):
            if v>=scale:return format(v/scale,'.4g')+suffix
        return fmt(v)
    def body(group):
        out=[]
        for symbol,price,cap,change,observed in group:
            stamp = timestamp(observed.isoformat(),language)
            direction = 'up' if change is not None and change>0 else 'down' if change is not None and change<0 else 'flat'
            out.append(f'<tr data-saved-symbol="{symbol}"'+(f' data-cap-usd="{cap}"' if cap else '')+'>'+
                       f'<th scope="row">{href(base+"assets/"+symbol.lower()+"/",symbol)}</th><td title="{("$"+fmt(cap)) if cap else "—"}">{("$"+compact(cap)) if cap else "—"}</td>'+
                       f'<td>¥{fmt(price)}{stamp}</td><td data-direction="{direction}">{signed(change) if change is not None else "—"}</td></tr>')
        return ''.join(out)
    # One table with all available saved rows. CSS/JS can replace atomically.
    label='保存参考値（現在値ではありません）' if ja else 'Saved indicative values (not current quotes)'
    return (f'<section id="saved-market-prices" data-saved-count="{len(rows)}" data-eligible-count="{len(eligible)}">'
            f'<table aria-label="{label}">{header}<tbody>{body(rows)}</tbody></table>'
            f'<p class="saved-observation-label">{label} · {timestamp(max(r[4] for r in rows).isoformat(),language)} · {href("https://alternative.me/crypto/api/","Alternative.me")}</p></section>')


def render_saved_gainers(output, market, language, slugs):
    ja=language=='ja'
    base='/' if ja else '/en/'
    eligible=spot_symbols(market['registry']['venue_notices']) & {slug.upper() for slug in slugs}
    ranked=rank_gainers(market.get('latest_tickers',{}),eligible,instant(market['built_at']))
    if not ranked:
        return '', ''
    cards=[]
    for rank,(symbol,q) in enumerate(ranked,1):
        path=f'art/{symbol.lower()}.webp'
        picture=(f'<span class="asset-portrait-card"><span class="asset-portrait"><img src="/{path}" width="512" height="1024" alt="{symbol}" decoding="async"></span></span>' if (output/path).is_file() else '')
        cards.append(f'<a data-asset="{symbol}" data-change="{q["change_24h"]}" href="{base}assets/{symbol.lower()}/">'
                     f'<span class="gainer-rank" data-place="{rank}">#{rank}</span><strong class="gainer-change">{signed(q["change_24h"])}</strong>'
                     f'<strong class="gainer-ticker">{symbol}</strong>{picture}{timestamp(q["time"],language)}</a>')
    stamp=timestamp(max(q['time'] for _,q in ranked),language)
    note=('保存観測 · ' if ja else 'Saved observation · ')+stamp
    return ''.join(cards),note
