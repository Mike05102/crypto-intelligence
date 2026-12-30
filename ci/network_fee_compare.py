"""Same-day native-network fee averages, not exchange fees or transfer quotes."""
from datetime import datetime,timezone,timedelta
from decimal import Decimal,InvalidOperation
from math import isfinite
from html import escape
from ci.asset_price_reference import observation
from ci.briefing import href,timestamp
from ci.sources import ECB_FX,SPECTRUM_LIVE,KEYHOLE_PAGE

SYMBOLS=('ETH','BCH','DOGE','LTC')

def matched_rows(market):
    """Same UTC period/provider and native transaction scope; never impute a fee."""
    try:
        built=datetime.fromisoformat(market['built_at'])
        if built.utcoffset() is None:return []
    except (TypeError,ValueError,KeyError):return []
    rows=[]
    for symbol in SYMBOLS:
        try:
            n=market['network_activities'][symbol];f=n['daily_fees'];d=n['latest']
            root=f'{KEYHOLE_PAGE}/api/v1/series?metric={symbol.lower()}.'
            fee_source=root+'FeesTotal&interval=24h&limit=20000'
            tx_source=root+'TransactionCount&interval=24h&limit=20000'
            if n.get('scope')!='native_transactions' or f['currency']!=symbol or f['source_url']!=fee_source or tx_source not in n['source_urls'] or f['end']!=d['time']:continue
            day,fget,nget=map(datetime.fromisoformat,(f['end'],f['retrieved_at'],n['retrieved_at']))
            if any(x.utcoffset() is None for x in (day,fget,nget)):continue
            day=day.astimezone(timezone.utc)
            if day.hour or day.minute or day.second or day.microsecond or not day<=min(fget,nget)<=max(fget,nget)<=built or built-day>timedelta(days=3):continue
            fee,tx=f['amount'],d['transactions']
            if not all(type(x) in (int,float) and isfinite(x) and x>0 for x in (fee,tx)) or int(tx)!=tx:continue
            mean=Decimal(str(fee))/Decimal(str(tx))
            rows.append({'symbol':symbol,'day':day,'fee':Decimal(str(fee)),'tx':int(tx),'mean':mean,'price':observation(market,symbol,allow_generic=True)})
        except (KeyError,TypeError,ValueError,InvalidOperation,OverflowError):continue
    if not rows:return []
    common=max(row['day'] for row in rows)
    rows=[r for r in rows if r['day']==common]
    # No mixed FX dates or substantially different timestamps in the JPY comparison.
    prices=[r['price'] for r in rows if r['price']]
    same=bool(prices) and len(prices)==len(rows) and len({(p['fx_day'],p['usd_eur'],p['jpy_eur']) for p in prices})==1
    if same:
        times=[datetime.fromisoformat(p['observed']) for p in prices]
        same=max(times)-min(times)<=timedelta(minutes=10) and built-min(times)<=timedelta(hours=1)
    for r in rows:r['yen']=r['mean']*r['price']['yen'] if same else None
    return rows

