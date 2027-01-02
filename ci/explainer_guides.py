"""Editorial field guides, linked to research and market reference pages."""
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from ci.asset_price_reference import observation as reference_price_observation
from ci.volume_direction_example import guide_reference as volume_direction_reference
from ci.jpy_price_check import render as jpy_price_sources
from ci.network_fee_compare import render as network_fee_observations
from html import escape
from math import isclose, isfinite
from statistics import median

from ci.asset_pages import write_page
from ci.transfer_cost import terms_rows, render as transfer_calculator
from ci.turnover_followthrough import render as followthrough_report
from ci.turnover_position import turnover_rank_rows, TURNOVER_CSV, write_turnover_csv, turnover_dataset
from ci.briefing import instant, spot_symbols, timestamp
from ci.sources import ECB_FX, KEYHOLE, MAKETO, SOURCES, SPECTRUM_LIVE

SLUGS = ('crypto-volume-spike', 'crypto-order-book-liquidity', 'japan-crypto-spot-check')
PATHS = {slug: {'ja': f'/guides/{slug}/', 'en': f'/en/guides/{slug}/'} for slug in SLUGS}
# This focused guide is reached from the existing fee and listings guides, not
# added to the user's deliberately minimal homepage navigation.
ANNUAL_RECORD_PATHS = {'ja':'/guides/crypto-annual-trade-records/',
                       'en':'/en/guides/crypto-annual-trade-records/'}
ANNUAL_RECORD_REVIEW_DATE = '2027-01-03'
GUIDE_ROUTES = {url for paths in PATHS.values() for url in paths.values()} | set(ANNUAL_RECORD_PATHS.values())

REFERENCE = {
    'order_book': 'https://api.coin.z.com/docs/en/',
    'dealer': 'https://bitflyer.com/ja-jp/faq/4-2',
    'register': 'https://www.fsa.go.jp/policy/virtual_currency/',
}
TITLES = (
    ('仮想通貨の出来高急増をどう読む？価格と取引所で確かめる3ステップ',
     'How to Read a Crypto Volume Spike: Price, Venue and Follow-Through'),
    ('仮想通貨の板が薄いとは？スプレッド・板の厚さ・約定価格の見方',
     'What Is a Thin Crypto Order Book? Spread, Depth and Execution'),
    ('仮想通貨の手数料比較｜販売所のスプレッドと取引所の往復コスト',
     'Japan Crypto Trading Fees: Dealer Spreads and Round-Trip Costs'),
)
DESCRIPTIONS = (
    ('出来高5倍の意味は取引規模や終値で変わります。同じペア・同じ時間で比べ、次の確定足と別の現物市場で見直す手順を、3つの架空例と過去検証へのリンクで解説。',
     'A fivefold volume spike can mean different things. Match the pair and window, compare the close, then check another spot market and the next complete bar.'),
    ('最良の買値・売値と、注文が何円で約定するかは別です。架空の板で平均約定価格とスプレッドを計算し、出来高と板の厚さを見分けます。',
     'The best quote may cover only part of your order. Work through a sample book to separate spread, depth, weighted average execution and past trading volume.'),
    ('国内4社の現物手数料と送付・円出金条件を公式資料で比較。BTC・ETH・XRP・SOLなど8銘柄は希望数量の送付手数料を計算可能。JVCEAの過去のスプレッド調査と、同じ数量の買値・売値・手数料から往復コストを計算するツール。現在の提示価格ではありません。',
     'Compare four Japanese operators’ published spot fees, funding and transfer terms, an eight-asset crypto withdrawal cost calculator, historical JVCEA spread evidence and a same-quantity round-trip cost calculator. Not live quotes.'),
)
LABELS = (
    ('出来高急増を読む', 'Read a volume spike'),
    ('板とスプレッドを読む', 'Read depth and spread'),
    ('国内取引の手数料・円価格を確認', 'Japan spot fees and price checks'),
)


def local(language, path):
    return ('/en' if language == 'en' else '') + path


def link(url, label):
    return f'<a href="{escape(url, quote=True)}">{escape(label)}</a>'


def guide_link(language, index, label=None):
    return link(PATHS[SLUGS[index]][language], label or LABELS[index][language == 'en'])


def crosslinks(language, indices, heading=None):
    title = heading or ('数字の見方を深掘り' if language == 'ja' else 'Read the market data in context')
    entries = ''.join(f'<li>{guide_link(language, i)}</li>' for i in indices)
    return f'<aside class="editorial-links"><h2>{escape(title)}</h2><ul>{entries}</ul></aside>'


def table(head, rows, caption):
    def cell(v):
        return escape(str(v))
    headers = ''.join(f'<th scope="col">{cell(h)}</th>' for h in head)
    body = ''.join('<tr>' + f'<th scope="row">{cell(row[0])}</th>' +
                   ''.join(f'<td>{cell(v)}</td>' for v in row[1:]) + '</tr>' for row in rows)
    return (f'<table class="search-report-table"><caption>{escape(caption)}</caption>'
            f'<thead><tr>{headers}</tr></thead><tbody>{body}</tbody></table>')


def wrap(heading, paragraphs):
    return f'<h2>{escape(heading)}</h2>' + ''.join(f'<p>{paragraph}</p>' for paragraph in paragraphs)


def volume(language, listing_available):
    ja = language == 'ja'
    board = guide_link(language, 1, '出来高と板の厚さの違い' if ja else 'the difference between volume and depth')
    jp = guide_link(language, 2)
    study = link(local(language, '/price-move-research/#volume-surge'),
                 '出来高急増の過去検証' if ja else 'the historical volume-spike test')
    start = ('出来高が増えたという事実だけでは、上がる方向は分かりません。'
             '「何と比べて増えたか」「終値がどこに残ったか」「別市場でも起きたか」の順に見ます。' if ja else
             'More volume means more trading took place. It does not show which direction price will go. '
             'Start with the comparison window, then check where the price closed and whether the move appeared elsewhere.')
    comparison = ('出来高を金額で表示する場合は、同じ現物の取引ペア・市場・表示通貨・期間で比べます。'
                  '例として24時間の取引額を、過去の同じ長さの期間の中央値と比較します。'
                  '20万円→100万円も、2億円→10億円も5倍ですが、成立した取引額の大きさは違います。' if ja else
                  'Compare the same spot pair, venue, quote currency and window. For example, compare 24-hour turnover in quote currency to '
                  'the median of comparable periods. ¥200,000→¥1 million and ¥200 million→¥1 billion are both fivefold changes, but very different amounts traded.')
    what = ('サイトの24時間出来高倍率は提供元の30日中央値との比較です。単一取引所の足や、過去検証の判定とは別の数字です。'
            '集計の締め時刻や対象が違うデータを、そのまま横並びにしません。' if ja else
            'The site’s 24-hour multiple uses its provider’s 30-day median. That is distinct from single-venue candles and the historical study’s rules. '
            'Do not compare measures as though their cutoffs and coverage were identical.')
    observations = (
        ('直前レンジの上で引けた', '上で終えた事実。次の確定足でも同水準を保つかを見る。'),
        ('一時上に出てレンジ内で引けた', '高値だけで判断すると上抜けに見える。終値では抜けていない。'),
        ('レンジの下で引けた', '大きな売買を伴う下落でも、同じ出来高急増の数字は出る。'),
    ) if ja else (
        ('Close above prior range', 'Price held above the range at the close. Check the next completed bar.'),
        ('Pushed above but closed inside', 'A breakout appears if you look at the high alone, but did not hold into the close.'),
        ('Close below prior range', 'Heavy trading can accompany a drop and generate the same volume spike.'),
    )
    follow = (f'未確定の足は更新されます。次の確定足と別の同種の現物市場で同じ現象があるか確認し、公式の上場・停止・障害情報を照らします。'
              f'単独市場だけなら、その市場の観測として残します。円の現物データを確認する方法は {jp} へ。' if ja else
              f'An open candle can change. Recheck the next complete bar, another comparable spot market and official listing or outage notices. '
              f'A move isolated to one venue stays a venue-specific observation. For JPY checks, see {jp}.')
    evidence = (f'今見えている事実を記述するのと、その後を予測できるかを調べるのは別です。'
                f'{study} では、価格変化だけの条件や比較群に対して何が残ったかを確認できます。'
                f'なお、取引が多くても直近の価格で希望量が約定するとは限りません。{board} も参照してください。' if ja else
                f'Describing the present is different from predicting what follows. See {study} for benchmarks and comparison groups. '
                f'High turnover also does not guarantee that an intended size could execute near the last trade; see {board}.')
    return (f'<p class="research-answer">{start}</p>' +
            wrap('1. 同じ条件で倍率と金額を見る' if ja else '1. Match the comparison window', (comparison, what)) +
            wrap('2. 終値を直前の値幅と比べる' if ja else '2. Compare the close with the prior range', ()) +
            table(('同じ出来高5倍でも', '確認する事実') if ja else ('Same fivefold spike', 'What to check'), observations,
                  '架空の3ケース。売買のサインではありません。' if ja else 'Three hypothetical scenarios, not trade signals.') +
            wrap('3. 次の確定足と別の市場で照合する' if ja else '3. Check follow-through and another venue', (follow,)) +
            wrap('過去の検証とどうつながる？' if ja else 'How this connects to the backtest', (evidence,)))


def order_book(language, listing_available):
    ja = language == 'ja'
    volume_link = guide_link(language, 0)
    jp = guide_link(language, 2)
    rows = (('売り（2枚）', '102円'), ('売り（3枚）', '104円'), ('最良の買い', '100円')) if ja else (
        ('Ask: 2 units', '¥102'), ('Ask: 3 units', '¥104'), ('Best bid', '¥100'))
    initial = ('出来高は「すでに成立した量」。板の厚さは「今見えている、価格ごとの未約定注文の量」です。'
               '前日よく取引された銘柄でも、今の最良価格に少量しかないことはあります。' if ja else
               'Volume describes completed trades. Depth describes the resting quantity now visible at different prices. '
               'A heavily traded asset yesterday may still have little quantity at the best quote today.')
    example = ('最良買い100円と最良売り102円の差がスプレッド2円。仲値101円を基準にすれば約1.98%です。'
               '表示どおりに5枚を買う架空例では、102円で2枚、104円で3枚。平均は (102×2＋104×3) ÷ 5 = 103.2円です。'
               '102円は最良値で、5枚すべての値段ではありません。' if ja else
               'The bid–ask spread is ¥2; divided by the ¥101 midpoint, that is about 1.98%. '
               'If a hypothetical market buy filled against these unchanged asks for all five units, the average would be (¥102×2 + ¥104×3) ÷ 5 = ¥103.2. '
               'The best ask is not the price for all five units.')
    caution = ('これは約定手数料を除いた架空の計算です。実際の板は注文の変更や取消で動き、指値は約定しないこともあります。'
               '注文サイズ、表示時刻、手数料を同じ条件にして比較します。' if ja else
               'The example excludes fees. Resting orders may change or be cancelled. A limit order may not fill. '
               'Compare timing, size and fees under the same conditions.')
    source = link(REFERENCE['order_book'], 'GMOコインの板情報・約定履歴の仕様' if ja else 'GMO Coin’s order-book and trade reference')
    calc = link(local(language, '/guides/japan-crypto-spot-check/#round-trip-cost'),
                '売買往復コストの計算機' if ja else 'the round-trip cost calculator')
    next_ja = f'実際に成立した値段を確かめるなら、板とは別に約定履歴（歩み値）を確認します。データ項目の違いは {source}。観測の入口は {volume_link}、国内の価格確認は {jp}、価格差と手数料の合計は {calc} へ。'
    next_en = f'To see prices that actually traded, inspect the trade history separately from the book. See {source} for the distinction, {volume_link} for observations, and {jp} for JPY quotes. Compare the price gap and explicit fees with {calc}.'
    return (f'<p class="research-answer">{initial}</p>' +
            wrap('架空の板で、5枚分の価格を追う' if ja else 'Follow a five-unit fill through a sample book', ()) +
            table(('表示されている注文', '1枚の価格') if ja else ('Resting order', 'Price per unit'),
                  rows, '架空の現物板。実際の銘柄・価格ではありません。' if ja else 'Hypothetical example, not a live market.') +
            f'<p>{example}</p><p>{caution}</p>' +
            wrap('板と歩み値を使い分ける' if ja else 'Separate the order book from the trade tape', (next_ja if ja else next_en,)))


