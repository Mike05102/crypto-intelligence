"""Reader-oriented navigation and clearly dated public observation summary."""
from datetime import datetime, timedelta, timezone
from html import escape
from math import isfinite

from ci.briefing import href, spot_symbols, timestamp
from ci.market_breadth import breadth
from ci.sources import MARKET_TICKERS


def market_pulse(market, language):
    """A first-screen answer using the very same cohort as the full breadth table."""
    ja=language=='ja'
    eligible=spot_symbols(market['registry']['venue_notices'])
    sample=breadth(market.get('latest_tickers',{}),eligible,datetime.fromisoformat(market['built_at']))
    heading='24時間の市場動向（USD）' if ja else '24h market direction (USD)'
    title=f'<p class="pulse-heading"><strong>{heading}</strong> · {href("#market-breadth","詳細" if ja else "Details")}</p>'
    if not sample:
        message=(f'対象{len(eligible)}銘柄。比較できる同時点の観測が不足し、上昇・下落は未判定。' if ja else
                 f'{len(eligible)} eligible assets. Not enough comparable observations to determine direction.')
        return f'<section id="market-pulse" data-state="insufficient" data-eligible="{len(eligible)}">{title}<p>{escape(message)}</p></section>'
    n=sample['count']; missing=sample['eligible']-n
    labels=[('up','上昇','Up',sample['up']),('down','下落','Down',sample['down']),('flat','横ばい','Flat',sample['flat']),('missing','同条件未集計','Not measured',missing)]
    counts=''.join(f'<span class="pulse-{key}" data-pulse-{key}="{value}">{label if ja else en} <strong>{value}</strong></span>' for key,label,en,value in labels)
    base='/' if ja else '/en/'
    def mover(key, label, none):
        rows=sample[key]
        if not rows:return f'<span>{none}</span>'
        symbol,change=rows[0]
        return f'<span>{label} <a data-pulse-{key}="{escape(symbol,quote=True)}" href="{base}assets/{escape(symbol.lower(),quote=True)}/">{escape(symbol)} {change:+.2%}</a></span>'
    up=mover('winners','上昇首位' if ja else 'Top gain','対象内の上昇なし' if ja else 'No gains in sample')
    down=mover('losers','下落首位' if ja else 'Top decline','対象内の下落なし' if ja else 'No declines in sample')
    btc=(f'BTC {sample["btc"]:+.2%}' if sample['btc'] is not None else ('BTC 同時点未確認' if ja else 'BTC not comparable'))
    note=('同条件で比較できた' if ja else 'Comparable sample: ')+f'{n}/{sample["eligible"]}'+('銘柄' if ja else ' assets')
    at=f'<time datetime="{sample["end"].isoformat()}">{sample["end"].astimezone(timezone(timedelta(hours=9))).strftime("%Y-%m-%d %H:%M JST")}</time>'
    state='保存時点' if ja else 'Saved observation'
    caption=('上位銘柄だけでは市場全体を判断できない。' if ja else 'Top gainers alone do not describe the market.')
    return (f'<section id="market-pulse" data-state="saved" data-eligible="{sample["eligible"]}" data-measured="{n}">{title}'
            f'<p class="pulse-counts">{counts}</p><p class="pulse-leaders">{up}{down}<span>{btc}</span></p>'
            f'<p class="market-meta pulse-time">{note} · {state} {at} · {href("https://alternative.me/crypto/api/","Alternative.me")}</p>'
            f'<p class="market-meta pulse-meaning">{caption}</p></section>')


def summary(market, index, language):
    ja = language=='ja'
    base = '/' if ja else '/en/'
    built = datetime.fromisoformat(market['built_at'])
    items = []
    eligible = spot_symbols(market['registry']['venue_notices'])
    row = market.get('latest_tickers',{}).get('BTC',{})
    try:
        observed = datetime.fromisoformat(row['time'])
        retrieved = datetime.fromisoformat(row['retrieved_at'])
        amount = row['value']
        if (row.get('source_url') == MARKET_TICKERS and 'BTC' in eligible
                and type(amount) in (float,int) and isfinite(amount) and amount > 0
                and observed <= retrieved <= built):
            items.append(f'<li data-observation="btc-price">{href("#market-table","BTC参考円価格" if ja else "BTC indicative JPY price")} '
                         f'{timestamp(row["time"],language)}</li>')
    except (KeyError,TypeError,ValueError,OverflowError):
        pass
    sample = breadth(market.get('latest_tickers',{}),eligible,built)
    if sample:
        label = (f'24時間騰落 {sample["count"]}/{sample["eligible"]}銘柄' if ja else
                 f'24h returns {sample["count"]}/{sample["eligible"]} assets')
        items.append(f'<li data-observation="breadth">{href("#market-breadth",label)} '
                     f'{timestamp(sample["end"].isoformat(),language)}</li>')
    try:
        checked = datetime.fromisoformat(index['checked_at'])
        if index.get('version') == 1 and isinstance(index.get('sources'),dict) and checked <= datetime.now(timezone.utc):
            items.append(f'<li data-observation="news">{href(base+"news/","ニュース取得確認" if ja else "News checked")} '
                         f'{timestamp(index["checked_at"],language)}</li>')
    except (KeyError,ValueError,TypeError,AttributeError):
        pass
    try:
        refreshed=market.get('refresh') or {}
        recorded=datetime.fromisoformat(refreshed['recorded_at'])
        if recorded.tzinfo is not None and recorded <= built and refreshed.get('slot') and refreshed.get('run_id'):
            items.append(f'<li data-observation="analysis">{href(base+"price-move-research/","分析実行記録" if ja else "Recorded research refresh")} '
                         f'{timestamp(refreshed["recorded_at"],language)}</li>')
    except (KeyError,ValueError,TypeError,AttributeError):
        pass
    pulse=market_pulse(market,language)
    if not items:
        return f'<section id="market-observation-summary">{pulse}</section>'
    label = '保存時点の観測（現在値・発表時刻とは別）' if ja else 'Saved observations (not current prices or publication times)'
    return (f'<section id="market-observation-summary" aria-label="{escape(label,quote=True)}">'
            f'{pulse}<details class="pulse-receipts"><summary>{escape(label)}</summary><ul>{"".join(items)}</ul></details></section>')


