"""Build dated, individually shareable items from the public market observations."""
from datetime import timedelta, timezone
from html import escape
from pathlib import Path

from ci.briefing import JST, POST_TIMES, analysis_url, instant, rank_gainers, share_urls, signed
from ci.sources import MARKET_TICKERS, SOURCES, SPECTRUM_LIVE


def move_graph(symbol, change, observed):
    # Draw two endpoints of an indexed return. No intermediate prices are known here.
    finish = 100 * (1 + change)
    earlier_width = 680 * 100 / finish
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 900 480" role="img">'
            f'<title>{escape(symbol)} 24-hour USD price change at {observed.isoformat()}</title>'
            '<rect width="900" height="480" rx="22" fill="#101b29"/>'
            '<g fill="#eff7ff" font-family="sans-serif">'
            f'<text x="48" y="65" font-size="32">{escape(symbol)} · 24h USD move</text>'
            f'<text x="48" y="132" font-size="58" fill="#62dfb6">{signed(change)}</text>'
            '<text x="48" y="193" font-size="20">24h earlier · 100.00</text>'
            f'<rect x="48" y="207" width="{earlier_width:.1f}" height="24" rx="6" fill="#8ea6bf"/>'
            f'<text x="48" y="282" font-size="20">Observation · {finish:,.2f}</text>'
            '<rect x="48" y="296" width="680" height="24" rx="6" fill="#62dfb6"/>'
            f'<text x="48" y="386" font-size="20">{observed.astimezone(JST):%Y-%m-%d %H:%M} JST · Alternative.me</text>'
            '<text x="48" y="427" font-size="18">Indexed endpoints derived from the reported change · Crypto Intelligence</text>'
            '</g></svg>')


def top3_posts(market, eligible, names, news, now, origin, run=None):
    items = []
    for rank, (symbol, quote) in enumerate(rank_gainers(market['table'], eligible, now), 1):
        observed = instant(quote['time'])
        change = quote['change_24h']
        timestamp = observed.astimezone(JST).strftime('%m/%d %H:%M JST')
        slug = symbol.lower()
        urls = {'ja':origin + f'/assets/{slug}/', 'en':origin + f'/en/assets/{slug}/'}
        sharing = share_urls(urls, slug)
        title = {'ja':names.get(symbol, symbol), 'en':quote.get('name') or symbol}
        volume = market['volume'].get(symbol, {})
        turnover = None
        if (volume.get('source_url') == SPECTRUM_LIVE and volume.get('volume_median_usd_30d', 0) > 0
                and volume.get('volume_usd_24h', 0) > 0
                and now - timedelta(hours=1) < instant(volume['time']) <= instant(volume['retrieved_at']) <= now):
            turnover = dict(ratio=volume['volume_usd_24h']/volume['volume_median_usd_30d'],
                            observed_at=volume['time'], source=SPECTRUM_LIVE, baseline_days=30)
        announcement = next((row for row in news.get(symbol, ())
                             if now - timedelta(days=7) <= instant(row['published_at']) <= now), None)
        header = {'ja':f'{symbol} {signed(change)}｜24時間上昇率 {rank}位（USD）',
                  'en':f'{symbol} {signed(change)} | 24h USD gain #{rank}'}
        note = {'ja':'','en':''}
        if turnover:
            volume_time = instant(turnover['observed_at']).astimezone(JST).strftime('%m/%d %H:%M JST')
            ratio = turnover['ratio']
            note = {'ja':f'\n出来高 {ratio:.2f}倍（30日中央値比） · {volume_time} CoinSpectrum',
                    'en':f'\nTurnover {ratio:.2f}× 30d median · {volume_time} CoinSpectrum'}
        post = {'ja':f'{header["ja"]}\n価格 {timestamp} Alternative.me。値動きは続く？{note["ja"]}\n{sharing["x"]["ja"]}',
                'en':f'{header["en"]}\nPrice {timestamp} Alternative.me. Will the move hold?{note["en"]}\n{sharing["x"]["en"]}'}
        news_post = None
        if announcement:
            published = instant(announcement['published_at']).astimezone(JST).strftime('%m/%d %H:%M JST')
            news_url = announcement['url']
            news_post = {
                'ja':f'{symbol}の公式発表 · {published}\n{announcement["title"]["ja"][:64]}\n{news_url}\n{sharing["x"]["ja"]}',
                'en':f'{symbol} official announcement · {published}\n{announcement["title"]["en"][:110]}\n{news_url}\n{sharing["x"]["en"]}',
            }
        portrait = f'/art/{slug}.webp'
        items.append(dict(symbol=symbol, name=title, rank=rank, change_24h=change,
            observation_id=f'alternative-me/{symbol}/{int(observed.timestamp())}', observed_at=observed.isoformat(),
            retrieved_at=quote['retrieved_at'], expires_at=(observed + timedelta(hours=1)).isoformat(),
            source=MARKET_TICKERS, attribution=SOURCES[MARKET_TICKERS]['terms'], turnover=turnover,
            official_news=announcement, post=post, news_post=news_post, share_urls=sharing,
            portrait=origin + portrait if Path('web', portrait.lstrip('/')).is_file() else None,
            graph=dict(media_type='image/svg+xml', svg=move_graph(symbol, change, observed)),
            analysis={language:origin + analysis_url(symbol, language) for language in urls}))
    return dict(version=1, generated_at=now.astimezone(timezone.utc).isoformat(), run=run,
                time_slots_jst=POST_TIMES, items=items,
                fallback=dict(url=origin + '/market-brief.json', field='spike_study'))