def render(market,language):
    ja=language=='ja';rows=matched_rows(market);base='/' if ja else '/en/'
    title='ネットワークの実測平均手数料：ETH・BCH・DOGE・LTC' if ja else 'Observed network fees: ETH, BCH, DOGE and LTC'
    lead=('取引所の送付料金と、ブロックチェーン上の手数料は別です。以下は同じデータ提供元・UTC日足の総手数料を取引件数で割った実測平均です。'
          if ja else 'An exchange withdrawal charge differs from the blockchain fee. These are observed total fees divided by transaction count, using the same data provider and UTC daily interval.')
    if not rows:return f'<section id="network-fee-observations"><h2>{title}</h2><p>{lead}</p><p>{("同一条件の最新観測は未収録です。" if ja else "No matching recent observations are available.")}</p></section>'
    day=rows[0]['day'].date().isoformat()
    yen=all(r['yen'] is not None for r in rows)
    table_rows=[]
    for r in rows:
        s=r['symbol'];p=r['price'];value=f'{r["mean"]:.8f} {s}'
        cells=f'<tr data-network-fee-symbol="{s}"><th scope="row"><a href="{base}assets/{s.lower()}/">{s}</a></th><td>{r["tx"]:,}</td><td>{r["fee"]:,.4f} {s}</td><td>{value}</td>'
        if yen:cells+=f'<td data-network-fee-yen="{r["yen"]:.12f}">¥{r["yen"]:,.2f}</td>'
        table_rows.append(cells+'</tr>')
    labels=['銘柄','取引件数','総手数料','1取引平均'] if ja else ['Asset','Transactions','Total fees','Mean per transaction']
    if yen:labels+=['参考円換算' if ja else 'Indicative JPY']
    headers=''.join(f'<th scope="col">{x}</th>' for x in labels)
    stamp=f'UTC日足終了 {day}' if ja else f'UTC daily close {day}'
    detail=''
    if yen:
        times=[r['price']['observed'] for r in rows];p=rows[0]['price']
        detail=(f'<p>{("参考円換算の価格観測" if ja else "Indicative conversion using price observations")}: {timestamp(min(times),language)} – {timestamp(max(times),language)} · '
                f'{href(SPECTRUM_LIVE,"CoinSpectrum · CC BY 4.0")} × {href(ECB_FX,"ECB "+p["fx_day"])}.</p>')
    caveat=('過去の異なる種類・サイズの取引を含む平均です。個別送金の料金・現在の手数料率・取引所の出庫料金とは異なり、送金先や銘柄の推奨ではありません。参考円換算は表示した別時点の価格・公表為替を掛けた値です。'
            if ja else 'A historical average across different transaction types and sizes, not an individual transfer quote, current fee rate or exchange withdrawal charge, nor a recommendation. Indicative JPY uses the separately dated price observations and published FX.')
    missing=[s for s in SYMBOLS if s not in {r['symbol'] for r in rows}]
    coverage=f'<p>{("同じ条件で未収録" if ja else "Not available on matching terms")}: {", ".join(missing)}.</p>' if missing else ''
    sources=' · '.join(href(f'{KEYHOLE_PAGE}/charts/{r["symbol"].lower()}/?metric={r["symbol"].lower()}.FeesTotal',r["symbol"]+' fees')+' / '+href(f'{KEYHOLE_PAGE}/charts/{r["symbol"].lower()}/?metric={r["symbol"].lower()}.TransactionCount',('件数' if ja else 'count')) for r in rows)
    return f'<section id="network-fee-observations"><h2>{title}</h2><p>{lead}</p><div class="table-scroll"><table><caption>{stamp} · CryptoKeyhole CC BY 4.0</caption><thead><tr>{headers}</tr></thead><tbody>{"".join(table_rows)}</tbody></table></div>{coverage}<details class="source-details"><summary>{("計算方法・出典" if ja else "Method and sources")}</summary><p>{caveat}</p>{detail}<p>{sources}</p></details></section>'


def asset_summary(row, language):
    """One concise sourced result and reciprocal comparison link; no inferred fee."""
    if not row:
        return ''
    ja=language=='ja';base='/' if ja else '/en/'
    target=base+'guides/japan-crypto-spot-check/#network-fee-observations'
    label=('ネットワーク平均手数料の比較・収録状況' if ja else
           'Network fee comparison and coverage')
    if row['symbol']=='ETH':
        # ETH already has a source-backed average in its gas lesson.
        # The shared table has the stricter same-day comparison conditions.
        return f'<p id="asset-network-fee-comparison">{href(target,label)}</p>'
    s=row['symbol'];day=row['day'].date().isoformat()
    value=f'{row["mean"]:.8f} {s}'
    stamp=(f'UTC日足終了 {day}' if ja else f'UTC daily close {day}')
    lead=('1取引あたりの実測平均手数料' if ja else 'Observed mean network fee per transaction')
    note=('過去の日平均、個別送付料金ではありません。' if ja else
          'Historical daily average, not an individual transfer fee.')
    source=href(f'{KEYHOLE_PAGE}/charts/{s.lower()}/?metric={s.lower()}.FeesTotal','CryptoKeyhole CC BY 4.0')
    return (f'<p id="asset-network-fee-comparison"><strong>{lead}: {value}</strong> · '
            f'{stamp} · {source} · {note} {href(target,label)}</p>')
