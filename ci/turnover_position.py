"""Comparable spot-turnover ranking and reciprocal per-asset context."""
from datetime import timedelta
from html import escape
from math import isfinite, isclose
from ci.briefing import instant, spot_symbols, timestamp
from ci.sources import SPECTRUM_LIVE

def turnover_rank_rows(market, slugs):
    """Only one provider publication; 24h USD turnover / its 30-day median."""
    if not isinstance(market, dict) or not market.get('built_at'):
        return None, []
    try:
        now = instant(market['built_at'])
        eligible = spot_symbols(market.get('registry', {}).get('venue_notices', []))
    except (ValueError, TypeError, KeyError):
        return None, []
    groups = {}
    def valid_num(x):
        return type(x) in (float, int) and isfinite(x)
    for symbol, row in market.get('rolling_turnover', {}).items():
        if symbol not in eligible or symbol.lower() not in slugs or row.get('source_url') != SPECTRUM_LIVE:
            continue
        v, baseline = row.get('volume_usd_24h'), row.get('volume_median_usd_30d')
        if not valid_num(v) or v < 0 or not valid_num(baseline) or baseline <= 0 or row.get('volume_median_days') != 30:
            continue
        try:
            observed, retrieved = instant(row['time']), instant(row['retrieved_at'])
            if not now-timedelta(hours=1) <= observed <= retrieved <= now:
                continue
        except (ValueError, TypeError, KeyError):
            continue
        change = None
        ctx = row.get('price_context') or {}
        try:
            prior_at, price, prior = instant(ctx['prior_at']), row['amount_usd'], ctx['prior_usd']
            delta = observed-prior_at
            if (timedelta(hours=23) <= delta <= timedelta(hours=25)
                and valid_num(price) and price > 0 and valid_num(prior) and prior > 0
                and valid_num(ctx.get('change')) and isclose(price/prior-1, ctx['change'], rel_tol=1e-7, abs_tol=1e-9)):
                change = price/prior-1
        except (ValueError, TypeError, KeyError):
            pass
        ratio = v/baseline
        if isfinite(ratio):
            groups.setdefault(observed, []).append((symbol, ratio, v, change))
    if not groups:
        return None, []
    when = max(groups)
    return when, sorted(groups[when], key=lambda x: (-x[1], x[0]))


def ranked_asset_link(ranked, symbol, language):
    """The ordinal follows the ranking's ratio-descending, ticker-tie ordering."""
    when, rows = ranked
    if not when:
        return ''
    position = next((i for i,row in enumerate(rows, 1) if row[0] == symbol), None)
    if position is None:
        return ''
    ja=language=='ja'
    base='/' if ja else '/en/'
    label=(f'出来高倍率順 {position} / {len(rows)}銘柄' if ja else f'Turnover ratio rank {position} of {len(rows)} assets')
    url=base+'guides/crypto-volume-spike/#turnover-ratio-ranking'
    comparison='全銘柄の倍率・価格変化を比較' if ja else 'Compare ratios and price changes'
    return (f'<p id="turnover-relative-position" data-rank="{position}" data-count="{len(rows)}">'
            f'{escape(label)} · {timestamp(when.isoformat(),language)} · <a href="{url}">{comparison}</a></p>')