def execution_cost(language):
    """Illustrative round-trip cash impact with dated, operator-specific fee sources."""
    ja = language == 'ja'
    gmo = link('https://coin.z.com/jp/corp/guide/fees/', 'GMOコイン：手数料' if ja else 'GMO Coin fee schedule')
    flyer = link('https://bitflyer.com/ja-jp/s/commission', 'bitFlyer：手数料' if ja else 'bitFlyer fee schedule')
    maker = link('https://support.coin.z.com/hc/ja/articles/360001782187-Maker-Taker%E3%81%A8%E3%81%AF',
                 'Maker・Takerの定義' if ja else 'maker and taker definitions')
    rows = (
        ('販売所・手数料0%という仮定', '0円', '0円', '1,000円'),
        ('GMOコイン BTC現物・Taker 0.05%', '50円', '49.50円', '1,099.50円'),
        ('bitFlyer BTC現物・適用料率0.15%', '150円', '148.50円', '1,298.50円'),
    ) if ja else (
        ('Illustrative dealer, 0% explicit fee', '¥0', '¥0', '¥1,000'),
        ('GMO Coin BTC spot taker 0.05%', '¥50', '¥49.50', '¥1,099.50'),
        ('bitFlyer BTC spot applicable rate 0.15%', '¥150', '¥148.50', '¥1,298.50'),
    )
    initial = ('「取引手数料無料」でも、同じ数量の購入額と売却額が違えばその差がコストになります。'
               '架空例としてどの方法でも同じ数量を10万円で買い、直後に9万9千円で売れると仮定します。'
               '売買往復の概算コストは、購入額－売却額＋購入手数料＋売却手数料。' if ja else
               'Zero explicit trading fee does not mean zero execution cost. Assume the same quantity costs ¥100,000 to buy and yields ¥99,000 on immediate resale. '
               'Illustrative round-trip cost = gross purchase minus gross sale plus both explicit fees.')
    sources = (f'料率は2026年12月27日に公式表で確認：{gmo}のBTC等の現物はTaker 0.05%、Maker -0.01%。'
               f'{flyer}のBTC現物は直近30日取引量に応じ日次で変わり、10万円未満の区分は0.15%。'
               f'指値でも板にある注文を直ちに取ればTakerになり得ます。{maker}。' if ja else
               f'Official fee schedules checked December 27, 2026: {gmo} lists 0.05% taker and -0.01% maker for BTC and certain other spot assets. '
               f'The {flyer} BTC spot rate varies by prior 30-day volume; the tier below ¥100,000 is 0.15%, updated daily. '
               f'An immediately matching limit order may be a taker; see {maker}.')
    caveat = ('価格差をあえて全行で同じにした計算例です。実際のスプレッドや注文別の約定価格は測定していないため、業者の安さを順位づけできません。'
              '端数処理・手数料徴収通貨・適用料率・入出金費用も実際の条件で照合してください。' if ja else
              'All rows deliberately assume the same price gap. No actual spreads or fills were collected, so the table cannot rank operators by total cost. '
              'Check actual rounding, fee settlement currencies, applicable rates and deposit or withdrawal charges.')
    return (wrap('取引手数料無料でもコストはゼロ？' if ja else 'Does a zero trading fee mean zero cost?', (initial,)) +
            table(('方式・料率の例', '購入側手数料', '売却側手数料', '往復概算コスト') if ja else
                  ('Illustrative route and rate', 'Buy fee', 'Sell fee', 'Round-trip cost'), rows,
                  '価格差1,000円がすべて同じ場合の比較（架空価格）' if ja else 'Identical hypothetical ¥1,000 price gap in each row') +
            f'<p>{sources}</p><p>{caveat}</p>')


def historical_spread_evidence(language):
    """A small, attributed extract of historical survey facts, not a quote feed."""
    ja=language=='ja'
    title='販売所のスプレッドと取引所手数料：実績調査では？' if ja else 'What did the historical dealer-spread and exchange-fee survey find?'
    source=link('https://jvcea.or.jp/cms2026/wp-content/uploads/2026/09/tokei_20260930.pdf#page=35',
                'JVCEA「暗号資産取引についての年間報告 2025年度」p.35（2026年9月30日公表）' if ja else
                'JVCEA Annual Report on Cryptoasset Trading, FY2025, p.35 (September 30, 2026)')
    body=('2025年4月〜2026年3月の国内現物取引の調査例です。BTCで各会員の実勢手数料の中間値を集計した販売所スプレッドの範囲は0.54〜12.85%、取引所手数料は0〜0.08%でした。SOLでは販売所の同じ範囲が1.05〜20.00%でした。'
          if ja else
          'In the Japanese spot-market survey for April 2025–March 2026, BTC dealer spreads ranged from 0.54–12.85% across member-level midpoints, while the exchange-fee measure ranged from 0–0.08%. The corresponding dealer range for SOL was 1.05–20.00%.')
    caveat=('報告全体は32会員を対象としていますが、この表の銘柄別集計社数は記載されていません。異常値の影響を抑えるため、個々の取引の最大・最小でなく各会員の中間値の範囲です。'
            '販売所の買値・売値の差と取引所の明示手数料は異なる尺度で、後者にも板の価格差が別途あります。現在の提示価格、各社の最小・最大や総費用・約定を示す値ではありません。事前に実際の売買見積額と手数料を確認し、下の計算機で同数量の往復を比較してください。'
            if ja else
            'The report covers 32 members overall but does not state this table’s member count by asset. It uses the range of member-level midpoints to reduce the effect of outliers, not individual transaction minima and maxima. '
            'A dealer’s buy/sell price gap and an explicit exchange fee are different measures; exchange orders also face the book’s price gap. These are not today’s quotes, operator-specific bounds, total costs or guaranteed fills. Compare actual buy/sell quote amounts and fees for the same quantity using the calculator below.')
    return f'<section id="historical-spread-evidence"><h2>{escape(title)}</h2><p>{escape(body)}</p><p>{escape(caveat)}</p><p>{source}</p></section>'



def official_fee_comparison(language):
    """Dated selection of official spot fee schedules, not live spread or execution."""
    ja = language == 'ja'
    gmo = link('https://coin.z.com/jp/corp/guide/fees/', 'GMOコイン' if ja else 'GMO Coin')
    sbi = link('https://www.sbivc.co.jp/services/fee', 'SBI VCトレード' if ja else 'SBI VC Trade')
    check = link('https://coincheck.com/ja/exchange/fee', 'Coincheck')
    flyer = link('https://bitflyer.com/ja-jp/s/commission', 'bitFlyer Lightning')
    # Both the rate and the numerical equivalent are shown; a ten-man-yen
    # yen-equivalent execution is just a common scale, not an observed fill.
    entries = (
        (('GMOコイン' if ja else 'GMO Coin'), 'BTC / ETH / XRP / DAI', '-0.01%', '0.05%', 50),
        (('GMOコイン' if ja else 'GMO Coin'), 'その他の現物銘柄' if ja else 'Other listed spot assets', '-0.03%', '0.09%', 90),
        (('SBI VCトレード' if ja else 'SBI VC Trade'), '現物取引所の公表料率' if ja else 'Published spot exchange rate', '-0.01%', '0.05%', 50),
        ('Coincheck', 'BTC / ETH / XRP / SOL', '0%', '0%', 0),
        ('Coincheck', 'ETC / IOST / FNCT', '0.05%', '0.10%', 100),
        ('bitFlyer Lightning', 'BTC/JPY / ETH/JPY / XRP/JPY', '0.01–0.15%', '0.01–0.15%', (10,150)),
    )
    def money(value):
        text = f'{value[0]:,}–{value[1]:,}' if isinstance(value,tuple) else f'{value:,}'
        return text+'円' if ja else '¥'+text
    rows = [(provider+' · '+assets, maker, taker, money(cost)) for provider,assets,maker,taker,cost in entries]
    title = '国内4社の現物取引所手数料：BTC・ETH・XRPなど' if ja else 'Spot exchange fees at four Japanese operators: BTC, ETH, XRP and more'
    note = ('2026年12月27日に各社の公式手数料表を確認。10万円相当の片道約定で料率分だけを比較した計算例です。'
            'bitFlyerはMaker/Taker別の一律料率ではなく、直近30日の取引量による共通の適用範囲を両欄に表示しています。'
            '10万円未満の取引量区分は0.15%（150円相当）。手数料徴収通貨や丸めは業者・通貨ペアで異なります。'
            '銘柄による料率差だけでも、同じ10万円相当でCoincheckのBTCとETCは0円と100円、GMOのBTCとその他の現物銘柄は50円と90円になります。'
            'これは実際の提示価格、板の厚さ、注文受付、約定、入出金費用や総コストの比較ではありません。最新の公式条件をご確認ください。' if ja else
            'Official schedules checked on December 27, 2026. The monetary column estimates just the explicit fee for one hypothetical ¥100,000-equivalent fill. '
            'For bitFlyer both columns show its shared volume-tier rate range, not distinct maker/taker schedules; prior 30-day volume below ¥100,000 corresponds to 0.15% (¥150 equivalent). '
            'Fee settlement currency and rounding vary. Coincheck’s BTC and ETC examples differ by ¥100, while GMO’s BTC and other listed spot asset examples differ by ¥40. '
            'This is not a comparison of live quotes, depth, order availability, fills, funding costs or total costs. Check the official terms for the pair.')
    headers = ('業者・対象','Maker','Taker','10万円相当・片道') if ja else ('Operator and scope','Maker','Taker','¥100k, one side')
    caption = '公表料率と片道の手数料相当額（架空約定、選定例）' if ja else 'Published rates and illustrative one-way fee equivalents (selected examples)'
    change = ('GMOコインのSOL現物取引：2027年1月23日の定期メンテナンス後に料率変更予定。Maker −0.03% → −0.01%、Taker 0.09% → 0.05%。10万円相当の片道Taker手数料は90円 → 50円（計算例）。適用基準は発注時ではなく約定時です。SOL以外の現物料率は変更なし。' if ja else
              'GMO Coin SOL spot trading: a rate change is scheduled after maintenance on January 23, 2027. Maker −0.03% to −0.01%; taker 0.09% to 0.05%. A ¥100,000-equivalent one-way taker execution would change from ¥90 to ¥50 in this example. The new rate applies by execution time, not order placement. Other spot asset rates are unchanged.')
    notice=link('https://coin.z.com/jp/news/2026/12/16895/', '12月18日の公式変更予定' if ja else 'Official December 18 announcement')
    return f'<section id="official-spot-fees"><h2>{title}</h2><p>{note}</p>' + table(headers, rows, caption) + f'<p id="gmo-sol-fee-change">{escape(change)} {notice}</p><p>{gmo} · {sbi} · {check} · {flyer}</p></section>'


