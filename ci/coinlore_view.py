"""Separate comparative market reference, with original provider clocks."""
from datetime import datetime, timedelta, timezone
from decimal import Decimal
import json
from html import escape
from math import isfinite, fsum
from statistics import median

from ci.briefing import href, spot_symbols, timestamp
from ci.coinlore_identity import CREDIT, DOCS, IDENTITIES, PRICE_URL
from ci.sources import MARKET_TICKERS

MAX_SKEW = timedelta(minutes=10)


def validated_snapshot(record, *, as_of=None):
    if (not isinstance(record,dict) or record.get('version') != 1
            or record.get('source_url') != PRICE_URL or record.get('requested') != len(IDENTITIES)
            or record.get('state') != 'observed'):
        return None
    try:
        synced=datetime.fromisoformat(record['synced_at'])
        retrieved=datetime.fromisoformat(record['retrieved_at'])
        if synced.tzinfo is None or retrieved.tzinfo is None or not synced <= retrieved <= synced+timedelta(hours=1):
            return None
        if as_of is not None and not as_of-timedelta(hours=1)<=synced<=retrieved<=as_of:
            return None
        if not isinstance(record.get('observations'),dict):
            return None
    except (TypeError,ValueError,KeyError):
        return None
    rows={}
    for symbol,row in record['observations'].items():
        expected=IDENTITIES.get(symbol)
        if not expected or not isinstance(row,dict) or any(row.get(key)!=expected[key] for key in ('id','name','nameid','kind')):
            continue
        if row.get('canonical_contract')!=expected.get('canonical_contract'):
            continue
        price=row.get('amount_usd')
        if type(price) not in (float,int) or not isfinite(price) or price<=0:
            continue
        clean=dict(row)
        for key in ('cap_usd','volume_usd_24h','change_24h'):
            value=clean.get(key)
            if (type(value) not in (float,int) or not isfinite(value)
                    or (key=='cap_usd' and value<=0) or (key=='volume_usd_24h' and value<0)
                    or (key=='change_24h' and value<-1)):
                clean[key]=None
        rows[symbol]=clean
    return dict(record,observations=rows) if rows else None


def choose_snapshot(market,index):
    built=datetime.fromisoformat(market['built_at']) if market.get('built_at') else None
    # Static page has a fixed data clock. Do not promote an old snapshot or
    # one retrieved after that build to the published comparison. The
    # existing hourly browser feed can update a valid panel independently.
    return validated_snapshot(market.get('coinlore'),as_of=built)


def comparable_alt(quote,synced):
    try:
        value=quote['amount_usd']
        observed=datetime.fromisoformat(quote['time'])
        retrieved=datetime.fromisoformat(quote['retrieved_at'])
        if (quote.get('source_url')==MARKET_TICKERS and type(value) in (float,int)
                and isfinite(value) and value>0 and observed <= retrieved
                and abs(observed-synced)<=MAX_SKEW):
            return value,quote['time']
    except (KeyError,TypeError,ValueError,OverflowError):
        pass
    return None,None


def money(v):
    return ('\u2014' if type(v) not in (float,int) or not isfinite(v) or v<0 else
            '$'+format(Decimal(format(v,'.6g')),',f'))


def turnover_ratio(row):
    cap=row.get('cap_usd');volume=row.get('volume_usd_24h')
    if (type(cap) not in (float,int) or not isfinite(cap) or cap<=0
            or type(volume) not in (float,int) or not isfinite(volume) or volume<0):
        return None
    ratio=volume/cap
    return ratio if isfinite(ratio*100) else None


def ratio_text(ratio):
    if ratio is None:return '—'
    return '<0.01%' if 0<ratio<.0001 else f'{ratio:.2%}'


def turnover_summary(rows,ja):
    pairs={symbol:v for symbol,row in rows.items() if (v:=turnover_ratio(row)) is not None}
    n=len(pairs)
    if not n:
        return (n,'出来高と時価総額が揃う銘柄は未取得です。' if ja else 'No assets with both volume and market cap observed.')
    mid=ratio_text(median(pairs.values()))
    examples=' · '.join(f'{s} {ratio_text(pairs[s])}' for s in ('BTC','ETH','XRP') if s in pairs)
    text=(f'24時間出来高÷時価総額を比較できる{n}銘柄の中央値は{mid}。' if ja else
          f'Median 24-hour volume / market cap across {n} measurable assets: {mid}.')
    return n,text+(' '+examples if examples else '')


