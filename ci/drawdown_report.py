"""Historical daily-close risk context; never use price or chart fallback data."""
from datetime import datetime, timezone
from html import escape
from math import isfinite
from statistics import median

from ci.briefing import href, name_map, spot_symbols, timestamp
from ci.sources import SOURCES

DAY = 86400
DAYS = 30
FINAL_LAG_DAYS = 2


def path_metrics(prices):
    if len(prices) != DAYS+1 or any(type(p) not in (float,int) or not isfinite(p) or p <= 0 for p in prices):
        return None
    peak, drawdown = prices[0], 0.
    for price in prices:
        peak = max(peak, price)
        drawdown = max(drawdown, 1-price/peak)
    metrics = dict(change=prices[-1]/prices[0]-1, max_drawdown=drawdown,
                   recovery=max(0.,peak/prices[-1]-1))
    return metrics if all(isfinite(value) for value in metrics.values()) else None


def path_episode(prices,start):
    metrics=path_metrics(prices)
    if metrics is None:return None
    peak_i=0;worst_peak=0;worst_low=0;draw=0.
    for i,price in enumerate(prices):
        if price>prices[peak_i]:peak_i=i
        drop=1-price/prices[peak_i]
        # Deterministic earliest equal drawdown; a high must precede its low.
        if drop>draw:
            draw=drop;worst_peak=peak_i;worst_low=i
    high_i=max(range(len(prices)),key=lambda i:prices[i])
    return dict(**metrics,peak=None if not draw else (start+worst_peak*DAY,prices[worst_peak]),
                trough=None if not draw else (start+worst_low*DAY,prices[worst_low]),
                high=(start+high_i*DAY,prices[high_i]),last=(start+DAYS*DAY,prices[-1]))


def episode_fields(episode,language):
    ja=language=='ja'
    def observation(value):
        if value is None:return '該当なし' if ja else 'None'
        stamp=datetime.fromtimestamp(value[0],timezone.utc).strftime('%Y-%m-%d UTC')
        return f'{stamp} · ${value[1]:,.6g}'
    return dict(peak=observation(episode['peak']),trough=observation(episode['trough']),
                drawdown=f'{-episode["max_drawdown"] if episode["max_drawdown"] else 0:.2%}',
                high=observation(episode['high']),last=observation(episode['last']),
                recovery=f'{episode["recovery"]:+.2%}')


def drawdown_case(market,rows,start,language):
    ja=language=='ja'
    episodes={}
    for row in rows:
        episode=path_episode(row['prices'],start)
        if episode is None:return ''
        episodes[row['symbol']]=episode_fields(episode,language)
    default='XRP' if 'XRP' in episodes else next(iter(episodes))
    names=name_map(market['registry'])
    labels={'peak':('最大下落の前の高値','High before largest fall'),
            'trough':('その後の安値','Subsequent low'),
            'drawdown':('期間内最大下落率','Largest closing drawdown'),
            'high':('期間最高終値','Window highest close'),
            'last':('末日終値','Final close'),
            'recovery':('期間最高終値まで必要な上昇率','Gain required to regain window high')}
    options=[]
    for symbol,fields in episodes.items():
        attrs=' '.join(f'data-{k}="{escape(v,quote=True)}"' for k,v in fields.items())
        shortname=names.get(symbol,'') if ja else ''
        options.append(f'<option value="{escape(symbol,quote=True)}" {attrs}{" selected" if symbol==default else ""}>{escape(symbol+" "+shortname)}</option>')
    title='銘柄を選んで、いつ・どこまで下がったか確認' if ja else 'Choose an asset: when and how far did its price fall?'
    note=('同一31日確定USD終値。前の高値から後の安値までの最大下落と、期間最高終値から末日終値までの距離は別です。'
          '回復率＝期間最高終値÷末日終値−1。過去30日内であり、史上最高値・現在価格・必要回復時間ではありません。選択は端末内のみ。'
          if ja else 'Same 31 closed USD prices. The largest high-to-later-low fall and distance from the window high at the final close are different measures. '
          'Required gain = window high / final close − 1. Not all-time highs, current prices or time needed to recover. Selection stays on device.')
    return (f'<section id="drawdown-case"><h3>{title}</h3><p><label for="drawdown-case-asset">{"銘柄" if ja else "Asset"}</label> '
            f'<select id="drawdown-case-asset">{"".join(options)}</select></p>'
            '<dl id="drawdown-case-fields" aria-live="polite">'+''.join(f'<div><dt>{labels[k][int(not ja)]}</dt><dd data-case-field="{k}">{escape(v)}</dd></div>' for k,v in episodes[default].items())+'</dl>'
            f'<p>{escape(note)}</p><noscript><p>{"初期表示のみです。切替にはJavaScriptが必要です。" if ja else "Initial asset only; JavaScript is needed to switch."}</p></noscript>'
            '<script type="module" src="/drawdown-case.mjs"></script></section>')


