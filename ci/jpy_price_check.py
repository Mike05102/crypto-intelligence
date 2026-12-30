"""Domestic price discovery links and a reconciliation of licensed reference feeds.

No venue query or association data is redistributed. The yen comparison is
computed only from the site's already-collected USD observations and ECB rate.
"""
from datetime import datetime, date, timezone
from decimal import Decimal
from ci.asset_price_reference import observation
from ci.price_source_comparison import compare
from ci.briefing import href, timestamp
from ci.sources import ECB_FX, MARKET_TICKERS, SPECTRUM_LIVE

JVCEA = 'https://jvcea.or.jp/statistics/refer_rate/'
GMO_MARKET = 'https://coin.z.com/jp/corp/information/'
GMO_CLOSE = 'https://coin.z.com/jp/corp/information/closing-prices/'
PRICE_METHOD = 'https://bitflyer.com/ja-jp/faq/4-9'
REVIEWED = '2026-12-31'


def yen_comparison(market):
    """Reuse eligible source pairs, requiring both to share a valid ECB FX date/rate."""
    rows = []
    for pair in compare(market):
        fx = observation(market, pair['symbol'])
        if not fx:
            continue
        a_day, b_day = (datetime.fromisoformat(pair[key]).astimezone(timezone.utc).date()
                        for key in ('t1','t2'))
        fx_day = date.fromisoformat(fx['fx_day'])
        if a_day != b_day or not 0 <= (a_day-fx_day).days <= 7 or fx['observed'] != pair['t2']:
            continue
        factor = fx['jpy_eur']/fx['usd_eur']
        # B was independently reconciled by reference-price observation.
        a = Decimal(str(pair['a']))*factor
        b = Decimal(str(pair['b']))*factor
        rows.append(dict(symbol=pair['symbol'], a_yen=a, b_yen=b, fx_day=fx_day.isoformat(),
                         fx_rate=factor, a_obs=pair['t1'], b_obs=pair['t2'],
                         gap=pair['gap'], difference=b-a, relative=b/a-1))
    return rows


def _money(value):
    return '¥'+format(Decimal(format(value,'.7g')),',f')