def home_shortcuts(language):
    ja=language=='ja'
    return (f'<nav id="home-shortcuts" aria-label="{"ホーム内の移動" if ja else "Jump within the homepage"}">'
            f'<a data-home-jump="prices" href="#market-table">{"参考円価格一覧へ" if ja else "Indicative JPY prices"}</a>'
            f'<a data-home-jump="research" href="#research-links">{"比較・過去検証へ" if ja else "Comparisons and research"}</a></nav>')


def compact_links(language,links,primary_limit=2):
    """Keep every crawlable link while reducing always-visible choice overload."""
    pairs=list(dict(links).items())
    if not pairs:return ''
    ja=language=='ja'
    def items(rows):
        return '<ul class="search-reports">'+''.join(f'<li>{href(url,label)}</li>' for url,label in rows)+'</ul>'
    primary=pairs[:primary_limit];secondary=pairs[primary_limit:]
    disclosed=(f'<details class="reader-more" data-more-count="{len(secondary)}"><summary>'
               f'{"その他の資料" if ja else "More resources"} ({len(secondary)})</summary>{items(secondary)}</details>') if secondary else ''
    return f'<div class="reader-primary" data-primary-count="{len(primary)}">{items(primary)}</div>'+disclosed


def research_hub(language, reports, *, purpose_available=False):
    """Group existing research according to a reader's next question, preserving all links."""
    ja=language=='ja'
    base='/' if ja else '/en/'
    questions=(
        ('market','今日の市場はどう動いた？','What is the market doing?',
         '参考価格、24時間騰落の広がり、公式発表を確認。','Check reference prices, breadth of 24-hour moves and official releases.'),
        ('access','どこで現物を扱える？','Where is spot access documented?',
         '業者の公式資料、板・販売所の違い、円価格と実際の取引条件。','Check operator evidence, spot modes and the difference between reference and executable prices.'),
        ('history','急騰・急落は過去にどれくらい起きた？','How often did sharp moves occur?',
         '過去の急騰・急落条件、騰落率、最大下落と日次ボラティリティ。','Review historical conditions, aligned returns, drawdowns and daily volatility.'),
        ('assets','銘柄の用途・技術はどう違う？','How do the assets differ?',
         '用途・供給・合意方式と、量子耐性の公式資料。','Compare utility, supply and consensus, along with quantum-readiness sources.'),
    )
    grouped={key:[] for key,*_ in questions}
    grouped['market'].extend([('#market-table','仮想通貨の参考円価格一覧' if ja else 'Indicative JPY price table'),
                              ('#market-breadth','市場全体の24時間騰落' if ja else '24-hour market breadth')])
    if purpose_available:
        grouped['assets'].append((base+'assets/#asset-purpose-compare','主要6銘柄の用途・供給の違い' if ja else 'Compare six major assets by use and supply'))
    for url, label in reports:
        rel=url[len(base):] if url.startswith(base) else url.strip('/')
        if rel.startswith('news/'):
            key='market'
        elif rel.startswith(('japan-crypto-listings/','guides/japan-crypto-spot-check/','guides/crypto-order-book-liquidity/')):
            key='access'
        elif rel.startswith(('price-move-research/','guides/crypto-volume-spike/','signal-evidence.csv')):
            key='history'
        else:
            key='assets'
        grouped[key].append((url,label))
    items=[]
    for key,jq,eq,jd,ed in questions:
        links=compact_links(language,grouped[key])
        if links:
            items.append(f'<article data-research-path="{key}"><h3>{escape(jq if ja else eq)}</h3>'
                         f'<p>{escape(jd if ja else ed)}</p>{links}</article>')
    heading='知りたいことから探す：仮想通貨の市場データ・調査' if ja else 'Find market data and research by question'
    return f'<h2 id="research-path-title">{heading}</h2><div class="reader-hub">{"".join(items)}</div>'
