"""Aligned cumulative USD returns across 7, 30 and 60 days, not predictions."""
from datetime import datetime
from html import escape
from math import isfinite
from statistics import median
from ci.drawdown_report import select_window, DAY
from ci.briefing import href, name_map, timestamp
from ci.btc_coinlore_daily import compute as btc_compute
from ci.sources import COINLORE_DOCS, COINLORE_CREDIT

WINDOWS=(7,30,60)
FLAT=.0001


def compute(market):
    if not market.get('registry',{}).get('venue_notices') or not market.get('history'):
        return None
    window=select_window(market,days=60,include_prices=True)
    if not window: return None
    rows=[]
    for r in window['rows']:
        returns=[r['prices'][-1]/r['prices'][-days-1]-1 for days in WINDOWS]
        if any(not isfinite(x) for x in returns):continue
        rows.append(dict(symbol=r['symbol'],reference=r['attribution'],retrieved_at=r['retrieved_at'],returns=returns))
    if len(rows)<10:return None
    medians=[median(r['returns'][i] for r in rows) for i in range(len(WINDOWS))]
    short_up_long_down=[r for r in rows if r['returns'][0]>FLAT and r['returns'][1]<-FLAT]
    short_down_long_up=[r for r in rows if r['returns'][0]<-FLAT and r['returns'][1]>FLAT]
    broad=[r for r in rows if all(x>FLAT for x in r['returns'])]
    return dict(end=window['end'],eligible=window['eligible'],rows=rows,medians=medians,
                short_up_long_down=short_up_long_down,short_down_long_up=short_down_long_up,all_up=broad)


def independent_btc_comparison(market,data,language):
    # This is a presentation-only comparison. The BTC series is never used
    # in the cohort, asset ranking, signal inputs or any peer-based statistic.
    btc=btc_compute(market)
    if not btc or btc['end']!=data['end'] or btc['target']!=data['end']:
        return ''
    peers=[row for row in data['rows'] if row['symbol']!='BTC']
    if len(peers)<10:return ''
    peer_values=[median(r['returns'][i] for r in peers) for i in range(len(WINDOWS))]
    btc_values=btc['returns']
    gaps=[(a-b)*100 for a,b in zip(btc_values,peer_values)]
    if not all(isfinite(v) for v in gaps):return ''
    ja=language=='ja';n=len(peers);base='/' if ja else '/en/'
    title='ビットコインとアルトコインの7日・30日・60日比較（別配信）' if ja else 'Bitcoin versus altcoins over 7, 30 and 60 days (separate feeds)'
    summary=(f'終点のUTC日界を一致させ、BTCの単独日足（CoinLore）と、同一61日分の終値が揃うBTC以外の{n}銘柄の中央値（CryptoKeyhole）を別々に比較します。'
             'BTCと中央値の差は、各騰落率の差を百分率ポイントで表示します。' if ja else
             f'Using the identical UTC closing boundaries, compare BTC alone (CoinLore) with the median of {n} non-BTC assets having all 61 closes (CryptoKeyhole). '
             'The difference is BTC return minus the non-BTC median in percentage points.')
    rows=[(href(base+'assets/btc/#btc-independent-daily','BTC · CoinLore'),[f'{x:+.2%}' for x in btc_values]),
          ((f'BTC以外の{n}銘柄中央値' if ja else f'{n} non-BTC asset median')+' · CryptoKeyhole',[f'{x:+.2%}' for x in peer_values]),
          ('BTC − 中央値（pt）' if ja else 'BTC − median (pp)',[f'{x:+.2f}' for x in gaps])]
    cells=''.join(f'<tr><th scope="row">{label}</th>'+''.join(f'<td>{v}</td>' for v in values)+'</tr>' for label,values in rows)
    columns=''.join(f'<th scope="col">{h}</th>' for h in (('比較対象','7日','30日','60日') if ja else ('Series','7 days','30 days','60 days')))
    note=('日付・USD建て・算出方法は同じでも市場集計の提供元が異なり、銘柄母集団は限定されています。BTCを既存母集団、シグナル、ランキングや検証の基準には加えません。'
          '全アルトコイン市場や投資指数、将来の相対成績ではありません。' if ja else
          'The dates, USD denomination and return formula match, but the aggregated-market providers differ and the non-BTC cohort is limited. '
          'BTC is not inserted into the existing cohort, signals, rankings or backtests. This is neither the entire altcoin market nor an investable index or a forecast of relative performance.')
    return (f'<section id="btc-altcoin-return-compare"><h3>{escape(title)}</h3><p class="research-answer" data-non-btc-count="{n}">{escape(summary)}</p>'
            f'<table class="search-report-table"><thead><tr>{columns}</tr></thead><tbody>{cells}</tbody></table>'
            f'<p>{escape(note)}</p><p>{href(COINLORE_CREDIT,"Data provided by CoinLore")} · {href(COINLORE_DOCS,"API・利用条件" if ja else "API and terms")} · '
            f'{"BTC保存版の取得" if ja else "BTC saved retrieval"} {timestamp(btc["source"]["retrieved_at"],language)} · '
            f'{href("https://cryptokeyhole.com/data-access/","CryptoKeyhole · CC BY 4.0")}</p></section>')