def render(market, language):
    ja = language == 'ja'
    title = '国内取引所の仮想通貨・円価格はどこで確認？' if ja else 'Where to check actual Japanese crypto prices in yen'
    lead = ('国内の現在の提示値は各業者の公式画面で確認できます。複数業者の過去の円建て約定の参考値はJVCEAにも公表されています。'
            if ja else 'Check the operator’s official display for its current quote. JVCEA also publishes past reference rates based on domestic spot executions across operators.')
    links = (
        (GMO_MARKET, 'GMOコイン：価格・チャート一覧', 'GMO Coin: price and chart list',
         '販売所の価格（販売所にない銘柄は現物取引所価格）', 'Dealer prices; spot exchange prices for assets without a dealer market'),
        (GMO_CLOSE, 'GMOコイン：過去の終値一覧', 'GMO Coin: historical closing prices',
         '販売所の仲値を中心とした系列。現物終値や外部系列の場合もある', 'Mainly dealer midpoints; may instead use spot closes or an external feed'),
        (JVCEA, 'JVCEA：国内現物の参考価格', 'JVCEA: domestic spot reference rates',
         '国内の売買成立実績から集計。BTC・ETH・XRP・SOL等', 'Aggregated completed domestic trades, including BTC, ETH, XRP and SOL'),
    )
    source_list = ''.join(f'<li>{href(url,j if ja else e)} — {dj if ja else de}</li>'
                          for url,j,e,dj,de in links)
    method = ('JVCEAは21時を中心に前後15分間の約定レートを各業者の取引数量で加重集計し、販売所は売・買を別々に公表します。公表は通常翌営業日の17時で、リアルタイムの提示値ではありません。CIはこの業者データや協会データを再配信しません。'
              if ja else 'JVCEA weights completed trades by volume across venues during a half-hour window around 21:00 JST, publishing dealer buy and sell rates separately. Publication is normally at 17:00 JST on the next eligible business day. CI does not republish these venue or association price datasets.')
    actual = ('<p>'+href(PRICE_METHOD,'表示価格と購入価格の違い（bitFlyer公式）' if ja else 'Why display and purchase prices differ (bitFlyer FAQ)')+
              ' · '+href('#round-trip-cost','自分の買値・売値で往復費用を計算' if ja else 'Calculate round-trip fees from your own quotes')+'</p>')
    rows=yen_comparison(market)
    result=''
    if rows:
        heading = ('同じ為替で比較した日本円の参考価格一覧' if ja else 'Indicative yen price list with matched FX')
        intro = ('既存2社の海外USD価格を同じECB為替で換算した実測ベースの比較です。国内円建ての約定価格ではありません。'
                 if ja else 'Two saved, observed global USD price feeds converted using the same ECB FX rate. These are not Japanese executable prices.')
        labels = ('銘柄','参考円 A','参考円 B','B−A（円）') if ja else ('Asset','JPY ref A','JPY ref B','B minus A (JPY)')
        cells=''.join(f'<tr data-jpy-feed-symbol="{r["symbol"]}">'
                      f'<th scope="row">{href(("/" if ja else "/en/")+"assets/"+r["symbol"].lower()+"/",r["symbol"])}</th>'
                      f'<td>{_money(r["a_yen"])}</td><td>{_money(r["b_yen"])}</td>'
                      f'<td>{"+" if r["difference"]>0 else "-" if r["difference"]<0 else ""}{_money(abs(r["difference"]))}<br>{r["relative"]:+.3%}</td></tr>'
                      for r in rows)
        clocks = ''.join(f'<li>{r["symbol"]} · A {timestamp(r["a_obs"],language)} · B {timestamp(r["b_obs"],language)} · '
                         f'ECB {r["fx_day"]} · 1 USD ≈ ¥{r["fx_rate"]:.6f}</li>' for r in rows)
        limitation = ('保存時点から1時間以内、AとBの観測差10分以内かつ同一UTC日。対象市場、集計方法と観測時刻に依存する比較で、差を国内市場の割高・割安、スプレッドや裁定利益とみなせません。'
                      if ja else 'The two observations are within an hour of the saved build, within ten minutes of each other, and share a UTC day. Differences reflect possible market, method and timing effects; they do not measure a domestic premium, executable spread or arbitrage profit.')
        date_label=('保存ビルド時点 ' if ja else 'Saved build ') + timestamp(market['built_at'],language)
        src_a=href(MARKET_TICKERS,'A: Alternative.me')
        src_b=href(SPECTRUM_LIVE,'B: CoinSpectrum · CC BY 4.0')
        fx_src=href(ECB_FX,'ECB')
        result=(f'<h3>{heading}</h3><p>{intro}</p><table class="search-report-table"><thead><tr>'+
                ''.join(f'<th scope="col">{c}</th>' for c in labels)+
                f'</tr></thead><tbody>{cells}</tbody></table>'
                f'<p>{date_label} · {src_a} · {src_b} · {fx_src}</p>'
                f'<details class="source-details"><summary>{"観測時刻・計算方法" if ja else "Observation times and method"}</summary><p>{limitation}</p><ul>{clocks}</ul></details>')
    return (f'<section id="jpy-price-sources" data-jpy-feed-count="{len(rows)}"><h2>{title}</h2><p>{lead}</p><ul>{source_list}</ul>'
            f'<details class="source-details"><summary>{"国内の参考価格と表示価格の違い" if ja else "Domestic reference rates versus displayed prices"}</summary><p>{method}</p></details>'
            f'{result}{actual}<p><time datetime="{REVIEWED}">{"12/31確認" if ja else "Reviewed Dec 31"}</time></p></section>')