def crypto_transfer_fee_comparison(language):
    """Individual-account external crypto transfer terms, not trade fees."""
    ja=language=='ja'
    gmo='https://coin.z.com/jp/corp/guide/deposit-withdrawal/'
    flyer='https://bitflyer.com/ja-jp/s/commission'
    sbi='https://www.sbivc.co.jp/services/service-overview'
    check='https://coincheck.com/ja/info/fee'
    title='仮想通貨の送金手数料・最小送付数量を比較：BTC・ETH・XRP・BCH・LTC・SOL・DOT・LINK' if ja else 'Japan crypto withdrawal fees and minimum transfers: BTC, ETH, XRP, BCH, LTC, SOL, DOT and LINK'
    desc=('国内3社・8銘柄の個人口座の外部送付について2026年12月31日に公式資料を確認。各セルは「送付手数料／通常の最小送付数量」です。銀行への日本円出金や売買手数料とは別です。' if ja else
          'Official terms for external transfers of eight assets from individual accounts at three Japan operators, reviewed December 31, 2026. Each cell shows the transfer fee and ordinary minimum quantity. These are distinct from JPY bank withdrawals and trading fees.')
    headers=('取引所','BTC','ETH','XRP') if ja else ('Operator','BTC','ETH','XRP')
    rows=terms_rows(language,('BTC','ETH','XRP'))
    additional_headers=('取引所','BCH','LTC') if ja else ('Operator','BCH','LTC')
    additional_rows=terms_rows(language,('BCH','LTC'))
    additional_caption='ビットコインキャッシュ・ライトコイン：送付手数料／通常の最小数量' if ja else 'Bitcoin Cash and Litecoin: published withdrawal fee / ordinary minimum'
    additional_note=('bitFlyerで0.001 BCH／0.001 LTCの送付を希望する例では、手数料の希望数量比は20%／100%。GMOの残高全量送付の例外でも外部送付は0.00000546 BCH・0.0000546 LTCを超える必要があります。'
                     if ja else 'For a desired transfer of 0.001 BCH or 0.001 LTC at bitFlyer, the fee-to-desired-quantity ratio is 20% or 100%, respectively. Even the GMO whole-balance minimum exception requires external transfers above 0.00000546 BCH and 0.0000546 LTC.')
    alt_headers=('取引所','SOL','DOT','LINK') if ja else ('Operator','SOL','DOT','LINK')
    alt_rows=terms_rows(language,('SOL','DOT','LINK'))
    alt_caption='ソラナ・ポルカドット・チェーンリンク：送付手数料／通常の最小数量' if ja else 'Solana, Polkadot and Chainlink: fee / ordinary minimum'
    alt_note=('0.01 SOLの例は3社とも手数料無料ですが、通常の最低数量はGMOが0.1 SOL、bitFlyerが0.002 SOL、SBIが0.000000001 SOL。GMOの全残高外部送付でもSOLは0.001 SOL、DOTは0.01 DOTが下限です。'
              if ja else 'For a planned 0.01 SOL, all three publish zero fees, but GMO’s ordinary minimum is 0.1 SOL, bitFlyer’s 0.002 SOL and SBI’s 0.000000001 SOL. Even whole-balance external withdrawals at GMO require at least 0.001 SOL or 0.01 DOT.')
    network_note=('取引所の公表送付手数料とブロックチェーン上の実測平均手数料は別です。' if ja else 'Published exchange withdrawal fees are distinct from observed blockchain network averages.')
    network_link=link('#network-fee-observations','ネットワーク平均手数料の実測比較' if ja else 'Compare observed network fees')
    caption='各回の外部送付：公表手数料／通常の最小数量' if ja else 'Per external transfer: published fee / ordinary minimum amount'
    constraints = ('GMOコインは会員ページ・アプリの料金。API送付は1回220円相当を別途徴収し、残高全量の外部送付には通常最小数量の例外があります（BTCはネットワーク下限あり）。新規宛先は審査完了後24時間の制限があります。'
                   'bitFlyerのBTCは優先確認用追加手数料の設定があり得ます。SBIのETHはEthereumメインネットのみでL2・サイドチェーン非対応です。'
                   if ja else 'GMO Coin figures apply to its member site/app; API transfers cost JPY220 equivalent per request, and sending the entire balance externally can be exempt from the ordinary minimum (BTC network floor applies). New destinations have a 24-hour wait after approval. bitFlyer permits an optional BTC priority fee. SBI ETH supports Ethereum mainnet only, not L2 or sidechains.')
    variable=('CoincheckはBTC・ETHの変動型手数料を公表。掲載区分はBTC 0.0005〜0.016 BTC、ETH 0.005〜0.16 ETH。ネットワーク状況等で適用区分が変わるため、現在の確定手数料としては使えません。XRPと最小送付数量はこの比較では未確認です。'
              if ja else 'Coincheck also publishes variable BTC and ETH fee tiers: 0.0005–0.016 BTC and 0.005–0.16 ETH. Network conditions can change the applicable tier; these are not current exact charges. XRP and minimum quantities are unverified in this comparison.')
    example=('たとえば0.001 BTCを外部へ送る場合、0.0004 BTCの手数料は送付希望量の40%に相当します。無料の業者でも通常最小数量に満たない場合があります。'
             '比率＝手数料÷希望送付数量であり、残高から実際に引かれる総量や着金額の保証ではありません。'
             if ja else 'For example, a fee of 0.0004 BTC is 40% of a planned 0.001 BTC transfer. A free transfer may still fall short of the ordinary minimum. The ratio = fee / desired transfer quantity, not a guarantee of total debit or amount received.')
    warning=('送付可否は本人確認、宛先審査、停止・利用制限、受取側の最低額やネットワーク、XRPの宛先タグ等に依存します。公表条件を比較したもので、送付・取引や銘柄選択を勧めるものではありません。実行前は各社の最新案内と受取先の条件を照合してください。' if ja else
             'Availability depends on identity/destination checks, suspensions, receiver minimums, network compatibility and XRP destination tags. This compares published terms, not a recommendation to transfer, trade or choose a token. Verify current operator and receiver requirements first.')
    sources=' · '.join(link(url,label) for url,label in ((gmo,'GMOコイン 公式入出金' if ja else 'GMO official transfer terms'),(flyer,'bitFlyer 公式手数料' if ja else 'bitFlyer official fees'),(sbi,'SBI VC 公式サービス概要' if ja else 'SBI VC official service terms'),(check,'Coincheck 公式手数料' if ja else 'Coincheck official fees')))
    closure=link('https://www.bitpoint.co.jp/news/info/info-2026111901/','BITPOINTサービス終了の公式通知' if ja else 'Official BITPOINT closure notice')
    retired=('BITPOINTは2026年12月23日13時にサービスが終了したため、現在の比較には含めません。' if ja else 'BITPOINT ended its service at 13:00 JST on December 23, 2026; it is excluded from the current comparison.')
    return f'<section id="crypto-transfer-fees"><h2>{escape(title)}</h2><p>{escape(desc)}</p>'+table(headers,rows,caption)+table(additional_headers,additional_rows,additional_caption)+table(alt_headers,alt_rows,alt_caption)+''.join(f'<p>{escape(x)}</p>' for x in (constraints,variable,example,additional_note,alt_note,warning))+f'<p>{escape(network_note)} {network_link}</p><p>{escape(retired)} {closure}</p><p>{sources}</p></section>'



def transfer_availability_check(language):
    """Official account and destination restrictions, not a route around them."""
    ja = language == 'ja'
    title = '仮想通貨を送金できない・反映されない理由：国内4社の確認条件' if ja else 'Why a crypto transfer may be unavailable or delayed: four Japanese operators'
    intro = ('送金手数料が無料でも、送付できるとは限りません。2026年12月30日に公式案内を確認。取引所側の送付条件とチェーン上の処理・受取側での反映を分けて確認します。'
             if ja else 'A zero transfer fee does not establish availability. Official operator guidance reviewed December 30, 2026; distinguish exchange-level approval, network settlement and receiver-side credit.')
    examples = (
        ('GMOコイン' if ja else 'GMO Coin',
         '新規宛先の審査完了通知後24時間は送付不可。ペイジー入金相当の暗号資産は7日間送付制限。' if ja else 'New destinations are restricted for 24 hours after approval notification; assets equivalent to a Pay-easy deposit are subject to a seven-day transfer hold.',
         'https://coin.z.com/jp/corp/guide/deposit-withdrawal/'),
        ('bitFlyer',
         '外部業者は事前審査済みの送付先一覧に限定。宛先の分類AではBTC・ETHは送付対象、XRP・SOLは対象外。分類Bではいずれも送付対象。本人確認から90日未満の個人には円入金後48時間の一部制限もある。' if ja else 'External operators must be on its approved list. BTC and ETH are listed for destination group A, but XRP and SOL are not; all four are listed for group B. Individuals verified less than 90 days ago can also have a partial 48-hour restriction following a JPY deposit.',
         'https://bitflyer.com/ja-jp/faq/send_bitcoin'),
        ('SBI VCトレード' if ja else 'SBI VC Trade',
         '出庫アドレス登録時に送付人・受取人等の必要情報を提出。対象ネットワークや入出庫条件を各銘柄の案内と照合。' if ja else 'Address registration requires the relevant sender and receiver information; check the supported network and deposit/withdrawal terms for the particular asset.',
         'https://www.sbivc.co.jp/services/transfer'),
        ('Coincheck',
         '宛先登録時のサービス名一覧にない外部業者への送金は不可。通知や安全確認中は処理が進まない場合があり、数日を要することもある。' if ja else 'External providers absent from the destination service list are not eligible. Pending notifications or safety reviews can delay processing, sometimes for several days.',
         'https://faq.coincheck.com/answer/685d3eaa9a7733bf8d59dee0'),
    )
    headers = ('国内業者','確認する条件') if ja else ('Operator','Condition to check')
    check = ('まだ送付申請前なら、希望したネットワーク、宛先タグ（XRP）やメモ（XLM）、宛先一覧、最小数量、入金・本人確認後の制限を確認。申請済みで未反映なら、送付元の処理状況、TxIDの有無、受取側の入金条件を照合し、重複送付はせず公式サポートへ。'
             if ja else 'Before requesting a transfer, verify the network, XRP destination tag or XLM memo, permitted destination list, minimum amount and account/funding restrictions. If a request is already pending, check sender status, transaction ID availability and receiver deposit terms; avoid duplicate transfers and consult official support.')
    finish = ('各社の審査・制限を回避する方法ではありません。A/BはbitFlyer独自の分類で、当該宛先が現在どの分類かは送付先一覧で確認してください。記載は送付を保証しません。' if ja else 'This does not advise circumventing restrictions. Group A/B is specific to bitFlyer; confirm the destination’s current classification in its list. These conditions do not guarantee transfer availability.')
    sources = ' · '.join(link(url, provider + (' 公式案内' if ja else ' official guidance')) for provider, _, url in examples)
    cc = 'https://faq.coincheck.com/answer/696f0722ac700fe5e2dcc5b3'
    sources += ' · ' + link(cc, 'Coincheck 送付先一覧の制限' if ja else 'Coincheck destination list restrictions')
    login_change = ('GMOコインは2027年1月23日以降、利用者ごとにパスキー認証の必須化を開始予定。対象日が来ると未設定の場合は取引・円の入出金・暗号資産送付等が利用できなくなります。対象日は登録メールへ1週間前までに通知予定。改定約款への同意受付は開始済みで、1月23日以降は未同意の間も取引・円出金・送付が制限されます。公式サイトの設定案内で確認してください。' if ja else
                    'From January 23, 2027, GMO Coin plans to roll out mandatory passkeys account by account. Once the account’s date arrives, trading, JPY funding and withdrawals, and crypto transfers will be unavailable without passkey setup. It plans to email the date at least one week beforehand. Acceptance of revised terms is already open; from January 23, users who have not accepted them will also face restrictions on trading, JPY withdrawals and crypto transfers. Check the official setup guidance.')
    login_notice=link('https://coin.z.com/jp/news/2026/12/16886/', '12月18日の公式案内' if ja else 'Official December 18 announcement')
    setup=link('https://coin.z.com/jp/corp/about/security/passkey/', 'パスキー設定案内' if ja else 'Passkey setup guidance')
    return f'<section id="transfer-availability"><h2>{escape(title)}</h2><p>{escape(intro)}</p>' + table(headers, [(p,c) for p,c,_ in examples], '送付制限・確認時間の例' if ja else 'Examples of transfer eligibility and review delays') + f'<p id="gmo-passkey-change">{escape(login_change)} {login_notice} · {setup}</p><p>{escape(check)}</p><p>{escape(finish)}</p><p>{sources}</p></section>'



def xrp_destination_tag_check(language):
    """Separate validated ledger settlement from credit to an exchange customer."""
    ja = language == 'ja'
    title = 'XRP宛先タグとは？ 忘れた・間違えた場合の国内4社比較' if ja else 'XRP destination tags: missing or incorrect tags at four Japanese exchanges'
    intro = ('XRP Ledgerでは取引所が1つのアドレスを複数顧客で共有する場合があります。宛先タグ（Destination Tag）は取引所内の入金先を識別する番号です。タグを要求する設定のアドレスでは、タグなしの送付自体が台帳で拒否されます。一方、指定したタグの内容が正しい顧客を示すかは取引所側の処理であり、台帳で承認されたことだけでは残高への反映を保証しません。'
             if ja else 'XRP Ledger exchanges may use one address for multiple customers. A destination tag identifies which customer should be credited. An address configured to require a tag rejects an untagged payment on the ledger. The receiver’s own accounting determines whether a supplied tag corresponds to the correct customer; ledger validation alone does not establish exchange credit.')
    venues = (
        ('GMOコイン' if ja else 'GMO Coin', 'タグなし・誤ったタグでは預入の確認ができないと案内。' if ja else 'Its deposit guidance states it cannot confirm deposits with a missing or incorrect tag.', 'https://support.coin.z.com/hc/ja/articles/115012950248'),
        ('bitFlyer', 'タグの省略は口座に反映されないと案内。誤ったタグでも反映されない。' if ja else 'Its FAQ says a missing tag will not be credited; the deposit FAQ also warns about an incorrect tag.', 'https://bitflyer.com/ja-jp/faq/5-7'),
        ('SBI VCトレード' if ja else 'SBI VC Trade', '入庫先のアドレスと宛先タグを指定。アドレス・タグの誤りは対応不可と案内。' if ja else 'Specify the deposit address and destination tag; its FAQ states it cannot handle incorrect addresses or tags.', 'https://www.sbivc.co.jp/faqs/content/k90-e805d7c6'),
        ('Coincheck', 'タグの未入力・誤入力では残高反映や返還ができないと明示。' if ja else 'Its receiving guidance explicitly states that credit or return is not possible for an omitted or incorrect tag.', 'https://faq.coincheck.com/answer/685bcc1ed6e3ed45acbe6324'),
    )
    steps = ('まだ送付していない場合は、受取先の公式入金画面に表示されたアドレス・タグ・ネットワークを確認し、不明なら操作を止める。送付済みの場合は送付元履歴の状態とTxIDを保存し、送付元・受取先の正規窓口へ状況を確認してください。重複送付や、資金を取り戻すと称する第三者への追加送金は行わない。回収可能性を保証するものではありません。'
             if ja else 'Before sending, compare the address, tag and network shown by the receiver’s official deposit screen; stop if unclear. For an already-submitted payment, retain the sender’s transaction status and transaction ID and consult the official support channels of both operators. Do not make a duplicate transfer or pay a third party claiming to recover the funds. Recovery is not guaranteed.')
    note = ('2026年12月30日に4社の公式案内を確認。受取側の案内の比較であり、入金の推奨・送付処理の代行ではありません。' if ja else 'Official receiver guidance reviewed December 30, 2026. This compares published deposit rules rather than recommending a transfer.')
    headers = ('受取側の取引所','公式案内で確認できる扱い') if ja else ('Receiving operator','What its official guidance states')
    sources = ' · '.join([link('https://xrpl.org/docs/concepts/transactions/source-and-destination-tags','XRP Ledger 公式技術資料' if ja else 'XRP Ledger technical documentation')] +
                        [link(u, name + (' 公式FAQ' if ja else ' official FAQ')) for name, _, u in venues])
    return f'<section id="xrp-destination-tag"><h2>{escape(title)}</h2><p>{escape(intro)}</p>' + table(headers, [(name, summary) for name, summary, _ in venues], 'XRPの受取側の扱い' if ja else 'Receiver-side destination tag rules') + f'<p>{escape(steps)}</p><p>{escape(note)}</p><p>{sources}</p></section>'