def asset_selection(rows,language):
    """Crawlable default comparison, enhanced using only the existing table."""
    ja=language=='ja';by_symbol={r['symbol']:r for r in rows}
    if len(by_symbol)<3:return ''
    defaults=list(dict.fromkeys([s for s in ('ETH','XRP','SOL') if s in by_symbol]+sorted(by_symbol)))[:3]
    labels=('銘柄','7日','30日','60日') if ja else ('Asset','7 days','30 days','60 days')
    heading='比較したい2〜3銘柄を選ぶ' if ja else 'Choose two or three assets to compare'
    note=('同じ確定終値61日分の対象だけを、7・30・60日で横並びに確認できます。入力は送信されません。' if ja else
          'Compare only assets with the same 61 closed daily prices over 7, 30 and 60 days. Selections are not transmitted.')
    controls=[]
    for i,s in enumerate(defaults):
        options=[f'<option value=""{" disabled" if i<2 else ""}>{"なし" if ja else "None"}</option>'] if i==2 else []
        options += [f'<option value="{escape(symbol,quote=True)}"{" selected" if symbol==s else ""}>{escape(symbol)}</option>' for symbol in sorted(by_symbol)]
        label=f'銘柄 {i+1}' if ja else f'Asset {i+1}'
        controls.append(f'<label for="return-pick-{i}">{label}</label><select id="return-pick-{i}" data-return-pick="{i}"{" required" if i<2 else ""}>{"".join(options)}</select>')
    initial=''.join(f'<tr data-return-selected="{escape(s,quote=True)}"><th scope="row">{escape(s)}</th>'+''.join(f'<td>{x:+.2%}</td>' for x in by_symbol[s]['returns'])+'</tr>' for s in defaults)
    headers=''.join(f'<th scope="col">{label}</th>' for label in labels)
    return (f'<section id="return-asset-compare"><h3>{heading}</h3><p>{note}</p>'
            f'<div id="return-compare-controls" hidden>{"".join(controls)}<p data-return-pick-status role="status" aria-live="polite"></p></div>'
            f'<table class="search-report-table"><thead><tr>{headers}</tr></thead><tbody id="return-compare-body">{initial}</tbody></table>'
            '<script type="module" src="/return-compare.mjs"></script></section>')