def cap_share_summary(rows,ja):
    """Share of the measured domestic-eligible subset, never global dominance."""
    values={symbol:row['cap_usd'] for symbol,row in rows.items()
            if type(row.get('cap_usd')) in (int,float) and isfinite(row['cap_usd']) and row['cap_usd']>0}
    n=len(values)
    try: total=fsum(values.values())
    except OverflowError: total=0
    if n<2 or not isfinite(total) or total<=0:
        return n, ('対象内比率を算出できる時価総額が未取得です。' if ja else 'Insufficient market caps to compute a subset share.')
    shares=' · '.join(f'{symbol} {ratio_text(values[symbol]/total)}' for symbol in ('BTC','ETH','XRP') if symbol in values)
    scope=(f'取得できた{n}銘柄のUSD時価総額合計に占める割合（対象内）：' if ja else
           f'Share of the summed USD market caps of {n} measured assets (subset only): ')
    caveat=(' 世界全体のBTCドミナンスではありません。' if ja else ' Not global Bitcoin dominance.')
    return n,scope+(shares or ('主要3銘柄の値は未取得。' if ja else 'The three major references are unobserved.'))+caveat


def render(market,index,language):
    ja=language=='ja'
    source=choose_snapshot(market,index)
    eligible=spot_symbols(market['registry']['venue_notices'])
    reviewed=sorted(eligible & IDENTITIES.keys())
    rows={symbol:row for symbol,row in (source['observations'].items() if source else ())
          if symbol in reviewed}
    # Do not create an empty or speculative consumer-facing panel. A valid
    # actual source observation is required for this separate comparison.
    if not rows:
        return ''
    cap=sum(type(r.get('cap_usd')) in (float,int) and isfinite(r['cap_usd']) and r['cap_usd']>0 for r in rows.values())
    heading='別配信のUSD参考価格・時価総額・24時間出来高（CoinLore）' if ja else 'Independent USD reference prices, market caps and 24h volumes (CoinLore)'
    status=(f'国内個人口座の現物取扱の公式根拠を確認した{len(eligible)}銘柄のうちID確認済み{len(reviewed)}銘柄。価格{len(rows)}銘柄・時価総額{cap}銘柄を取得。'
            if ja else f'Of {len(eligible)} assets with documented Japan retail spot access, {len(reviewed)} have reviewed provider identities. Prices: {len(rows)}; market caps: {cap}.')
    note=('CoinLoreの市場集計USD参考値・同期時刻です。基軸資産と公式契約確認済みトークンを区別し、同一資産のブリッジ・旧銘柄は重複計上しません。国内取引所の約定価格ではありません。既存の24時間騰落ランキング、時価総額、価格、シグナル、研究のデータは変更しません。'
          'Alternative.meは同じ銘柄のUSD観測が10分以内の場合のみ併記し、価格差は (CoinLore÷Alternative.me−1)×100。異なる配信の参考値に差があり得ます。'
          if ja else 'CoinLore global market reference USD values and provider synchronization time are not Japanese executable quotes. Native assets and verified canonical tokens are labeled; bridge copies and legacy tickers are not included as separate assets. '
          'Existing price, market-cap, gainers, signal and research datasets are unchanged. Alternative.me USD prices appear only with a matching asset and observations within ten minutes; '
          'difference = (CoinLore / Alternative.me − 1) × 100. Independent reference feeds can differ.')
    n_ratio,ratio_summary=turnover_summary(rows,ja)
    n_share,share_summary=cap_share_summary(rows,ja)
    ratio_note=('出来高÷時価総額＝同じ配信・同じ確認版の24時間USD出来高÷USD時価総額。時価総額100ドル、出来高10ドルなら10%。複数回の売買を含み、流通枚数の何割が取引されたかや国内取引所の約定可能性・板の厚さ・スプレッドを表さず、高低から相場の方向も判定できません。未取得は—。' if ja else '24h volume / market cap divides the same edition’s reported USD volume by reported USD market cap. $10 volume and $100 market cap gives 10%. Repeated trades can be included; this does not measure the share of tokens traded, domestic execution, order-book depth or spreads, nor predict price direction. Missing values are shown as a dash.')
    identity_map = escape(json.dumps({symbol:[IDENTITIES[symbol]['id'],IDENTITIES[symbol]['nameid'],IDENTITIES[symbol]['name'],IDENTITIES[symbol]['kind'],IDENTITIES[symbol].get('canonical_contract')]
                                      for symbol in reviewed},ensure_ascii=False,separators=(',', ':')),quote=True)
    synced_marker = escape(source['synced_at'] if source else '',quote=True)
    header=(f'<section id="coinlore-comparison" aria-labelledby="coinlore-title" data-identities="{identity_map}" '
            f'data-source-url="{escape(PRICE_URL,quote=True)}" data-synced-at="{synced_marker}" data-retrieved-at="{escape(source["retrieved_at"],quote=True)}"><h3 id="coinlore-title">{heading}</h3>'
            f'<p id="coinlore-coverage" data-eligible="{len(eligible)}" data-reviewed="{len(reviewed)}" data-observed="{len(rows)}" class="market-meta">{escape(status)}</p>'
            f'<p id="coinlore-turnover-summary" data-ratio-count="{n_ratio}" class="market-meta">{escape(ratio_summary)}</p>'
            f'<p class="market-meta">{href(CREDIT,"Data provided by CoinLore")} · {href(DOCS,"API・利用条件" if ja else "API and terms")}</p>')
    timing = ''
    entries=[]
    if source and rows:
        synced=datetime.fromisoformat(source['synced_at'])
        timing=(f'<p id="coinlore-timing" class="market-meta">{"保存済データの同期" if ja else "Saved snapshot synced"} '
                f'{timestamp(source["synced_at"],language)} · {"取得" if ja else "Retrieved"} {timestamp(source["retrieved_at"],language)}</p>')
        alternatives=market.get('latest_tickers',{})
        for symbol,row in sorted(rows.items()):
            alt,alt_time=comparable_alt(alternatives.get(symbol,{}),synced)
            change=row.get('change_24h')
            change_label=f' · 24h {change:+.2%}' if type(change) in (float,int) and isfinite(change) else ''
            alt_label=money(alt)
            if alt is not None:
                diff=(row['amount_usd']/alt-1)*100
                alt_label += f'<br><small>{timestamp(alt_time,language)} · {diff:+.2f}%</small>'
            category=('基軸資産' if ja else 'Native asset') if row['kind']=='native' else ('正規契約トークン' if ja else 'Canonical token')
            entries.append(f'<tr data-coinlore-id="{escape(row["id"],quote=True)}" data-coinlore-symbol="{escape(symbol,quote=True)}">'
                           f'<th scope="row">{href("https://www.coinlore.com/coin/"+row["nameid"],symbol)}<br><small>{escape(category)}</small></th>'
                           f'<td>{money(row["amount_usd"])}<br><small>{escape(change_label)}</small></td>'
                           f'<td>{alt_label}</td><td>{money(row.get("cap_usd"))}<br><small>{"24h出来高" if ja else "24h volume"} {money(row.get("volume_usd_24h"))}<br>{"出来高比" if ja else "Volume / cap"} <span data-volume-cap-ratio="{escape(symbol,quote=True)}">{escape(ratio_text(turnover_ratio(row)))}</span></small></td></tr>')
    else:
        timing='<p id="coinlore-timing" class="market-meta">'+('CoinLoreの適格観測は現在未取得です。' if ja else 'No eligible CoinLore observation collected.')+'</p>'
    labels=('銘柄','CoinLore USD / 24h','Alternative.me USD / 差','時価総額・出来高USD') if ja else (
        'Asset','CoinLore USD / 24h','Alternative.me USD / difference','Market cap / volume USD')
    table=('<table id="coinlore-table" class="search-report-table"><thead><tr>'
           +''.join(f'<th scope="col">{escape(s)}</th>' for s in labels)
           +'</tr></thead><tbody>'+''.join(entries)+'</tbody></table>') if entries else ''
    summary='価格の別配信比較を見る' if ja else 'Open independent-price comparison'
    freshness_note=('保存参考値。閲覧時点で同期から1時間を超えた場合、最新観測ではありません。' if ja else 'Saved reference values. More than one hour after synchronization, these are not latest observations.')
    freshness=f'<p data-coinlore-freshness="saved" class="market-meta">{freshness_note}</p>'
    return (header+timing+freshness+f'<details id="coinlore-details"><summary>{summary}</summary><p>{escape(note)}</p>'
           f'<p id="coinlore-cap-share" data-cap-share-count="{n_share}">{escape(share_summary)}</p><p>{escape(ratio_note)}</p>{table}</details></section>')