MINIMUM_SPOT_QUANTITIES = (
    ("GMOコイン", "GMO Coin", ("0.00001", "0.001", "1")),
    ("SBI VCトレード", "SBI VC Trade", ("0.00000001", "0.00001", "1")),
    ("bitFlyer Lightning", "bitFlyer Lightning", ("0.001", "0.01", "0.1")),
)
MINIMUM_SPOT_ASSETS = ("BTC", "ETH", "XRP")


def observed_minimum_order_values(language, market):
    """Same indicative reference per asset, never a domestic executable quote."""
    ja = language == "ja"
    observations = {symbol: reference_price_observation(market, symbol) for symbol in MINIMUM_SPOT_ASSETS}
    count = sum(row is not None for row in observations.values())
    if not count:
        return ""
    def fmt(value):
        return "¥" + format(Decimal(format(value, ".4g")), ",f")
    rows = []
    for jp, en, quantities in MINIMUM_SPOT_QUANTITIES:
        values = []
        for symbol, quantity in zip(MINIMUM_SPOT_ASSETS, quantities):
            data = observations[symbol]
            if data is None:
                values.append("未確認" if ja else "Unavailable")
            else:
                values.append(quantity + " " + symbol + " ≈ " + fmt(data["yen"] * Decimal(quantity)))
        rows.append((jp if ja else en, *values))
    heading = "最小注文数量を日本円に換算（保存参考価格）" if ja else "Minimum spot sizes converted to JPY (saved indicative values)"
    summary = (f"3銘柄中{count}銘柄について、各社の最小注文数量 × 同じ銘柄の保存参考円価格を計算しました。"
               "金額の大小は数量の差を示すもので、購入できる最低金額ではありません。" if ja else
               f"Computed for {count} of three assets: published minimum quantity × the same saved indicative JPY price per asset across venues. "
               "The amounts illustrate quantity differences, not the minimum executable cost.")
    note = ("海外複数市場のUSD価格をECB公表為替で換算した保存値。現在の価格、国内円建て板の気配値、購入可能額ではありません。"
            "価格・必要余力・手数料・刻み・端数処理・その他注文条件により実際の結果は異なります。1円未満も数量換算の算術値として表示します。" if ja else
            "Saved multi-venue USD observations converted at the published ECB reference rate. Not current prices, domestic order-book quotes or executable amounts. "
            "Actual orders depend on quotes, available funds, fees, increments, rounding and other requirements. Sub-yen amounts are arithmetic values only.")
    evidence = []
    for symbol, data in observations.items():
        if data is not None:
            target = local(language, "/assets/" + symbol.lower() + "/#asset-price-reference")
            evidence.append(f'<li>{link(target,symbol)}: 1 {symbol} ≈ {fmt(data["yen"])} · {timestamp(data["observed"],language)} · ECB {escape(data["fx_day"])}</li>')
    return (f'<section id="observed-minimum-order-values" data-observed-assets="{count}"><h2>{heading}</h2><p>{summary}</p>'
            + table(("現物板" if ja else "Spot order book", *MINIMUM_SPOT_ASSETS), rows,
                    "数量 × 保存参考円換算（数量条件は2026年12月27日確認）" if ja else "Quantity × saved indicative price (quantity rules checked December 27, 2026)")
            + f'<ul>{"".join(evidence)}</ul><p>{note}</p><p>{link(SPECTRUM_LIVE,"CoinSpectrum · CC BY 4.0")} · {link(ECB_FX,"ECB")}</p></section>')


JPY_WITHDRAWAL_FEES = (
    ("GMOコイン（通常）", "GMO Coin (standard)", 0, 0),
    ("SBI VCトレード", "SBI VC Trade", 0, 0),
    ("bitFlyer（三井住友銀行）", "bitFlyer (SMBC)", 220, 440),
    ("bitFlyer（他行）", "bitFlyer (other banks)", 550, 770),
    ("Coincheck", "Coincheck", 407, 407),
)


def jpy_withdrawal_comparison(language, listing_available=True):
    """Dated official fees, not a promise of withdrawal eligibility or arrival."""
    ja = language == "ja"
    def cost(fee, amount):
        percent = format(Decimal(fee)*100/Decimal(amount), "f")
        return f"¥{fee:,} ({percent}%)"
    rows = [(jp if ja else en, cost(fee_10k, 10000), cost(fee_100k, 100000))
            for jp, en, fee_10k, fee_100k in JPY_WITHDRAWAL_FEES]
    heading = "仮想通貨取引所から日本円を出金する手数料：国内4社比較" if ja else "JPY bank withdrawal fees at four Japanese crypto exchanges"
    summary = ("2026年12月29日に4社の公式案内を照合。暗号資産を売った後の日本円残高を銀行へ1回出金する場合の公表手数料と、申請額に対する手数料の割合です。"
               "1万円の例では0～550円、10万円では0～770円。暗号資産の外部送付・売買の手数料とは別です。" if ja else
               "Official terms checked December 29, 2026. Compare published fees for a single bank withdrawal of JPY already held in an exchange account, with each fee as a percentage of the requested amount. "
               "Examples range from ¥0–550 at ¥10,000 and ¥0–770 at ¥100,000. Excludes trading costs and crypto transfers.")
    constraints = ("GMOコインの通常出金は1回1万円以上（全残高出金は例外）。大口出金は別条件で400円。SBI VCは1,000円以上、1日1回、処理目安は3銀行営業日後。"
                   "bitFlyerは3万円を境に料金が変わり、出金先が三井住友銀行か他行かでも異なります。Coincheckは残高が手数料未満の場合は出金手続きできません。" if ja else
                   "GMO Coin’s regular minimum is ¥10,000, with an exception for full-balance withdrawals; large withdrawals have separate terms and a ¥400 fee. "
                   "SBI VC has a ¥1,000 minimum, one request per day, and an indicated three banking-business-day processing time. "
                   "bitFlyer fees change at ¥30,000 and by the receiving bank. Coincheck cannot process a withdrawal if the JPY balance is below its fee.")
    note = ("割合＝公表手数料÷申請額。実際の着金額、必要残高、受付・処理時刻は各社の条件によって異なります。"
            "本人確認・銀行口座登録・資産移動制限・メンテナンスなども確認対象です。購入・送金・出金を勧めるものではありません。" if ja else
            "Percentage = posted fee ÷ requested amount. Actual bank receipt, required balance and processing depend on venue terms, verification, registered bank account, movement restrictions and maintenance. No purchase, transfer or withdrawal recommendation.")
    refs = ((("https://coin.z.com/jp/corp/guide/fees/","GMO手数料","GMO fees"),
             ("https://coin.z.com/jp/corp/guide/deposit-withdrawal/","GMO出金条件","GMO withdrawal terms"),
             ("https://www.sbivc.co.jp/services/service-overview","SBI VC 出金条件","SBI VC withdrawal terms"),
             ("https://bitflyer.com/ja-jp/s/commission","bitFlyer手数料","bitFlyer fees"),
             ("https://coincheck.com/ja/info/fee","Coincheck手数料","Coincheck fees"),
             ("https://faq.coincheck.com/answer/685d3eaab25950057fe11946/","Coincheck出金条件","Coincheck withdrawal terms")))
    sources = " · ".join(link(url, jp if ja else en) for url, jp, en in refs)
    holiday = (f'<p>{link(local(language,"/japan-crypto-listings/#year-end-withdrawals-2026"),"2026–27年末年始の出金日程8社比較" if ja else "2026–27 year-end schedules at eight venues")}</p>' if listing_available else "")
    return (f'<section id="jpy-bank-withdrawal-fees"><h2>{heading}</h2><p>{summary}</p>'
            + table(("業者・条件" if ja else "Venue / condition", "¥10,000", "¥100,000"),rows,
                    "公表手数料と申請額に対する割合" if ja else "Published fee and share of the requested amount")
            + f'<p>{constraints}</p><p>{note}</p><p>{sources}</p>{holiday}</section>')


def minimum_order_comparison(language):
    """Dated rules for selected JPY spot order books; not live execution."""
    ja=language=='ja'
    gmo=link('https://coin.z.com/jp/corp/product/info/exchange/','GMOコイン現物ルール' if ja else 'GMO spot rules')
    sbi=link('https://www.sbivc.co.jp/services/service-overview','SBI VCトレード現物取引所' if ja else 'SBI VC spot rules')
    flyer=link('https://bitflyer.com/ja-jp/faq/4-27','bitFlyer Lightning注文数量' if ja else 'bitFlyer Lightning order sizes')
    dealer=link('https://faq.coincheck.com/answer/6886c19819ba80a66bfdc917/','Coincheck販売所' if ja else 'Coincheck dealer')
    rows=tuple((jp if ja else en, *(q + " " + symbol for q, symbol in zip(quantities, MINIMUM_SPOT_ASSETS)))
               for jp, en, quantities in MINIMUM_SPOT_QUANTITIES)
    heading='仮想通貨はいくらから？国内現物3社の最小注文数量' if ja else 'How small can a crypto order be? Minimum spot order sizes at three Japanese exchanges'
    intro=('2026年12月27日、円建て現物板の公式ルールを確認したBTC・ETH・XRPの最小注文数量を比較します。'
           '単価が高い銘柄でも、1枚を買う必要はありません。' if ja else
           'Official JPY spot-book rules checked December 27, 2026. Compare published minimum quantities for BTC, ETH and XRP. An order does not necessarily require an entire coin.')
    example=('仮にBTCが1枚800万円なら、GMOの0.00001 BTCは80円相当、bitFlyer Lightningの0.001 BTCは8,000円相当です。'
             'これは同じ架空価格を数量に掛けた計算例。実際の購入には各社の約定条件・価格・手数料・必要余力・端数処理があるため、表示された数量から購入可能金額を保証できません。'
             'SBI VCの0.00000001 BTCも数量ルールであって、1円未満の注文が実際に成立することを示しません。'
             'また、GMOのETHの最小注文数量は0.001 ETHですが、注文数量の刻みは0.0001 ETHであり、刻みと最小数量は異なります。' if ja else
             'At a hypothetical ¥8,000,000 per BTC, GMO’s 0.00001 BTC is worth ¥80, while bitFlyer Lightning’s 0.001 BTC is worth ¥8,000. '
             'These are same-price arithmetic illustrations, not guaranteed executable amounts. Check order requirements, live price, fees, funds and rounding. '
             'SBI VC’s 0.00000001 BTC is a quantity rule, not a promise that a sub-yen order will execute. '
             'GMO’s 0.001 ETH minimum differs from its 0.0001 ETH order increment.')
    extra=(f'{dealer}の円建て最低注文額は500円相当ですが、販売所の提示価格で売買する別方式です。板取引の最小数量と混同せず、各サービスの最新条件を確認してください。' if ja else
           f'{dealer} has a ¥500 equivalent minimum for JPY orders, but this is a dealer quote, not the spot-book minimum. Check the latest conditions for each service.')
    labels=('業者（現物板）','BTC/JPY','ETH/JPY','XRP/JPY') if ja else ('Spot order book','BTC/JPY','ETH/JPY','XRP/JPY')
    caption='公式の最小注文数量（2026年12月27日確認・選定3社）' if ja else 'Published minimum quantities (three selected operators, checked December 27, 2026)'
    return (f'<section id="minimum-spot-order"><h2>{heading}</h2><p>{intro}</p>'+table(labels,rows,caption)
            +f'<p>{example}</p><p>{extra}</p><p>{gmo} · {sbi} · {flyer}</p></section>')