def drawdown_home_link(market,language):
    if not market.get('history') or not market.get('registry',{}).get('venue_notices'):return ''
    report=select_window(market)
    if not report or len(report['rows'])<10:return ''
    ja=language=='ja';base='/' if ja else '/en/'
    n=len(report['rows']);count=sum(r['max_drawdown']>=.2 for r in report['rows'])
    label=(f'過去30日の最大下落：{n}/{report["eligible"]}銘柄測定、20%以上の下落{count}銘柄。高値・安値の実日付と回復に必要な上昇率を銘柄別に確認。'
           if ja else f'30-day drawdown: {n}/{report["eligible"]} assets measured, {count} fell at least 20% from an earlier closing high. View dated highs/lows and required gain by asset.')
    return f'<p id="drawdown-case-home" class="market-meta">{escape(label)} {timestamp(report["end"],language)} · {href(base+"price-move-research/#drawdown-case","銘柄を選んで確認" if ja else "Choose an asset")}</p>'


def select_window(market, *, days=DAYS, include_prices=False):
    """Use a fixed cutoff two UTC boundaries before the build day, not best returns."""
    now = datetime.fromisoformat(market['built_at'])
    if now.tzinfo is None:
        return None
    end = int(now.timestamp()) // DAY * DAY - FINAL_LAG_DAYS * DAY
    start = end - days * DAY
    required = range(start,end+1,DAY)
    eligible = spot_symbols(market['registry']['venue_notices'])
    result = []
    for symbol, series in sorted(market.get('history',{}).items()):
        if symbol not in eligible or series.get('display_only') or series.get('currency') != 'USD':
            continue
        source_url = series.get('source_url')
        source = SOURCES.get(source_url,{}) if isinstance(source_url,str) else {}
        if (source.get('title') != symbol.lower()+'.PriceUSD'
                or source.get('publisher') != 'CryptoKeyhole' or source.get('license') != 'CC BY 4.0'
                or series.get('attribution') != source.get('attribution')
                or series.get('publisher') != 'CryptoKeyhole' or series.get('license') != 'CC BY 4.0'):
            continue
        try:
            retrieved = datetime.fromisoformat(series['retrieved_at'])
            if not datetime.fromtimestamp(end,timezone.utc) <= retrieved <= now:
                continue
            closes = {}
            duplicate = False
            for row in series['rows']:
                day = row['end']
                if type(day) is not int or day not in required:
                    continue
                if day in closes:
                    duplicate = True
                    break
                closes[day] = row['close']
            if duplicate or len(closes) != days + 1:
                continue
            prices = [closes[day] for day in required]
            if include_prices:
                if any(type(p) not in (float,int) or not isfinite(p) or p<=0 for p in prices):
                    continue
                metrics = dict(prices=prices)
            else:
                metrics = path_metrics(prices)
            if metrics is not None:
                result.append(dict(symbol=symbol, attribution=source['attribution'],
                                   retrieved_at=series['retrieved_at'], **metrics))
        except (KeyError, TypeError, ValueError, OverflowError):
            continue
    return dict(start=start,end=end,eligible=len(eligible),rows=result)


