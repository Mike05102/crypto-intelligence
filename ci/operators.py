"""Official destinations matched by FSA corporate number and JVCEA member name."""
from datetime import datetime

MEMBER_DIRECTORY = 'https://jvcea.or.jp/member/'
COINBASE_NOTICE = 'https://www.coinbase.com/en-ca/blog/halting-operations-in-japan'

OFFICIAL = {
    '6010401075907': 'https://www.moneypartners.co.jp/',
    '7010401115356': 'https://www.custodiem.com/',
    '2011101068824': 'https://bitflyer.com/ja-jp/faq/trade_bitcoin',
    '1010801024625': 'https://bitbank.cc/',
    '7011001113188': 'https://coin.z.com/jp/corp/guide/comparison/',
    '3010401127116': 'https://www.bittrade.co.jp/ja-jp/',
    '7020001104824': 'https://www.btcbox.co.jp/',
    '8011001116594': 'https://www.sbivc.co.jp/',
    '8020001084891': 'https://www.coinestate.co.jp/',
    '2010601046190': 'https://coinhub.co.jp',
    '1010001148860': 'https://coincheck.com/ja/exchange',
    '7010401128837': 'https://www.rakuten-wallet.co.jp/',
    '6010001188902': 'https://www.sblox.jp/ja-jp/',
    '4010401125234': 'https://www.gate.com/ja-jp/about-us',
    '8030001122337': 'https://www.okj.com/',
    '3010001185935': 'https://osl.com/jp/',
    '4010001193912': 'https://www.digiasset.co.jp/',
    '4010401133641': 'https://coin-trade.cc/',
    '4010001192022': 'https://www.backseat-exchange.com/',
    '3010401136678': 'https://www.tokyohash.co.jp/',
    '4010001173138': COINBASE_NOTICE,
    '6011001124112': 'https://cryptogarage.co.jp/',
    '4010401159950': 'https://www.mercoin.jp/',
    '9120001205916': 'https://www.binance.com/ja',
    '3010601063904': 'https://www.laserdigital.com/japan',
    '1120101054642': 'https://zaif.jp/',
    '8120001128473': 'https://www.gaia-btm.com/',
}

HISTORICAL_NOTICES = {
    '4010001173138': {'kind': 'halt_announced', 'published_date': '2023-01-18', 'source_url': COINBASE_NOTICE},
}

# Preserve both FSA symbols. A project migration is not evidence about any venue.
MIGRATIONS = (
    ('TON', 'GRAM', 'https://ton.org/media/'),
    ('MATIC', 'POL', 'https://support.polygon.technology/support/solutions/articles/82000912953-how-can-i-migrate-to-pol-'),
    ('RNDR', 'RENDER', 'https://know.rendernetwork.com/general-render-network/rndr-to-render-what-you-need-to-know/render-network-upgrade-portal-faq'),
    ('KLAY', 'KAIA', 'https://docs.kaia.io/misc/kaia-transition/faq-chain-transition/'),
)

# Individual editorial observations from the operator's public disclosures.
# Current status is only asserted for the named operator and product.
SBI_DELIST = 'https://www.sbivc.co.jp/newsview/zh--nrtfbqj4'
SBI_ID = '8011001116594'
SBI_SPOT = 'https://www.sbivc.co.jp/services/service-overview'
SBI_DEALER = set(('BTC ETH XRP SOL TRX DOGE ADA BCH LINK CC XLM LTC HBAR AVAX SUI TON '
                  'SHIB DOT NEAR POL ATOM FLR ALGO XDC CHZ BERA ZPG').split())