def annual_trade_records(language):
    """Official record retrieval instructions, not tax calculations or filing advice."""
    ja = language == 'ja'
    # Do not infer the 2026 delivery date from a previous year's notice.
    rows = (
        ('GMOコイン', '通常は翌年1月中旬以降。2026年分の具体日は未確認。',
         'ブラウザ会員ページの明細 → 帳票（PDF）。受信日2026年12月31日を含めて検索。アプリ不可。',
         'GMO Coin', 'Usually mid-January or later; exact 2026 date unconfirmed.',
         'Member website: statements → documents (PDF). Include Dec 31, 2026 in the date filter. App not supported.'),
        ('bitFlyer', '2026年分の具体日は未確認。',
         'Webのお取引レポートからPDF。アプリのアカウント履歴からWebへ移動。',
         'bitFlyer', 'Exact 2026 date unconfirmed.',
         'Download a PDF from the web transaction reports; the app account-history menu opens the website.'),
        ('Coincheck', '現物の年間取引報告書は発行なし。確定した12月分は1月に取得。',
         'PCブラウザの取引履歴からCSV。スマホアプリ・スマホブラウザは不可。',
         'Coincheck', 'No annual report for spot trades. Final December records are available in January.',
         'Download transaction-history CSV in a desktop browser; mobile apps and browsers are unsupported.'),
        ('bitbank', '通常は翌年1月中旬ごろ。2026年分の具体日は未確認。',
         'ログイン後の資産画面からダウンロード。PC推奨。',
         'bitbank', 'Normally around mid-January; exact 2026 date unconfirmed.',
         'Download from the asset screen after signing in; PC recommended.'),
        ('SBI VCトレード', '2026年分の具体日は未確認（2025年分は2026年1月19日交付）。',
         'Webまたはアプリの年間損益報告書。損益計算用データはWeb版で取得。',
         'SBI VC Trade', 'Exact 2026 date unconfirmed; the 2025 report was issued Jan 19, 2026.',
         'Annual P&L report in the app or web interface; download calculation data in web modes.'),
        ('旧BITPOINT', '旧BITPOINT取引の2026年分は2027年1月上旬以降の予定。',
         '旧アプリ・Webは2026年12月23日終了。VCTRADEのPC用トレーダーモードで口座移管帳票を確認。',
         'Former BITPOINT', 'Annual records for 2026 BITPOINT trades scheduled for early January 2027 or later.',
         'Old app and web service ended Dec 23, 2026. Check migrated-account documents in the VCTRADE desktop trader mode.'),
        ('楽天ウォレット', '2027年1月上旬めど（12月18日発表）。年次PDF・確定申告用CSV。交付完了は未確認。',
         'Webマイページの現物取引 → PDF閲覧・CSV作成 → 年次または確定申告用CSV。新アプリは取引報告書から期間を指定。',
         'Rakuten Wallet', 'Target: early January 2027 (announced Dec 18). Annual PDF and tax-record CSV; issuance unconfirmed.',
         'Web My Page: spot trading → PDF/CSV documents → annual or tax-record CSV. In the new app, select the period under transaction reports.'),
        ('Zaif', '2027年1月中旬〜下旬予定（12月29日発表）。交付開始は未確認。',
         'ログイン後、各種サービス → 年間取引報告書 → 2026年のZIPを保存。通常はPDF。',
         'Zaif', 'Scheduled for mid-to-late January 2027 (announced Dec 29); availability unconfirmed.',
         'After signing in, open services → annual transaction report → save the 2026 ZIP, normally containing a PDF.'),
        ('旧LINE BITMAX', 'サービスは2026年6月1日に終了。公式案内では2026年分の年次・4〜6月四半期報告書を同年6月中に送付済み。',
         'LINEに登録したメールを確認（PDF・取引履歴CSV）。2025年末までの解約者は送付対象外。見つからない場合は公式問い合わせフォームへ。',
         'Former LINE BITMAX', 'Service closed June 1, 2026. Official guidance says the 2026 annual and April–June quarterly records were emailed during June 2026.',
         'Check the email address registered with LINE for the PDF and transaction-history CSV. Customers who closed by the end of 2025 were excluded; use the official support form if missing.'),
        ('OKJ', '通常は翌年1月中旬〜下旬ごろ。2026年分の具体日は未確認。',
         'ログイン後、資産管理ページから年次PDF。年次集計の締めは12月31日16時。',
         'OKJ', 'Normally mid-to-late January; exact 2026 date unconfirmed.',
         'After signing in, open asset management for the annual PDF. The annual reporting cut-off is 4 p.m. on Dec 31.'),
        ('BitTrade', '2026年分の年次報告書の交付日は未確認。2023年分は2024年1月25日からCSV提供予定との公式告知実績あり。',
         '現行の明細CSV案内：PCでログイン → マイページ → 取引明細書 → 種類・期間を指定して取得。約定・入出金・貸暗号資産の記録を分けて確認。',
         'BitTrade', 'Exact 2026 annual report date unconfirmed. For 2023, the operator announced a CSV release planned for Jan 25, 2024.',
         'Current history CSV instructions: sign in on desktop → My Page → transaction statements → choose the type and period. Check executions, transfers and lending records separately.'),
        ('BTCBOX', '2026年分の具体日は未確認。公式ヘルプに年次報告書の取得手順あり。',
         'PC版でログイン → 財産センター → 報告書 → 年間取引報告書。明細が必要なら財産センターの取引履歴も確認。',
         'BTCBOX', 'Exact 2026 report date unconfirmed. Official help describes annual report retrieval.',
         'Desktop: sign in → Asset Center → reports → annual transaction report. For individual records, also check transaction history in the Asset Center.'),
        ('Binance Japan', '2026年分の自動年次交付は未確認。任意期間の取引履歴明細書を作成可能。',
         'Webの資産履歴から履歴を出力。アプリの資産→履歴からも作成可。6か月超は任意期間を指定し、現物・入出金・運用の記録を確認。Webのダウンロードリンクは7日間。',
         'Binance Japan', 'Automatic delivery of a 2026 annual report is unconfirmed; custom-period transaction records can be generated.',
         'Export asset history on the web or use Assets → History in the app. Select a custom period beyond six months; check spot, transfers and earn records. Web download links last seven days.'),
        ('メルカリ（メルコイン）', '前月分の月次CSV完成時にメール通知。取引なし月も交付。2026年分の年次一括交付は未確認。',
         'アプリのおさいふ→ビットコイン等→設定→取引報告書から対象月のCSVを保存。iPhoneはファイルに保存。退会後も過去報告書は公式窓口に確認。連携Coincheck口座分も取得可能。',
         'Mercari (Mercoin)', 'Email notification when the prior month CSV is ready, even for months without trades. A consolidated annual 2026 report is unconfirmed.',
         'In the app, open Wallet → crypto section → settings → transaction reports; save each month CSV. On iPhone, save to Files. Ask official support for older reports after closure. Linked Coincheck account reports are also available.'),
    )
    selected = [row[:3] if ja else row[3:] for row in rows]
    heading = ('交付予定・取得方法と公式確認先' if ja else 'Delivery schedules, download steps and official sources')
    intro = ('2027年1月3日更新。楽天ウォレットは1月上旬、Zaifは1月中旬〜下旬が提供予定。'
             '旧BITPOINTの2026年分はSBI VCトレードで1月上旬以降の予定です。この3件はいずれも予定で、交付完了の確認ではありません。'
             'Coincheckの現物取引は年次報告書ではなくCSVを取得します。旧LINE BITMAXは終了済みで、公式案内では2026年6月中に送付されています。'
             if ja else 'Updated January 3, 2027. Rakuten Wallet targets early January; Zaif schedules mid-to-late January. '
             'Former BITPOINT records for 2026 are scheduled for early January or later at SBI VC Trade. '
             'These are three announced plans, not verified releases. Coincheck spot traders need transaction CSV instead of an annual report. Former LINE BITMAX reports were emailed in June 2026 according to its closure FAQ.')
    note = ('Coincheckでは貸暗号資産口座のステーキング報酬受取履歴は標準CSVの対象外です。報酬履歴を別途確認してください。'
            'メルカリと連携Coincheck口座の履歴は口座・取引IDを確認し、同じ取引の二重計上を避けてください。'
            '楽天ウォレットのアプリにある確定申告情報（概算）は報告書の代用にはなりません。'
            'Zaifでは日本円の入出金は年間取引報告書の対象外なので、必要なら別の入出金履歴を取得します。'
            'GMOコインは現物売買損益を直接表示せず、一部の貸暗号資産手数料や日本円で受け取ったキャンペーン等も対象外と公式ヘルプで説明しています。該当する場合は個別履歴も確認してください。'
            if ja else 'Coincheck’s standard CSV excludes staking rewards credited to its lending account; check the reward history separately. '
            'Check account identity and transaction IDs in Mercari and linked Coincheck records to avoid counting the same trade twice. '
            'Rakuten Wallet’s in-app estimated tax information is not a substitute for the report. '
            'Zaif excludes JPY deposits and withdrawals from its annual report; obtain the separate funding history if needed. '
            'GMO Coin’s help explains that spot trading P&L is not shown directly and some lending fees and JPY campaign credits are excluded. Check separate records if relevant.')
    refs = (
        (('https://support.coin.z.com/hc/ja/articles/360011968494','公式取得手順','Official instructions'),
         ('https://support.coin.z.com/hc/ja/articles/28005560837145','集計項目・対象外','Coverage and exclusions')),
        (('https://bitflyer.com/ja-jp/faq/9-29','公式取得手順','Official instructions'),),
        (('https://faq.coincheck.com/answer/687eeb5de236345854cccb12/','現物報告書の案内','Spot report policy'),
         ('https://faq.coincheck.com/answer/6886c1998ba5d4dd821f7452','CSV取得手順','CSV instructions')),
        (('https://support.bitbank.cc/hc/ja/articles/360016077973','公式取得手順','Official instructions'),
         ('https://support.bitbank.cc/hc/ja/articles/360016527753','PC推奨','PC recommendation')),
        (('https://www.sbivc.co.jp/faqs/content/e6vz-8vae19','公式取得手順','Official instructions'),
         ('https://www.sbivc.co.jp/faqs/content/x137u9ikrau9','2025年実績','2025 issuance')),
        (('https://www.sbivc.co.jp/newsview/y-lpmkm6e','口座移管の告知（12/22）','Migration notice (Dec 22)'),),
        (('https://www.rakuten-wallet.co.jp/news/2026/121801/','交付予定・取得手順（12/18）','Schedule and retrieval (Dec 18)'),),
        (('https://corp.zaif.jp/info/20261229-1','交付予定（12/29）','Schedule (Dec 29)'),
         ('https://support.zaif.jp/hc/ja/articles/360017634874','取得手順・対象外項目','Retrieval and exclusions')),
        (('https://help2.line.me/BitMax/?contentId=200000926&lang=ja','終了後の年次報告書・問い合わせ公式案内','Closure report and support FAQ'),),
        (('https://support.okj.com/hc/ja/articles/59000199559321','年次報告書の公式案内','Annual report FAQ'),
         ('https://support.okj.com/hc/ja/articles/59000177407257','日次取引報告書','Daily report FAQ')),
        (('https://support.bittrade.co.jp/hc/ja/articles/360025740933','公式CSV取得手順','Official history CSV instructions'),
         ('https://support.bittrade.co.jp/hc/ja/articles/27661416783001','2023年分の公表実績','2023 report announcement')),
        (('https://support.btcbox.co.jp/hc/ja/articles/360000308401','年間報告書の取得手順','Annual report retrieval'),
         ('https://support.btcbox.co.jp/hc/ja/articles/360004338134','取引履歴の公式案内','Transaction-history instructions')),
        (('https://www.binance.com/ja/support/faq/detail/990afa0a0a9341f78e7a9298a9575163','公式Web・アプリ取得手順','Official web and app record retrieval'),),
        (('https://help.jp.mercari.com/guide/articles/1369/','公式月次CSV取得手順','Official monthly CSV instructions'),),
    )
    columns = ('サービス','交付時期・確認状況','取得方法・公式情報') if ja else ('Service','Delivery guidance','Retrieval and official sources')
    headers = ''.join(f'<th scope="col">{escape(label)}</th>' for label in columns)
    cells = []
    for (name, timing, instructions), sources in zip(selected, refs, strict=True):
        official = ' · '.join(link(url, jp if ja else en) for url,jp,en in sources)
        cells.append(f'<tr><th scope="row">{escape(name)}</th><td>{escape(timing)}</td>'
                     f'<td>{escape(instructions)}<br>{official}</td></tr>')
    comparison = (f'<table class="search-report-table"><caption>{escape(heading)}</caption>'
                  f'<thead><tr>{headers}</tr></thead><tbody>{"".join(cells)}</tbody></table>')
    phone = ('スマホ：楽天ウォレット・SBI VCはアプリから報告書を確認できます。bitFlyerはアプリからWebへ。'
             'GMOコインはアプリではなく会員Web。CoincheckのCSVと旧BITPOINTの移管帳票はPC用です。bitbankもPC推奨。BitTradeの明細CSV・BTCBOXの年間報告書の公式手順はPC版です。'
             'Binance JapanはWeb・アプリで履歴作成可。メルカリはアプリで月次CSVを保存できます。Zaif・OKJの年次書面について、スマホでの動作可否はここでは未確認です。'
             if ja else 'On a phone: Rakuten Wallet and SBI VC report menus support the app; bitFlyer opens the website from its app. '
             'GMO Coin uses its member website rather than the app. Coincheck CSV and former BITPOINT migrated records require a PC; bitbank recommends one. The official BitTrade history CSV and BTCBOX annual-report steps are for desktop. '
             'Binance Japan supports web and app record generation. Mercari monthly CSV can be saved in the app. Mobile availability of Zaif and OKJ annual documents is unconfirmed here.')
    cutoff = ('年末の時刻：Zaifの2026年分は12月31日23時59分59秒まで、OKJの年次集計は同日16時まで。'
              'OKJで締め時刻付近の明細を探す場合、日次報告書も確認できます。これは書類の集計範囲の違いであり、税務上の計上時期の判定ではありません。'
              if ja else 'Year-end cut-off: Zaif’s 2026 report ends on Dec 31 at 23:59:59; OKJ’s annual report closes at 16:00 that day. '
              'For details around OKJ’s cut-off, its daily report is also available. This compares document coverage, not tax recognition dates.')
    nta = link('https://www.nta.go.jp/publication/pamph/shotoku/kakuteishinkokukankei/kasoutuka/',
               '国税庁：令和8年12月版の資料・計算書' if ja else 'NTA: December 2026 guidance and worksheets')
    return (f'<section id="annual-trade-records"><p class="research-answer">{escape(intro)}</p>'
            f'<h2>{escape(heading)}</h2>{comparison}'
            f'<h2>{"スマホとPCの違い" if ja else "Phone versus desktop"}</h2><p>{escape(phone)}</p>'
            f'<h2>{"年末の取引時刻・報告書に載らない履歴" if ja else "Year-end times and records excluded from reports"}</h2>'
            f'<p>{escape(cutoff)}</p><p>{escape(note)}</p><p>{nta}</p></section>')


