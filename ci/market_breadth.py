"""Comparable USD 24-hour changes across documented domestic spot assets."""
from datetime import datetime, timedelta, timezone
from html import escape
from math import isfinite
from statistics import median

from ci.briefing import spot_symbols
from ci.sources import MARKET_TICKERS

FLAT = .0001             # ±0.01 percentage point of the 24-hour return
MAX_AGE = timedelta(hours=1)
MAX_SKEW = timedelta(minutes=10)
MIN_SAMPLE = 10


def breadth(tickers, eligible, now):
    rows = []
    for symbol, row in tickers.items():
        if symbol not in eligible or row.get('source_url') != MARKET_TICKERS:
            continue
        try:
            observed = datetime.fromisoformat(row['time'])
            retrieved = datetime.fromisoformat(row['retrieved_at'])
            change = row['change_24h']
            if (type(change) not in (int,float) or not isfinite(change) or change < -1
                    or not now-MAX_AGE <= observed <= retrieved <= now):
                continue
        except (KeyError, TypeError, ValueError):
            continue
        rows.append((symbol,change,observed))
    if not rows:
        return None
    latest = max(row[2] for row in rows)
    rows = [row for row in rows if latest-MAX_SKEW <= row[2]]
    if len(rows) < MIN_SAMPLE:
        return None
    center = median(row[1] for row in rows)
    btc = next((row[1] for row in rows if row[0]=='BTC'), None)
    up = sum(row[1]>FLAT for row in rows)
    down = sum(row[1]<-FLAT for row in rows)
    return dict(eligible=len(eligible), count=len(rows), up=up, down=down,
                flat=len(rows)-up-down, median=center, btc=btc,
                btc_delta=None if btc is None else 100*(btc-center),
                winners=[(symbol,change) for symbol,change,_ in sorted(rows,key=lambda row:(-row[1],row[0])) if change > FLAT][:3],
                losers=[(symbol,change) for symbol,change,_ in sorted(rows,key=lambda row:(row[1],row[0])) if change < -FLAT][:3],
                start=min(row[2] for row in rows), end=latest)


def render_breadth(market, language):
    ja = language=='ja'
    now = datetime.fromisoformat(market['built_at'])
    sample = breadth(market.get('latest_tickers',{}),spot_symbols(market['registry']['venue_notices']),now)
    if not sample:
        return '<p class="market-meta">' + ('同時点に近い対象データが十分に確認できていません。' if ja else
                                            'Not enough observations from a comparable time window.')+'</p>'
    stamp = lambda dt: dt.astimezone(timezone(timedelta(hours=9))).strftime('%Y-%m-%d %H:%M:%S JST')
    coverage = (f'国内で個人口座の現物取扱資料を確認した{sample["eligible"]}銘柄のうち、同一データ元で{sample["count"]}銘柄を集計。'
                if ja else f'{sample["count"]} of {sample["eligible"]} assets with documented individual-account spot access in Japan measured from one provider.')
    cells = [('上昇','Up',sample['up']),('横ばい±0.01%','Flat ±0.01%',sample['flat']),('下落','Down',sample['down'])]
    stats = ''.join(f'<div data-breadth-group="{key.split()[0].lower()}" data-count="{n}"><dt>{jp if ja else key}</dt>'
                    f'<dd>{n}{"銘柄" if ja else " assets"} <small>{n/sample["count"]:.1%}</small></dd></div>' for jp,key,n in cells)
    median_str = f'{sample["median"]:+.2%}'
    compare = f'BTC {sample["btc"]:+.2%} · {"BTC − 中央値" if ja else "BTC minus median"} {sample["btc_delta"]:+.2f} {"ポイント" if ja else "pp"}' if sample['btc'] is not None else ('BTCの同時点データ未確認' if ja else 'No comparable BTC observation')
    base='/' if ja else '/en/'
    def leaders(key,kind,label,none):
        rows=sample[key]
        links=' · '.join(f'<a data-breadth-{kind}="{escape(symbol,quote=True)}" data-change="{change}" href="{base}assets/{escape(symbol.lower(),quote=True)}/">{escape(symbol)} {change:+.2%}</a>' for symbol,change in rows)
        return f'<p id="breadth-{key}" data-{kind}-count="{len(rows)}"><strong>{label}</strong> · {links or none}</p>'
    leaderboard=leaders('winners','winner','24時間値上がり上位3（同じ集計対象）' if ja else 'Top 3 24h gains in this measured subset','該当なし' if ja else 'No qualifying gains')
    leaderboard+=leaders('losers','loser','24時間値下がり上位3（同じ集計対象）' if ja else 'Top 3 24h declines in this measured subset','該当なし' if ja else 'No qualifying declines')
    note = ('各銘柄の米ドル建て24時間変化率（騰落率）の中央値。横ばいは±0.01%以内。観測時刻は最新値から10分以内、集計時の1時間以内のものに限定。'
            '対象は全世界の市場ではなく、確認対象銘柄の部分集合です。値動きの原因を示すものではありません。'
            if ja else 'Median of individual USD 24-hour returns. Flat: within ±0.01%. Observations are within ten minutes of the newest and at most one hour old at calculation. This is a subset, not the global market or evidence of causation.')
    return (f'<p id="breadth-coverage" class="market-meta" data-eligible="{sample["eligible"]}" data-measured="{sample["count"]}">{escape(coverage)}</p><dl class="breadth-stats">{stats}</dl>'
            f'<p id="breadth-comparison"><strong>{"中央値" if ja else "Median"} {median_str}</strong> · {escape(compare)}</p>{leaderboard}'
            f'<p id="breadth-time" class="market-meta">{"集計時の保存済スナップショット" if ja else "Saved calculation snapshot"} · '
            f'<time datetime="{sample["start"].isoformat()}">{stamp(sample["start"])}</time> – '
            f'<time datetime="{sample["end"].isoformat()}">{stamp(sample["end"])}</time> · '
            '<a href="https://alternative.me/crypto/api/">Data from Alternative.me</a></p>'
            f'<details class="home-disclosure"><summary>{"集計条件" if ja else "Method"}</summary>'
            f'<p class="market-meta">{escape(note)}</p></details>')