SBI_ORDER_BOOK = set('BTC ETH XRP BCH LINK LTC DOT NIDT'.split())
BITPOINT_SPOT = 'https://www.bitpoint.co.jp/service/spot/'
BITPOINT_CLOSURE = 'https://www.bitpoint.co.jp/news/info/info-2026111901/index.html'
BITPOINT_END = '2026-12-23T13:00:00+09:00'
BITPOINT_DEALER = 'BTC BCH ETH LTC XRP TRX ADA DOT LINK SHIB POL FLR ATOM TON SOL DOGE AVAX SUI HBAR XLM'.split()
MERCOIN_ID = '4010401159950'
MERCOIN_SPOT = 'https://help.jp.mercari.com/guide/articles/2036/'
MERCOIN_BROKERAGE_END = 'https://jp-news.mercari.com/info/55777'
MERCOIN_END = '2026-12-10T12:00:00+09:00'
MERCOIN_ENDING = {'GRT', 'MANA', 'SAND'}
MERCOIN_BROKERED = set('AVAX BCH DOGE DOT LINK LTC PEPE SHIB SOL XLM'.split()) | MERCOIN_ENDING
RAKUTEN_ID = '7010401128837'
RAKUTEN_SPOT = 'https://www.rakuten-wallet.co.jp/service/overview.html'
RAKUTEN_DEALER = 'BTC ETH SOL XRP DOGE SHIB BCH ADA AVAX TRX XLM TON DOT POL'.split()
GMO_MARKETS = OFFICIAL['7011001113188']
GMO_DEALER = set('BTC ETH BCH LTC XRP XLM DOT ATOM ADA LINK DOGE SOL AVAX SUI ZPG ZPGAG ZPGPT MNT BNB'.split())
GMO_ORDER_BOOK = set('BTC ETH BCH LTC XRP XLM DOT ATOM ADA LINK FCR DOGE SOL ASTR NAC SUI WILD MNT BNB'.split())
BITFLYER_MARKETS = OFFICIAL['2011101068824']
BITFLYER_DEALER = set(('BTC ETH ETC LTC BCH MONA LSK XRP BAT XLM XEM XTZ DOT LINK XYM MATIC MKR ZPG '
                       'FLR SHIB PLT SAND AXS MANA IMX APE CHZ DAI AVAX RNDR GRT DOGE MASK ZPGPT '
                       'ZPGAG POL PEPE SKY SOL TRX GRAM ATOM XDC').split())
BITFLYER_ORDER_BOOK = set('BTC ELF ETH BCH XRP XLM MONA'.split())
COINCHECK_ID = '1010001148860'
COINCHECK_MARKETS = 'https://coincheck.com/ja/article/23?category_id=10'
COINCHECK_SPOT_END = 'https://corporate.coincheck.com/news/E_wqVjoR'
COINCHECK_END = '2026-12-10T14:00:00+09:00'
COINCHECK_ENDING = {'GRT', 'IMX', 'LSK', 'MANA', 'MASK', 'SAND'}
COINCHECK_DEALER = set(('BTC ETH ETC LSK XRP LTC BCH MONA XLM IOST SAND DOT FNCT CHZ LINK SOL '
                       'IMX APE AXS WBTC AVAX SHIB BRIL DOGE PEPE MASK MANA GRT FPL TRX SUI ZPG NAC').split())
COINCHECK_ORDER_BOOK = set(('BTC BRIL MONA WBTC LSK FNCT ETC ETH XRP SHIB XEM IOST AVAX BCH IMX CHZ '
                           'DOGE PEPE MASK MANA GRT FPL SOL TRX SUI').split())