def annual_records_teaser(language):
    # Keep all old fragment links functional, without duplicating the table.
    ja = language == 'ja'
    label = ('2026年分の年間取引報告書・履歴の取得方法' if ja else '2026 annual transaction records')
    teaser = ('国内12社・旧BITPOINT・旧LINE BITMAXの発表済み日程・送付状況、ダウンロード方法、スマホ対応の比較を専用ページにまとめました。'
              if ja else 'Compare announced schedules, retrieval steps and mobile access at twelve current exchanges, former BITPOINT and former LINE BITMAX.')
    return (f'<section id="annual-trade-records"><h2>{escape(label)}</h2><p>{escape(teaser)} '
            f'{link(ANNUAL_RECORD_PATHS[language],"14サービスの公式情報比較を見る" if ja else "Compare official information for fourteen services")}</p></section>')

def stablecoin_transfers(language):
    ja = language == 'ja'
    title = ('USDC・RLUSD・JPYSCの違い｜国内送金と対応チェーン' if ja else
             'USDC vs RLUSD vs JPYSC: sending stablecoins in Japan')
    intro = ('2027年1月3日（日本時間）確認。SBI VCトレードの公表情報を比較します。'
             'JPYSCの外部入出庫は1月6日16時頃の開始予定で、現時点では口座内での利用に限られます。' if ja else
             'Checked Jan 3, 2027 JST, using SBI VC Trade’s published service information. '
             'External JPYSC transfers are scheduled for about 4 p.m. JST on Jan 6; currently it is limited to the operator’s account service.')
    rows = (
        ('USDC', '米ドル／Circle', 'Ethereumのみ', '出庫1回100万円相当まで'),
        ('RLUSD', '米ドル／Standard Custody & Trust Company', 'Ethereumのみ（XRPL未対応）', '出庫1回100万円相当まで'),
        ('JPYSC', '日本円／SBI新生信託銀行', '現在は入出庫不可。1月6日からEthereum予定', '開始後は100万円制限なし。1回最大999,999,999 JPYSC'),
    ) if ja else (
        ('USDC', 'USD / Circle', 'Ethereum only', 'JPY 1 million equivalent per withdrawal'),
        ('RLUSD', 'USD / Standard Custody & Trust Company', 'Ethereum only (XRPL not supported)', 'JPY 1 million equivalent per withdrawal'),
        ('JPYSC', 'JPY / SBI Shinsei Trust Bank', 'No transfers yet; Ethereum scheduled for Jan 6', 'After launch: no JPY 1m restriction; max 999,999,999 JPYSC per withdrawal'),
    )
    compare = ('RLUSD自体はXRP Ledgerにも発行されていますが、この取引所のRLUSD入出庫はEthereumのみです。'
               'XRPとは別の銘柄です。JPYSCの開始予定もEthereumの主ネットワークのみで、L2やサイドチェーンは対象外です。' if ja else
               'RLUSD is issued on XRP Ledger as well, but this operator supports RLUSD transfers only on Ethereum. '
               'RLUSD is distinct from XRP. The planned JPYSC route is also Ethereum mainnet only, excluding L2s and sidechains.')
    fees = ('SBI VCの出庫手数料はUSDC・RLUSDともに公表書面では無料。有効小数桁はUSDCが6桁、RLUSDが18桁（最小受付数量とは別）。'
            'JPYSCは1月6日の開始後、入出庫手数料無料、最小入出庫数量0.000000000000000001 JPYSCの予定です。'
            '事業者手数料が無料でも、外部ウォレット側のネットワーク費用・受取側の条件とは別です。' if ja else
            'The published SBI VC disclosure lists no outbound fee for USDC and RLUSD. Their supported fractional precision is six and eighteen digits respectively, not a minimum accepted quantity. '
            'After the scheduled Jan 6 launch, JPYSC deposits and withdrawals are planned to have no operator fee and a minimum of 0.000000000000000001 JPYSC. '
            'Zero operator fees do not establish costs in an external wallet or conditions at the recipient.')
    caution = ('開始の告知と実際の受付状況は別です。送付前に銘柄・ネットワーク・受取可否を公式画面で確認してください。'
               'ステーブルコインは法定通貨そのものではなく、価値変動や送付先の誤りによる損失の可能性があります。' if ja else
               'A scheduled launch is not proof of actual availability. Check the token, network and receiving service before sending. '
               'Stablecoins are not legal tender and losses can result from price changes or incorrect destinations.')
    refs = (
        ('https://www.sbivc.co.jp/faqs/content/a-xap5i2387','SBI VC対応ネットワーク','SBI VC supported networks'),
        ('https://www.sbivc.co.jp/services/handling-electronic-payment','3銘柄の発行者','Three issuers'),
        ('https://www.sbivc.co.jp/newsview/antclunyhe','JPYSC 1月6日開始予定','JPYSC Jan 6 launch announcement'),
        ('https://www.sbivc.co.jp/lp7/assets/docs/manual-ex_electric-payment-instrument.pdf#page=12','SBI VC契約前交付書面 p.12（USDC・RLUSD出庫手数料）','SBI VC pre-contract disclosure p.12 (USDC and RLUSD withdrawal fees)'),
        ('https://www.fsa.go.jp/singi/digital_2026/shiryo/261102/hearing_2.pdf#page=7','2026年11月 SBI VCの金融庁提出資料','Nov 2026 SBI VC submission to FSA'),
        ('https://www.fsa.go.jp/menkyo/menkyoj/denshikessaisyudan.pdf','金融庁の電子決済手段に関する注意','FSA cautions on electronic payment instruments'),
    )
    columns = ('銘柄','連動通貨／発行者','SBI VC対応チェーン','出庫上限') if ja else ('Token','Peg / issuer','SBI VC transfer network','Withdrawal limit')
    sources = ' · '.join(link(url, jp if ja else en) for url, jp, en in refs)
    return (f'<section id="stablecoin-transfers"><h2>{escape(title)}</h2><p class="research-answer">{escape(intro)}</p>'
            + table(columns, rows, '国内3銘柄の公表条件' if ja else 'Published conditions for three tokens in Japan')
            + f'<p>{escape(compare)}</p><p>{escape(fees)}</p><p>{escape(caution)}</p><p>{sources}</p></section>')


def cost_comparison(language):
    ja = language == 'ja'
    start = ('手数料が低い方式ほど往復コストが小さいとは限りません。同じ数量を同時に比較するもう一つの架空例です。'
             'Aは売買価格差1,000円で明示手数料ゼロ。Bは売買価格差300円で、売買双方に0.15%の手数料がかかると仮定します。'
             '購入額が同じ10万円でも、Bの往復費用は599.55円で、Aより400.45円少なくなります。' if ja else
             'A lower explicit fee does not always mean a lower round-trip cost. In another hypothetical same-quantity comparison, '
             'A has a ¥1,000 gross buy–sell gap and no explicit fee. B has a ¥300 gap and a 0.15% fee on each side. '
             'With a ¥100,000 gross purchase on either route, B costs ¥599.55, or ¥400.45 less than A.')
    how = ('ご自身で確認した同一数量の購入額・売却額・料率を入力して、往復の概算を比較します。'
           '表示される差は入力値だけに基づく計算で、実際の取引所の安さや将来収益の判定ではありません。' if ja else
           'Enter gross buy and sell amounts and explicit fees for the same quantity. '
           'The difference reflects only your inputs; this is not a venue ranking or a return forecast.')
    fields = (('buy','購入額（円）' if ja else 'Gross buy (JPY)', '0.01','1000000000000','0.01'),
              ('sell','売却額（円）' if ja else 'Gross sell (JPY)', '0.01','1000000000000','0.01'),
              ('buy-fee','購入手数料（%）' if ja else 'Buy fee (%)', '-99.99','100','0.0001'),
              ('sell-fee','売却手数料（%）' if ja else 'Sell fee (%)', '-99.99','100','0.0001'))
    groups = []
    for name, values in (('A', ('100000','99000','0','0')), ('B', ('100000','99700','0.15','0.15'))):
        rows = ''.join(f'<label>{escape(label)}<input type="number" inputmode="decimal" required min="{minimum}" max="{maximum}" step="{step}" '
                       f'data-cost-field="{key}" value="{value}"></label>'
                       for (key,label,minimum,maximum,step), value in zip(fields, values))
        groups.append(f'<fieldset data-cost-route="{name}"><legend>{name}</legend>{rows}</fieldset>')
    result = 'A: 1,000.00円 / B: 599.55円 / 差: 400.45円' if ja else 'A: ¥1,000.00 / B: ¥599.55 / Difference: ¥400.45'
    caveat = ('料率は取引額に対する円相当の比率です。マイナスの料率は報奨金の仮定を表せます。'
              '手数料が暗号資産で徴収される場合は同じ数量の条件・円換算・端数処理を別途確認してください。'
              'ネットワーク手数料、入出金料、注文未約定などは含みません。入力値は送信されません。' if ja else
              'Fees are percentages of gross notional in yen equivalents. Negative rates represent a hypothetical rebate. '
              'If fees are collected in crypto, independently check equivalent quantity, FX conversion and rounding. '
              'Network, transfer and unfilled-order costs are excluded. Entries are not transmitted.')
    return (wrap('価格差と手数料のどちらが重い？' if ja else 'When does the price gap dominate the explicit fee?', (start, how)) +
            '<section class="quote-cost" id="round-trip-cost" aria-label="' +
            ('売買往復コストの比較' if ja else 'Round-trip cost comparison') + '"><h2>' +
            ('売買往復コスト比較シミュレーター' if ja else 'Round-trip trading cost calculator') + '</h2>' +
            '<div data-cost-controls hidden class="quote-cost-inputs">' + ''.join(groups) + '</div>' +
            f'<p class="quote-cost-result" role="status" data-cost-result>{result}</p><p>{caveat}</p>' +
            '<script type="module" src="/quote-cost.mjs"></script></section>')


def spot(language, listing_available):
    ja = language == 'ja'
    volume_link = guide_link(language, 0)
    book = guide_link(language, 1)
    fsa = link(REFERENCE['register'], '金融庁の暗号資産交換業者の登録情報' if ja else 'the Japan FSA’s registry and notices')
    dealer = link(REFERENCE['dealer'], 'bitFlyerの方式説明' if ja else 'bitFlyer’s description of dealer and exchange trading')
    news = link(local(language, '/news/'), '公式発表をまとめたニュース' if ja else 'the official-announcements news page')
    listings = link(local(language, '/japan-crypto-listings/#spot-modes'),
                    '国内取扱の比較表' if ja else 'the Japan listings comparison') if listing_available else fsa
    intro = ('円で表示されていても、世界の価格を円換算した参考値、国内現物の板にある注文、販売所の提示価格は別の数字です。'
             '先に「どの市場で、どの時点の、どちら側の価格か」を揃えます。' if ja else
             'A converted reference price, a quote in a Japanese spot order book and a dealer’s quote can all be shown in yen. '
             'First identify the market, observation time and whether the quote is for buying or selling.')
    rows = (('世界価格の円換算', '参考値', '換算元・為替・時刻'), ('円建ての現物板', '市場参加者の注文', '最良買い／売り・価格別数量'),
            ('販売所', '提供業者の提示値', '買う価格／売る価格・数量・有効時刻')) if ja else (
        ('Global reference, converted to JPY', 'Indicative', 'Source, FX rate and timestamp'),
        ('JPY spot order book', 'Resting market orders', 'Bid, ask and size by level'),
        ('Dealer', 'Operator quote', 'Buy/sell price, size and validity'))
    first = (f'まず正式名称とティッカーを照合し、現物の「銘柄／JPY」ペアか確かめます。'
             f'業者の登録は {fsa}、取扱方式は {listings}。登録と、そのペアで今注文できることは別です。' if ja else
             f'Match the full asset name, ticker and spot pair. Check the operator against {fsa}, and coverage against {listings}. '
             'Registration is not evidence that a particular pair is accepting orders now.')
    second = (f'販売所と現物板の定義は {dealer} も参照。比較するときは同時刻・同じ数量を使い、両側の価格と手数料を分けます。'
              f'最良気配にその数量がないときは {book} の例で平均約定価格を確認できます。' if ja else
              f'See {dealer} for the distinction. Match timestamp and size, record both sides and examine fees separately. '
              f'If the best displayed price does not cover the size in question, see {book}.')
    third = (f'上場直後やメンテナンス中に表示が残っていても、受付中とは限りません。業者の公式告知や稼働状況を優先し、'
             f'確認できなければ「未確認」とします。{news} とあわせて、値段が動いたときは {volume_link} を参照してください。' if ja else
             f'A price may still be visible around a launch or maintenance break. Check the operator’s current notice and service status; '
             f'keep the result unverified if you cannot confirm it. See {news} and {volume_link} for changes you observe.')
    return (f'<p class="research-answer">{intro}</p>' +
            wrap('1. 銘柄、円ペア、現物の別を確認' if ja else '1. Verify the asset, pair and market', (first,)) +
            wrap('2. 正しい種類の価格を同じ条件で比べる' if ja else '2. Compare quotes on like-for-like terms', ()) +
            table(('見ている数字', '何を表す？', '一緒に残す情報') if ja else ('Displayed price', 'What it represents', 'Record alongside it'),
                  rows, '同じ円表示でも、対象が異なる三つの価格' if ja else 'Three prices that can appear in yen') +
            f'<p>{second}</p>' + execution_cost(language) + historical_spread_evidence(language) + official_fee_comparison(language) + minimum_order_comparison(language) + crypto_transfer_fee_comparison(language) + transfer_availability_check(language) + xrp_destination_tag_check(language) + jpy_withdrawal_comparison(language, listing_available) + cost_comparison(language) + annual_records_teaser(language) + stablecoin_transfers(language) +
            wrap('3. 取引の受付状況を公式情報で確かめる' if ja else '3. Check whether that market is accepting orders', (third,)))