def drawdown_report(market, language):
    ja = language == 'ja'
    if not market.get('history') or not market.get('registry',{}).get('venue_notices'):
        return ''
    report = select_window(market,include_prices=True)
    if not report or len(report['rows']) < 10:
        return ''
    rows=[dict(row,**path_metrics(row['prices'])) for row in report['rows']]
    n=len(rows)
    titles = ('銘柄','30日騰落率','最大下落率','高値まで必要な上昇率') if ja else (
        'Asset','30-day return','Max drawdown','Gain needed to regain high')
    heading = '仮想通貨の30日間で最も大きかった下落と、元の高値に戻るための上昇率' if ja else (
        'Crypto 30-day maximum drawdowns and gains needed to regain the high')
    up_count = sum(row['max_drawdown'] >= .2 for row in rows)
    mid_return = median(row['change'] for row in rows)
    mid_drawdown = median(row['max_drawdown'] for row in rows)
    summary = (f'国内現物取扱の公式資料確認済み{report["eligible"]}銘柄のうち、31日分の確定日足終値が同じ期間に揃った{n}銘柄を比較しました。'
               f'30日間の騰落率の中央値は{mid_return:+.2%}、最大下落率の中央値は{-mid_drawdown:.2%}。'
               f'期間中に高値から20%以上下落したのは{up_count}銘柄です。' if ja else
               f'We compare {n} of {report["eligible"]} assets with documented individual-account spot access in Japan, '
               f'each with 31 consecutive closed daily prices. Median 30-day return: {mid_return:+.2%}; '
               f'median maximum drawdown: {-mid_drawdown:.2%}. {up_count} assets fell at least 20% from an earlier closing high within the window.')
    explanation = ('価格が20%下がると、80から100に戻るには25%の上昇が必要です。最大下落率は、期間中のある終値高値からその後の終値安値までの最大下落。'
                   '高値まで必要な上昇率は、期間内の最高終値を末日の終値で割って1を引いた値です。'
                   '時系列の順序を守り、日中高安は使いません。計算日はUTC日界の2日前を終了日として固定し、欠損日・別資料や保存チャートでの補完は一切しません。'
                   '過去の終値比較であり、現在価格、予想、売買推奨ではありません。' if ja else
                   'A 20% fall from 100 to 80 requires a 25% gain to return to 100. Maximum drawdown is the largest decline '
                   'from an earlier closing high to a later closing low inside the period. Gain to regain the high = window maximum '
                   'closing price / final closing price − 1. This uses closing prices in time order, not intraday extrema. '
                   'The ending UTC boundary is fixed two days before the build day. Missing dates, alternate sources and saved chart '
                   'fallbacks are excluded. This is a historical close comparison, not current prices, predictions or trading recommendations.')
    names = name_map(market['registry'])
    cells=[]
    for row in rows:
        symbol=row['symbol']
        name = ((' '+names.get(symbol,'')) if ja else '')
        ref = href(row['attribution'],'日足の出典' if ja else 'Daily source')
        title = '<strong>'+escape(symbol+name)+'</strong><br>'+ref
        cells.append(f'<tr data-drawdown-symbol="{escape(symbol,quote=True)}" data-drawdown-name="{escape(symbol+name,quote=True)}">'
                     f'<th scope="row">{title}</th><td>{row["change"]:+.2%}</td>'
                     f'<td>{(-row["max_drawdown"] if row["max_drawdown"] else 0):.2%}</td><td>{row["recovery"]:+.2%}</td></tr>')
    columns=''.join(f'<th scope="col">{escape(title)}</th>' for title in titles)
    retrieved = sorted(datetime.fromisoformat(row['retrieved_at']) for row in rows)
    label='銘柄を検索' if ja else 'Find an asset'
    placeholder='例：XRP' if ja else 'e.g. XRP'
    table_label=f'{n}銘柄の30日結果を見る' if ja else f'View all {n} asset results'
    return (f'<section id="drawdown-study"><h2>{escape(heading)}</h2>'
            f'<p id="drawdown-coverage" class="research-answer" data-eligible="{report["eligible"]}" data-measured="{n}">{escape(summary)}</p>'
            f'<p>{"日足終了時刻" if ja else "Daily-close boundaries"}: {timestamp(report["start"],language)} – {timestamp(report["end"],language)} · '
            f'{href("https://cryptokeyhole.com/data-access/","CryptoKeyhole · CC BY 4.0")}</p>'
            f'<p>{"データ取得時刻の範囲" if ja else "Retrieval range"}: {timestamp(retrieved[0].isoformat(),language)} – {timestamp(retrieved[-1].isoformat(),language)}</p>'
            f'<p>{escape(explanation)}</p>{drawdown_case(market,rows,report["start"],language)}'
            f'<details id="drawdown-results"><summary>{escape(table_label)}</summary>'
            '<div id="drawdown-filter" hidden>'
            f'<label for="drawdown-query">{escape(label)}</label> '
            f'<input id="drawdown-query" type="search" autocomplete="off" placeholder="{escape(placeholder,quote=True)}">'
            '<p id="drawdown-count" role="status" aria-live="polite"></p></div>'
            f'<table class="search-report-table" id="drawdown-table"><thead><tr>{columns}</tr></thead><tbody>{"".join(cells)}</tbody></table></details>'
            '<script type="module" src="/drawdown-filter.mjs"></script></section>')