def report(market,language):
    data=compute(market)
    if not data:return ''
    ja=language=='ja';rows=data['rows'];n=len(rows);medians=data['medians'];up=len(data['short_up_long_down']);down=len(data['short_down_long_up']);both=len(data['all_up'])
    heading='仮想通貨の7日・30日・60日騰落率：短期反発と中長期の違い' if ja else 'Crypto 7-, 30- and 60-day returns: short rebounds and longer windows'
    summary=(f'国内個人口座の現物取扱資料を確認済みの{data["eligible"]}銘柄中、同一61日分の確定日足終値を取得できた{n}銘柄で比較。'
             f'中央値は7日{medians[0]:+.2%}、30日{medians[1]:+.2%}、60日{medians[2]:+.2%}。'
             if ja else f'Compare {n} of {data["eligible"]} assets with documented Japan individual spot access on the same 61 closed daily prices. Median returns: 7 days {medians[0]:+.2%}, 30 days {medians[1]:+.2%}, 60 days {medians[2]:+.2%}.')
    groups=(f'7日は上昇でも30日は下落：{up}銘柄。7日は下落でも30日は上昇：{down}銘柄。3期間とも上昇：{both}銘柄。' if ja else
            f'7 days up but 30 days down: {up} assets. 7 days down but 30 days up: {down}. Up in all three windows: {both}.')
    example=''
    if data['short_up_long_down']:
        row=max(data['short_up_long_down'],key=lambda r:r['returns'][0]);s=row['symbol'];a,b,c=row['returns']
        example=(f'{s}は7日{a:+.2%}でも、30日{b:+.2%}、60日{c:+.2%}でした。この期間では短期反発だけを見て長めの損益を判断できません。' if ja else
                 f'{s}, the largest 7-day rise among this group, was {a:+.2%} over 7 days but {b:+.2%} over 30 days and {c:+.2%} over 60 days. A short rebound does not determine longer-window results.')
    absent=('BTCは今回の適格日足が揃わず比較対象外です。' if ja else 'BTC is excluded because complete eligible daily closes were unavailable.') if not any(r['symbol']=='BTC' for r in rows) else ''
    explanation=('各騰落率は同じ末日終値÷それぞれ7・30・60日前の終値−1。比較対象を61日分揃う銘柄に固定し、単純騰落率の中央値を表示。±0.01%以内は横ばいとし上昇・下落区分から除外します。終了日をUTC日界の2日前に固定し、欠損日・別配信・保存チャート補完を使いません。日中の高安、手数料、実現損益ではなく、購入時期により成績は異なります。今後の上昇・反発継続を示すものではありません。' if ja else
                 'Each return = the same ending close / the close 7, 30 or 60 days earlier − 1. The cohort requires all 61 closes and is held fixed across windows. Medians are simple asset returns; within ±0.01% is flat and excluded from up/down counts. The ending boundary is fixed two UTC days before the build day. Missing dates, alternate feeds and saved chart fallback are excluded. These are not intraday extrema, after-fee or realized returns; actual outcomes depend on purchase date. They do not predict future rebounds.')
    names=name_map(market['registry']);cells=[]
    for row in sorted(rows,key=lambda r:(-r['returns'][0],r['symbol'])):
        symbol=row['symbol'];name=symbol+(' '+names.get(symbol,'') if ja else '')
        values=''.join(f'<td>{x:+.2%}</td>' for x in row['returns'])
        cells.append(f'<tr data-return-window-symbol="{escape(symbol,quote=True)}" data-return-windows-name="{escape(name,quote=True)}"><th scope="row">{escape(name)}<br>{href(row["reference"],"日足出典" if ja else "Daily source")}</th>{values}</tr>')
    dates=' · '.join(f'{days}{"日" if ja else "d"}: {timestamp(data["end"]-days*DAY,language)}' for days in WINDOWS)
    retr=[datetime.fromisoformat(r['retrieved_at']) for r in rows]
    labels=('銘柄','7日','30日','60日') if ja else ('Asset','7 days','30 days','60 days')
    columns=''.join(f'<th scope="col">{escape(label)}</th>' for label in labels)
    return (f'<section id="return-windows"><h2>{escape(heading)}</h2><p class="research-answer" data-return-window-count="{n}">{escape(summary)}</p>'
            f'<p data-short-up-long-down="{up}">{escape(groups)}</p><p>{escape(example)} {escape(absent)}</p>'
            f'<p>{"起点" if ja else "Starting boundaries"}: {dates} · {"共通終点" if ja else "Common end"}: {timestamp(data["end"],language)}</p>'
            f'<p>{"取得時刻の範囲" if ja else "Retrieval range"}: {timestamp(min(retr).isoformat(),language)} – {timestamp(max(retr).isoformat(),language)} · {href("https://cryptokeyhole.com/data-access/","CryptoKeyhole · CC BY 4.0")}</p><p>{escape(explanation)}</p>{independent_btc_comparison(market,data,language)}{asset_selection(rows,language)}'
            f'<details id="return-windows-results"><summary>{n}{"銘柄を比較" if ja else " assets to compare"}</summary><div id="return-windows-filter" hidden><label for="return-windows-query">{"銘柄を検索" if ja else "Find an asset"}</label> <input id="return-windows-query" type="search" autocomplete="off"><p id="return-windows-count" role="status" aria-live="polite"></p></div><table class="search-report-table" id="return-windows-table"><thead><tr>{columns}</tr></thead><tbody>{"".join(cells)}</tbody></table></details><script type="module" src="/drawdown-filter.mjs"></script></section>')