def published_currency_example(language, reference_fx, slugs):
    """Explain one real, aligned seven-day USD/JPY pair from the public dataset."""
    ja = language == 'ja'
    candidates = []
    for priority, symbol in enumerate(('BTC', 'ETH', 'XRP', 'SOL')):
        if symbol.lower() not in slugs:
            continue
        series = reference_fx.get(symbol) or {}
        source = MAKETO if symbol == 'BTC' else KEYHOLE.get(symbol.lower() + '.PriceUSD')
        if not source or series.get('source_urls') != [source, ECB_FX]:
            continue
        validated = {}
        for row in series.get('rows', ()):
            try:
                day = date.fromisoformat(row['day'])
                rate_day = date.fromisoformat(row['fx_day'])
                usd, jpy, usd_eur, jpy_eur = (float(row[key]) for key in ('usd_price', 'close', 'usd_per_eur', 'jpy_per_eur'))
                end = datetime.fromtimestamp(row['end'], timezone.utc)
                if (not all(isfinite(n) and n > 0 for n in (usd, jpy, usd_eur, jpy_eur))
                        or not 0 <= (day - rate_day).days <= 7
                        or end.date() != day + timedelta(days=1) or end.hour or end.minute or end.second
                        or not isclose(jpy, usd * jpy_eur / usd_eur, rel_tol=1e-10)):
                    continue
                if day in validated:  # Ambiguous dates cannot define an observation pair.
                    validated[day] = None
                else:
                    validated[day] = (day.isoformat(), rate_day.isoformat(), usd, jpy, usd_eur, jpy_eur)
            except (KeyError, ValueError, TypeError, OverflowError, OSError):
                continue
        for day, last in validated.items():
            first = validated.get(day - timedelta(days=7))
            if first and last:
                candidates.append((day, -priority, symbol, source, first, last))
    if not candidates:
        return ''
    _, _, symbol, source, first, last = max(candidates, key=lambda x: x[:2])
    usd_return = last[2] / first[2] - 1
    fx_return = (last[5] / last[4]) / (first[5] / first[4]) - 1
    jpy_return = last[3] / first[3] - 1
    rows = ((('USD終値' if ja else 'USD close'), *(f'${point[2]:,.6g}' for point in (first, last))),
            (('ECB参照日' if ja else 'ECB reference date'), first[1], last[1]),
            (('円／ドル' if ja else 'JPY per USD'), *(f'{point[5]/point[4]:,.4f}' for point in (first, last))),
            (('参考円換算' if ja else 'Indicative JPY'), *(f'¥{point[3]:,.6g}' for point in (first, last))))
    title = '実データで比べる：ドル建てと円換算の7日間の変化' if ja else 'Observed example: seven-day USD vs converted JPY change'
    intro = (f'{symbol}で同じ2つの日足終値を比較すると、USD建て {usd_return:+.2%}、円換算 {jpy_return:+.2%}、'
             f'USD/JPY換算レート {fx_return:+.2%} でした。銘柄・日足・換算条件を揃えても、円換算の変化はUSDの変化とは一致しません。' if ja else
             f'For {symbol}, using the same two daily closes, the USD change was {usd_return:+.2%}, converted JPY change {jpy_return:+.2%}, '
             f'and the USD/JPY conversion rate change {fx_return:+.2%}. Matching the asset and window does not make USD and JPY changes identical.')
    method = ('換算レート（円／ドル）はECBの円／ユーロをドル／ユーロで割った値。円換算の比率は「USD価格の比率×換算レートの比率」です。'
              '小数は表示時に丸めています。日付はUTC日足の開始日で、終値は翌日0時UTC。為替の参照日は土日・休業日に限らずデータ欠測時も以前の公表日となる場合があります。'
              'これは日足の7日間変化で、価格一覧の提供元による24時間USD騰落率でも、国内取引所での実現損益でもありません。' if ja else
              'JPY per USD is ECB JPY per EUR divided by USD per EUR. The converted JPY price ratio equals the USD price ratio times the FX ratio. '
              'Displayed numbers are rounded. Dates identify UTC candle start dates; closes occur at 00:00 UTC the next day. FX reference dates can be earlier when a day is missing. '
              'This is a seven-day daily-close change, not the market table’s provider-reported 24-hour USD return or profit realised at a Japanese exchange.')
    prices = link(source, SOURCES[source]['publisher'] + ' · CC BY 4.0')
    fx = link(ECB_FX, 'ECB：為替参照レート' if ja else 'ECB reference exchange rates')
    data = link('/reference-fx.json', '計算元の観測データ（JSON）' if ja else 'Source observations (JSON)')
    asset = link(local(language, '/assets/' + symbol.lower() + '/'), f'{symbol}の解説' if ja else f'{symbol} asset guide')
    return (f'<section id="observed-fx-comparison"><h2>{escape(title)}</h2><p>{escape(intro)}</p>' +
            table(('UTC日足日付' if ja else 'UTC candle date', first[0], last[0]), rows,
                  f'{symbol} · 7日間隔の観測値' if ja else f'{symbol} · observations seven days apart') +
            f'<p>{escape(method)}</p><p>{prices} · {fx} · {data} · {asset}</p></section>')


def aligned_currency_comparison(language,reference_fx,slugs):
    """Same-asset USD versus indicative JPY, with shared dates and FX rates."""
    ja=language=='ja';sources={};points={}
    for symbol in ('ETH','XRP','SOL'):
        if symbol.lower() not in slugs:continue
        series=reference_fx.get(symbol) or {}
        source=KEYHOLE.get(symbol.lower()+'.PriceUSD')
        if not source or series.get('source_urls')!=[source,ECB_FX]:continue
        try:
            price_retrieved=datetime.fromisoformat(series['price_retrieved_at'])
            rate_retrieved=datetime.fromisoformat(series['rate_retrieved_at'])
            if price_retrieved.tzinfo is None or rate_retrieved.tzinfo is None:continue
        except (KeyError,TypeError,ValueError):continue
        aligned={}
        for row in series.get('rows',[]):
            try:
                day=date.fromisoformat(row['day']);fx=date.fromisoformat(row['fx_day'])
                usd,jpy,usd_eur,jpy_eur=[float(row[k]) for k in ('usd_price','close','usd_per_eur','jpy_per_eur')]
                end=datetime.fromtimestamp(row['end'],timezone.utc)
                if (not all(isfinite(x) and x>0 for x in (usd,jpy,usd_eur,jpy_eur)) or not 0<=(day-fx).days<=7
                    or fx>rate_retrieved.date() or end>price_retrieved
                    or end.date()!=day+timedelta(days=1) or any((end.hour,end.minute,end.second,end.microsecond))
                    or not isclose(jpy,usd*jpy_eur/usd_eur,rel_tol=1e-10)):continue
                aligned[day]=None if day in aligned else (usd,jpy,fx,usd_eur,jpy_eur)
            except (KeyError,TypeError,ValueError,OverflowError,OSError):continue
        if aligned:points[symbol]=aligned;sources[symbol]=source
    if len(points)<2:return ''
    common=set.intersection(*(set(p) for p in points.values()))
    selection=None
    for last in sorted(common,reverse=True):
        dates=[last-timedelta(days=30),last-timedelta(days=7),last]
        if not all(d in common for d in dates):continue
        rows={s:[p[d] for d in dates] for s,p in points.items()}
        if any(row is None for values in rows.values() for row in values):continue
        if any(len({row[i][2:] for row in rows.values()})!=1 for i in range(3)):continue
        selection=dates,rows;break
    if not selection:return ''
    dates,rows=selection
    rates=[row[4]/row[3] for row in next(iter(rows.values()))]
    if not all(isfinite(x) and x>0 for x in rates):return ''
    fx_days=[row[2].isoformat() for row in next(iter(rows.values()))]
    cells=[]
    for symbol,values in rows.items():
        result=[]
        for start in (1,0):
            numbers=[values[-1][k]/values[start][k]-1 for k in (0,1)]
            if any(not isfinite(x) for x in numbers):return ''
            result.append('USD '+f'{numbers[0]:+.2%}'+' / '+('参考円 ' if ja else 'Indicative JPY ')+f'{numbers[1]:+.2%}')
        cells.append((symbol,*result))
    fx7=rates[-1]/rates[1]-1;fx30=rates[-1]/rates[0]-1
    heading='同じ7日・30日で比較：'+ '・'.join(rows) +'のドル建てと参考円換算' if ja else 'Same 7- and 30-day windows: USD and indicative JPY returns'
    n=len(rows)
    note=(f'同じ3つの日足終値が揃う{n}銘柄で比較。円／ドルの参照レートは7日で{fx7:+.2%}、30日で{fx30:+.2%}変化しました。'
          '円換算騰落率はUSD価格と円／ドルの両方の比率を掛けて計算。ECBの参照日が各銘柄で完全一致する場合だけ表示します。'
          '日付はUTC日足の開始日で終値は翌日0時。参考円換算は国内実際の円価格、約定、手数料控除後の損益ではありません。' if ja else
          f'Compare {n} assets with the same three daily closes. The JPY-per-USD reference rate changed {fx7:+.2%} in seven days and {fx30:+.2%} in 30 days. '
          'JPY returns multiply the USD price ratio by the FX ratio. Only assets with matching ECB reference dates and rates are shown. Dates identify UTC candle starts; closes occur the next UTC midnight. '
          'Indicative JPY is not an actual Japanese exchange quote, fill or after-fee return.')
    date_text=' · '.join(f'{d.isoformat()} (ECB {fx}: ¥{r:.4f}/USD)' for d,fx,r in zip(dates,fx_days,rates))
    credits=' · '.join(link(sources[s],s+' · CryptoKeyhole · CC BY 4.0') for s in rows)
    credits+=' · '+link(ECB_FX,'ECB reference rates')+' · '+link('/reference-fx.json','計算元JSON' if ja else 'Source JSON')
    labels=('銘柄','7日 USD / 参考円','30日 USD / 参考円') if ja else ('Asset','7d USD / JPY','30d USD / JPY')
    caption='同一日付・同一参照為替の終値間比較' if ja else 'Close-to-close returns with matching dates and reference FX'
    return (f'<section id="aligned-fx-returns"><h2>{escape(heading)}</h2><p data-fx-aligned-count="{n}">{escape(note)}</p>'
            f'<p>{escape(date_text)}</p>'+table(labels,cells,caption)+f'<p>{credits}</p></section>')


def published_example(language, turnover, slugs):
    """Use the same published reference as the asset pages; no new feed or trading rule."""
    ja = language == 'ja'
    for symbol in ('BTC', 'ETH', 'XRP', 'SOL'):
        row = turnover.get(symbol) or {}
        median = row.get('volume_median_usd_30d')
        volume = row.get('volume_usd_24h')
        when = row.get('time')
        source = row.get('source_url', '')
        if (not median or median <= 0 or volume is None or not when
                or not source.startswith('https://') or symbol.lower() not in slugs):
            continue
        parsed = timestamp(when, language)
        detail = link(local(language, f'/assets/{symbol.lower()}/#turnover'),
                      f'{symbol}の観測値' if ja else f'{symbol} observations')
        figures = (f'{symbol}の参考24時間取引額は ${volume:,.0f}、提供元の30日中央値は ${median:,.0f}、比は {volume/median:.2f} 倍。'
                   if ja else f'{symbol}: reference 24-hour turnover ${volume:,.0f}, provider 30-day median ${median:,.0f}, ratio {volume/median:.2f}×.')
        fact = f'{escape(figures)} {parsed} · {link(source, "CoinSpectrum · CC BY 4.0")} · {detail}'
        qualifier = ('倍率の読み方の例です。急増の判定や国内の円建て板の観測ではありません。' if ja else
                     'An example of how to read the ratio, not a spike classification or a Japanese order-book quote.')
        return wrap('公表データで倍率を読む' if ja else 'Read a published ratio', (fact, qualifier))
    return ''