VENUE_NOTICES = (
    *({'symbol': symbol, 'operator_id': COINCHECK_ID, 'state': 'spot_modes_listed',
       'modes': [mode for mode, market in (('dealer', COINCHECK_DEALER), ('order_book', COINCHECK_ORDER_BOOK))
                 if symbol in market],
       'date': None, 'reviewed_at': '2026-12-03', 'source_url': COINCHECK_MARKETS}
      for symbol in sorted(COINCHECK_DEALER | COINCHECK_ORDER_BOOK)),
    {'symbol': 'XEM', 'operator_id': COINCHECK_ID, 'state': 'dealer_paused',
     'date': None, 'reviewed_at': '2026-12-03', 'source_url': COINCHECK_MARKETS},
    {'symbol': 'XYM', 'operator_id': COINCHECK_ID, 'state': 'custody_only',
     'date': '2026-11-02', 'reviewed_at': '2026-12-03',
     'source_url': 'https://assets.coincheck.com/uploads/agreement/document/japanese_file/coincheck_transaction_manual_20261102_jp.pdf'},
    *({'symbol': symbol, 'operator_id': COINCHECK_ID, 'state': 'delisted', 'date': None, 'reviewed_at': '2026-12-03',
       'source_url': 'https://corporate.coincheck.com/news/OZebbIme'} for symbol in ('FLR', 'DAI')),
    *({'symbol': symbol, 'operator_id': '2011101068824', 'state': 'spot_modes_listed',
       'modes': [mode for mode, market in (('dealer', BITFLYER_DEALER), ('order_book', BITFLYER_ORDER_BOOK))
                 if symbol in market],
       'date': '2026-09-29', 'reviewed_at': '2026-12-03', 'source_url': BITFLYER_MARKETS}
      for symbol in sorted(BITFLYER_DEALER | BITFLYER_ORDER_BOOK)),
    *({'symbol': symbol, 'operator_id': '7011001113188', 'state': 'spot_modes_listed',
       'modes': [mode for mode, market in (('dealer', GMO_DEALER), ('order_book', GMO_ORDER_BOOK))
                 if symbol in market],
       'date': None, 'reviewed_at': '2026-12-03', 'source_url': GMO_MARKETS}
      for symbol in sorted(GMO_DEALER | GMO_ORDER_BOOK)),
    *({'symbol': symbol, 'operator_id': SBI_ID, 'service': 'VCTRADE', 'state': 'spot_modes_listed',
       'modes': [mode for mode, market in (('dealer', SBI_DEALER), ('order_book', SBI_ORDER_BOOK))
                 if symbol in market],
       'date': None, 'reviewed_at': '2026-12-03', 'source_url': SBI_SPOT}
      for symbol in sorted(SBI_DEALER | SBI_ORDER_BOOK)),
    *({'symbol': symbol, 'operator_id': SBI_ID, 'service': 'VCTRADE', 'state': 'delisted',
       'date': '2026-10-28', 'reviewed_at': '2026-12-02', 'source_url': SBI_DELIST}
      for symbol in ('APT', 'ETC', 'OAS')),
    *({'symbol': symbol, 'operator_id': SBI_ID, 'service': 'BITPOINT', 'state': 'spot_modes_listed',
       'modes': ['dealer'], 'restricted': True, 'date': None, 'reviewed_at': '2026-12-03',
       'source_url': BITPOINT_SPOT} for symbol in BITPOINT_DEALER),
    *({'symbol': symbol, 'operator_id': MERCOIN_ID, 'state': 'spot_modes_listed',
       'modes': ['dealer'], 'date': None, 'reviewed_at': '2026-12-03', 'source_url': MERCOIN_SPOT}
      for symbol in ('BTC', 'ETH', 'XRP')),
    *({'symbol': symbol, 'operator_id': MERCOIN_ID, 'state': 'spot_modes_listed',
       'modes': ['brokered_dealer'], 'date': None, 'reviewed_at': '2026-12-03',
       'source_url': MERCOIN_SPOT} for symbol in sorted(MERCOIN_BROKERED)),
    *({'symbol': symbol, 'operator_id': RAKUTEN_ID, 'state': 'spot_modes_listed',
       'modes': ['dealer'], 'date': None, 'reviewed_at': '2026-12-03', 'source_url': RAKUTEN_SPOT}
      for symbol in RAKUTEN_DEALER),
)

SPOT_CUTOFFS = {
    **{(COINCHECK_ID, None, symbol): (COINCHECK_END, COINCHECK_SPOT_END)
       for symbol in COINCHECK_ENDING},
    **{(MERCOIN_ID, None, symbol): (MERCOIN_END, MERCOIN_BROKERAGE_END)
       for symbol in MERCOIN_ENDING},
    **{(SBI_ID, 'BITPOINT', symbol): (BITPOINT_END, BITPOINT_CLOSURE) for symbol in BITPOINT_DEALER},
}


def current_spot_notice(notice, now):
    key = notice['operator_id'], notice.get('service'), notice['symbol']
    if 'modes' not in notice or key not in SPOT_CUTOFFS:
        return notice
    cutoff, source = SPOT_CUTOFFS[key]
    row = dict(notice, scheduled_end=cutoff, schedule_source_url=source)
    if now >= datetime.fromisoformat(cutoff):
        row.pop('modes')
        row['state'] = 'cutoff_passed'
        row['source_url'] = source
    return row
