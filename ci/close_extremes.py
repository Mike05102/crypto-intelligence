"""Strict previous-window daily-close high/low updates, not intraday claims."""
from html import escape
from math import isfinite
from ci.drawdown_report import select_window
from ci.briefing import href, timestamp

DAYS=(7,30)
SOURCE='https://cryptokeyhole.com/data-access/'

def classify(prices,days):
    if days not in DAYS or len(prices)<days+1 or any(type(p) not in (int,float) or not isfinite(p) or p<=0 for p in prices[-days-1:]):
        return None
    newest=prices[-1];prior=prices[-days-1:-1]
    low,high=min(prior),max(prior)
    if newest>high: return 'high',newest/high-1
    if newest<low: return 'low',newest/low-1
    if newest==high or newest==low:return 'tie',0.
    return 'inside',0.

def compute(market):
    if not market.get('registry',{}).get('venue_notices') or not market.get('history'):return None
    window=select_window(market,days=60,include_prices=True)
    if not window or len(window['rows'])<10:return None
    result={}
    for days in DAYS:
        groups={k:[] for k in ('high','low','tie','inside')}
        for row in window['rows']:
            classified=classify(row['prices'],days)
            if not classified:return None
            kind,gap=classified
            groups[kind].append((row['symbol'],gap))
        for key in ('high','low'):
            groups[key].sort(key=lambda r:((-1 if key=='high' else 1)*r[1],r[0]))
        result[days]=groups
    return dict(end=window['end'],eligible=window['eligible'],count=len(window['rows']),windows=result)

def render(market,language,*,compact=False):
    data=compute(market)
    if not data:return ''
    ja=language=='ja';base='/' if ja else '/en/'
    heading='仮想通貨の7日・30日高値／安値更新（確定終値）' if ja else 'Crypto 7- and 30-day closing high/low updates'
    labels=('直前期間','高値更新','安値更新','同値','範囲内') if ja else ('Prior window','New high','New low','Equal','Inside')
    lead=(f'同一61日分のUSD確定終値が揃う{data["count"]}/{data["eligible"]}銘柄、共通終点' if ja else
          f'{data["count"]}/{data["eligible"]} assets with the same 61 closed USD prices, common end')
    note=('末日の終値を直前7日または30日の終値の最高・最低値と比較（末日は過去窓に含めない）。'
          '同値は更新とせず、両端同値も1件。日中高安・現在値の更新、売買推奨や予測ではありません。'
          if ja else 'Compare the final close with the highest and lowest closes in the preceding 7 or 30 days, excluding the final day. '
          'Equal closes do not count as new records; equality at both edges counts once. Not intraday highs/lows, live prices, recommendations or forecasts.')
    rows=[]
    for days,groups in data['windows'].items():
        counts={k:len(v) for k,v in groups.items()}
        rows.append(f'<tr data-extreme-days="{days}" '+ ' '.join(f'data-{k}="{v}"' for k,v in counts.items()) + '>'
                    f'<th scope="row">{days}{"日" if ja else "d"}</th>'+''.join(f'<td>{counts[k]}</td>' for k in ('high','low','tie','inside'))+'</tr>')
    table='<table class="search-report-table close-extremes-table"><thead><tr>'+''.join(f'<th scope="col">{label}</th>' for label in labels)+'</tr></thead><tbody>'+''.join(rows)+'</tbody></table>'
    details=[]
    if not compact:
        for days,groups in data['windows'].items():
            for key in ('high','low'):
                label=(f'直前{days}日{"最高" if key=="high" else "最安"}終値更新' if ja else f'New {days}-day closing {"highs" if key=="high" else "lows"}')
                group=groups[key]
                items=''.join(f'<li data-extreme-symbol="{escape(symbol,quote=True)}">{href(base+"assets/"+symbol.lower()+"/",symbol)} <strong>{gap:+.2%}</strong></li>' for symbol,gap in group)
                details.append(f'<h4>{label} · {len(group)}</h4>'+ (f'<ul class="close-extreme-assets">{items}</ul>' if group else '<p>'+('該当なし' if ja else 'None')+'</p>'))
        details.append('<p>'+('更新幅＝末日終値÷直前窓の最高または最安終値−1。' if ja else 'Record gap = final close / prior high or low close − 1.')+'</p>')
    else:
        details.append('<p>'+href(base+'price-move-research/#close-extremes','更新した銘柄をすべて確認' if ja else 'See every asset setting a new closing record')+'</p>')
    section='market-close-extremes' if compact else 'close-extremes'
    title='h3' if compact else 'h2'
    return (f'<section id="{section}" data-extreme-count="{data["count"]}" data-extreme-eligible="{data["eligible"]}">'
            f'<{title}>{heading}</{title}><p class="market-meta">{escape(lead)} {timestamp(data["end"],language)}</p>{table}'
            +''.join(details)+f'<p class="market-meta">{escape(note)} {href(SOURCE,"CryptoKeyhole · CC BY 4.0")}</p></section>')