def turnover_rank(market, language, slugs):
    """Dated, descriptive ranking. Not a formal daily CI-S01 signal."""
    when, ranked = turnover_rank_rows(market, slugs)
    if not ranked:
        return ''
    ja = language == 'ja'
    title = '仮想通貨の出来高倍率ランキング TOP 5' if ja else 'Crypto turnover ratio ranking: top 5'
    note = (f'国内現物取扱の根拠があり、同じ時刻の出来高と30日中央値を比較できる{len(ranked)}銘柄。'
            '世界市場の参考USD出来高です。倍率は24時間出来高÷提供元の30日中央値。' if ja else
            f'{len(ranked)} assets with documented Japan spot access and comparable observations from one publication. '
            'Global reference USD turnover; ratio = 24-hour turnover divided by the provider’s 30-day median.')
    columns = ('銘柄','24h出来高','倍率','約24h価格') if ja else ('Asset','24h turnover','Ratio','~24h price')
    h = ''.join(f'<th scope="col">{escape(x)}</th>' for x in columns)
    body = []
    for symbol, ratio, turnover, change in ranked[:5]:
        href = link(local(language, f'/assets/{symbol.lower()}/#turnover'), symbol)
        price = f'{change:+.2%}' if change is not None else '—'
        amount = (f'${turnover/1_000_000:,.2f}M' if turnover>=1_000_000 else '$<1' if 0<turnover<1 else f'${turnover:,.0f}')
        body.append(f'<tr data-turnover-symbol="{escape(symbol, quote=True)}"><th scope="row">{href}</th>'
                    f'<td>{escape(amount)}</td><td>{ratio:.2f}×</td><td>{price}</td></tr>')
    up = sum(row[3] is not None and row[3] > 0 for row in ranked[:5])
    down = sum(row[3] is not None and row[3] < 0 for row in ranked[:5])
    paired = sum(row[3] is not None for row in ranked[:5])
    flat = paired-up-down
    summary = (f'上位{len(ranked[:5])}銘柄のうち価格も比較できた{paired}銘柄：上昇{up}、下落{down}、横ばい{flat}。'
               '出来高が増えても上昇・下落は別々に確認します。' if ja else
               f'Among the top {len(ranked[:5])}, {paired} have comparable price observations: {up} rose, {down} fell, {flat} unchanged. '
               'Turnover and price direction are distinct.')
    # The full comparable cohort answers the practical question the ranking
    # alone cannot: are higher-turnover assets actually rising right now?
    # Never count missing prior prices as flat, and never imply future returns.
    def direction_group(group):
        changes = [row[3] for row in group if row[3] is not None]
        return (len(changes), sum(x > 0 for x in changes), sum(x < 0 for x in changes),
                sum(x == 0 for x in changes), median(changes) if changes else None)
    fast = direction_group([r for r in ranked if r[1] >= 2])
    other = direction_group([r for r in ranked if r[1] < 2])
    def group_text(label, stats):
        n, u, d, f, mid = stats
        if not n:
            return f'{label}：比較可能0銘柄' if ja else f'{label}: no comparable assets'
        return (f'{label}：{n}銘柄中 上昇{u}・下落{d}・横ばい{f}、騰落率中央値{mid:+.2%}' if ja
                else f'{label}: {n} assets, {u} up, {d} down, {f} unchanged; median {mid:+.2%}')
    paired_total = fast[0] + other[0]
    group_note = (f'比較できた{paired_total}/{len(ranked)}銘柄。同じ観測時点の値動きで、将来の上昇確率ではありません。' if ja else
                  f'{paired_total}/{len(ranked)} assets have comparable prices. Same observation, not a future probability.')
    breadth = (f'<div id="turnover-direction-breadth" data-paired="{paired_total}" data-high-count="{fast[0]}" data-high-up="{fast[1]}" data-high-down="{fast[2]}" data-other-count="{other[0]}" data-other-up="{other[1]}" data-other-down="{other[2]}"><h3>'
               + ('出来高2倍以上でも価格は上がる？' if ja else 'Does at least twice the turnover mean higher prices?')
               + '</h3><p>' + escape(group_text('2倍以上' if ja else '2× or more',fast)) + '<br>'
               + escape(group_text('2倍未満' if ja else 'Below 2×',other)) + '</p><p>' + escape(group_note) + '</p></div>')
    caution = ('約24時間の価格変化は同じ提供元の比較時刻の参考USD価格から算出。これは20日中央値を使う正式なCI-S01急増判定や国内取引所の実約定価格、将来予測ではありません。' if ja else
               'Approximate 24-hour change uses the same provider’s comparable USD prices. Not the formal CI-S01 20-day surge rule, a domestic executable quote, or a forecast.')
    src = link(SPECTRUM_LIVE, 'CoinSpectrum · CC BY 4.0')
    data = link('/market.json', '集計元データ' if ja else 'Source observations')
    download=f'<a href="{TURNOVER_CSV}" download>{escape("全銘柄のCSVを保存" if ja else "Download all assets as CSV")}</a>'
    remaining = []
    for i, (symbol, ratio, turnover, change) in enumerate(ranked[5:], 6):
        href = link(local(language, f'/assets/{symbol.lower()}/#turnover'), f'{i}. {symbol}')
        price = f'{change:+.2%}' if change is not None else '—'
        amount = f'${turnover/1_000_000:,.2f}M' if turnover>=1_000_000 else '$<1' if 0<turnover<1 else f'${turnover:,.0f}'
        remaining.append(f'<tr data-turnover-all-symbol="{escape(symbol,quote=True)}"><th scope="row">{href}</th><td>{escape(amount)}</td><td>{ratio:.2f}×</td><td>{price}</td></tr>')
    more = ''
    if remaining:
        label = f'6位以下（残り{len(remaining)}銘柄）' if ja else f'6th and below ({len(remaining)} assets)'
        more=(f'<details id="turnover-remaining" class="source-details"><summary>{escape(label)}</summary>'
              f'<table class="search-report-table"><caption>{escape(label)}</caption><thead><tr>{h}</tr></thead><tbody>{"".join(remaining)}</tbody></table></details>')
    return (f'<section id="turnover-ratio-ranking" data-turnover-count="{len(ranked)}"><h2>{title}</h2>'
            f'<p>{timestamp(when.isoformat(),language)} · {escape(note)}</p>'
            f'<table class="search-report-table"><caption>{escape("倍率の高い順" if ja else "Descending ratio")}</caption><thead><tr>{h}</tr></thead>'
            f'<tbody>{"".join(body)}</tbody></table><p class="research-answer">{escape(summary)}</p>{breadth}'
            f'<p>{download} · {src} · {data}</p><p>{escape(caution)}</p></section>'+more)


def write_explainers(output, origin, public, listing_available, *, turnover=None, reference_fx=None, slugs=(), market=None):
    write_turnover_csv(output,market,slugs,origin)
    for n, page in enumerate((volume, order_book, spot)):
        slug = SLUGS[n]
        for language in ('ja', 'en'):
            i = language == 'en'
            title, description = TITLES[n][i], DESCRIPTIONS[n][i]
            body=page(language,listing_available)
            if n==0:
                ranking=turnover_rank(market,language,slugs)
                if ranking:
                    title=('仮想通貨の出来高倍率ランキング｜急増と価格の見方' if language=='ja' else 'Crypto Turnover Ratio Ranking: Volume Spikes and Price')
                    description=('国内取扱銘柄の24時間参考出来高を30日中央値と比較した倍率TOP5と6位以下の全比較。出来高2倍以上の上昇・下落銘柄数と騰落率中央値を比較し、過去検証も解説。' if language=='ja' else 'Top five and full comparison of documented Japan spot assets by 24-hour reference turnover versus the 30-day median; compare gainers, losers and median price changes above and below 2× turnover, with historical evidence.')
                body=ranking+followthrough_report(market,language)+volume_direction_reference(market,language)+body+published_example(language,turnover or {},slugs)
            if n==2:
                values=observed_minimum_order_values(language, market)
                if values:
                    body=values+body
                body='<p>'+link('#jpy-bank-withdrawal-fees','日本円出金手数料4社比較' if language=='ja' else 'JPY bank withdrawal fees at four venues')+'</p>'+body
                body='<p>'+link('#minimum-spot-order','国内現物3社の最小注文数量' if language=='ja' else 'Minimum spot order sizes at three operators')+'</p>'+body
                aligned=aligned_currency_comparison(language,reference_fx or {},slugs)
                if aligned:
                    jump=link('#aligned-fx-returns','ドルと参考円の7・30日騰落率を比較' if language=='ja' else 'Compare USD and indicative JPY returns')
                    body='<p>'+jump+'</p>'+body
                body+=published_currency_example(language,reference_fx or {},slugs)+aligned
                transfer_widget=transfer_calculator(market,language)
                direct = ('送金手数料は銘柄・希望数量で変わります。8銘柄・国内3社の公表固定手数料と通常最小数量を、下の計算機で比較できます。売買手数料とスプレッドも別に比較できます。' if language=='ja' else
                          'Transfer fees depend on the asset and intended quantity. Compare published fixed fees and ordinary minimums for eight assets at three Japanese operators below. Trading fees and spreads are separate comparisons.')
                primary_jumps=(('#transfer-cost-calculator','8銘柄の送金手数料を計算','Calculate transfer fees for eight assets'),
                       ('#crypto-transfer-fees','3社の送金手数料一覧','Three-operator transfer fee table'),
                       ('#jpy-price-sources','国内円価格の公式確認先','Official domestic JPY price sources'),
                       ('#official-spot-fees','4社の売買手数料比較','Four-operator trading fee comparison'),
                       ('#annual-trade-records','2026年分の年間取引報告書・履歴14サービス','2026 annual transaction records at fourteen services'))
                jumps=(('#round-trip-cost','往復コストを計算','Calculate round-trip cost'),
                       ('#historical-spread-evidence','過去のスプレッド調査','Historical spread survey'),
                       ('#network-fee-observations','実測ネットワーク手数料','Observed network fees'),
                       ('#transfer-availability','送金できない原因・確認方法','Transfer restrictions and delays'),
                       ('#xrp-destination-tag','XRP宛先タグ忘れ・誤入力','XRP destination tag errors'),
                       ('#stablecoin-transfers','USDC・RLUSD・JPYSCの送金比較','USDC, RLUSD and JPYSC transfer comparison'))
                primary='<p id="fee-quick-links">'+' · '.join(link(h,j if not i else e) for h,j,e in primary_jumps)+'</p>'
                body='<p class="research-answer">'+escape(direct)+'</p>'+primary+transfer_widget+'<p>'+' · '.join(link(h,j if not i else e) for h,j,e in jumps)+'</p>'+jpy_price_sources(market,language)+body.replace('<section id="transfer-availability">',network_fee_observations(market,language)+'<section id="transfer-availability">',1)
                description += (' 国内円価格・実測ネットワーク手数料・USDC/RLUSD/JPYSC送金比較。' if language=='ja' else
                                ' Find domestic price sources, observed network fees and USDC/RLUSD/JPYSC transfer conditions.')
            dataset=turnover_dataset(market,slugs,origin,language) if n==0 else {}
            write_page(output, origin, public, language, PATHS[slug], title, description,
                       'Crypto Intelligence', body,
                       search=f'{title} | Crypto Intelligence', guide_breadcrumb=False,
                       breadcrumb_title=LABELS[n][i], updated='2027-01-03' if n == 2 else '2026-12-24' if n == 1 else '2026-12-30', page_type='Article', extra_schema=(dataset,) if dataset else ())
    for language in ('ja','en'):
        ja = language == 'ja'
        title = ('仮想通貨の2026年分 年間取引報告書はいつ・どこ？14サービスの取得比較'
                 if ja else 'Japan Crypto Annual Transaction Reports 2026: When and Where to Download')
        description = ('2027年1月の交付予定と取得方法を国内12社・旧BITPOINT・旧LINE BITMAXで比較。終了済みLINE BITMAXのメール送付、楽天ウォレット、Zaif、OKJ、BitTrade、BTCBOX、Binance Japan、メルカリほか、アプリ・PCブラウザの違い、PDF・CSV、年末の集計時刻を公式資料で確認。'
                       if ja else 'Compare 2026 annual record schedules and download routes at fourteen Japan services, including former LINE BITMAX: PDF or CSV, mobile or desktop, and year-end reporting cut-offs. Official source links by operator.')
        contextual = ('<p>'+link(PATHS[SLUGS[2]][language]+'#annual-trade-records','国内取引の確認ガイド' if ja else 'Japan spot trading guide')+'</p>')
        if listing_available:
            contextual += ('<p>'+link(local(language,'/japan-crypto-listings/'),'国内取扱銘柄比較' if ja else 'Japan exchange asset coverage')+'</p>')
        write_page(output, origin, public, language, ANNUAL_RECORD_PATHS,title,description,'Crypto Intelligence',
                   annual_trade_records(language)+contextual,
                   search=f'{title} | Crypto Intelligence',guide_breadcrumb=False,
                   breadcrumb_title='2026年分年間取引報告書' if ja else '2026 annual crypto records',
                   updated=ANNUAL_RECORD_REVIEW_DATE,page_type='Article')
    return [*[PATHS[slug][language] for slug in SLUGS for language in ('ja','en')],*ANNUAL_RECORD_PATHS.values()]
