"""Official destinations matched by FSA corporate number and JVCEA member name."""
from datetime import datetime

MEMBER_DIRECTORY = 'https://jvcea.or.jp/member/'
COINBASE_NOTICE = 'https://www.coinbase.com/en-ca/blog/halting-operations-in-japan'
GATE_JP_END = 'https://www.gate.com/ja-jp/about-us/news/news-20'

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
    '4010401125234': {'kind': 'service_ended', 'published_date': '2026-04-24',
                      'event_date': '2026-05-29', 'source_url': GATE_JP_END},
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
BITPOINT_DELIST = 'https://www.bitpoint.co.jp/news/info/info-2026090401/'
BITPOINT_DELISTED = ('BNB', 'DEP', 'JMY', 'OSHI', 'PEPE', 'TRUMP')
BITPOINT_DELIST_AT = '2026-10-28T13:00:00+09:00'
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
ZAIF_ID = '1120101054642'
ZAIF_SPOT = 'https://zaif.jp/terms_best_execution_policy?lang=ja'
ZAIF_DELIST = 'https://corp.zaif.jp/info/20261225-1'
ZAIF_DELIST_SYMBOLS = {'COT', 'MONA', 'XCP', 'SKEB'}
ZAIF_DEALER_PAUSED = {'COT', 'MONA'}
ZAIF_DEALER = set('BTC ETH SNPT SKEB ZPG ZPGAG ZPGPT JOC BORA XYM XEM FSCC CICC NCXC KAIA POL TRX'.split())
# CMS:XEM and CMS:ETH are distinct products and cannot be mapped to native XEM or ETH.
ZAIF_ORDER_BOOK = set('BTC ETH SNPT SKEB JOC BORA XYM XEM FSCC CICC NCXC KAIA POL TRX COT BCH MONA ZAIF XCP'.split())
SBLOX_ID = '6010001188902'
SBLOX_SPOT = 'https://static.sblox.jp/contents/overview-of-supported-cryptocurrencies.pdf'
SBLOX_DEALER = 'BTC ETH XRP BCH LTC TRX ADA NIGHT'.split()
GAIA_ID = '8120001128473'
GAIA_SPOT = 'https://www.gaia-btm.com/'
GAIA_PAUSE = 'https://www.gaia-btm.com/news/2026/6-zmrvc_hfr'
GAIA_ASSETS = ('BTC', 'ETH', 'ADA')
BITTRADE_ID = '3010401127116'
BITTRADE_SPOT = 'https://static.bittrade.co.jp/pdf/Transaction_Instructions.pdf'
BITTRADE_DEALER = set(('BTC ETH LTC XRP BCH ONT TRX XYM ADA XLM QTUM DOT IOST BSV JASMY COT ETC DEP BAT '
                      'ASTR ATOM A DOGE SHIB POL AXS DAI SAND SOL GRAM APT BNB SUI ZPG UPC WBTC PEPE ARB '
                      'OP CRTS SKY LINK TRUMP HBAR ZPGAG ZPGPT SHX').split())
BITTRADE_ORDER_BOOK = set('BTC ETH LTC XRP BCH XLM BAT TRX XYM DOT ADA IOST JASMY COT DEP ASTR JOC'.split())
BITTRADE_END = '2026-12-09T15:00:00+09:00'
BITTRADE_MODE_END = ('https://support.bittrade.co.jp/hc/ja/articles/63960436545689-2026-11-9-'
                     '%E9%87%8D%E8%A6%81-%E5%8F%96%E5%BC%95%E6%89%80-BAT-ASTR-COT-'
                     '%E8%B2%A9%E5%A3%B2%E6%89%80-JASMY-%E5%8F%96%E6%89%B1%E3%81%84'
                     '%E5%BB%83%E6%AD%A2%E3%81%AE%E3%81%8A%E7%9F%A5%E3%82%89%E3%81%9B')
BITTRADE_ENDING = {'BAT': 'order_book', 'ASTR': 'order_book', 'COT': 'order_book', 'JASMY': 'dealer'}
BITTRADE_DELIST = 'https://support.bittrade.co.jp/hc/ja/articles/65452597037849-2026-12-18-%E9%87%8D%E8%A6%81-COT-XYM%E3%81%AE%E5%8F%96%E6%89%B1%E5%BB%83%E6%AD%A2%E3%81%AB%E9%96%A2%E3%81%99%E3%82%8B%E3%81%8A%E7%9F%A5%E3%82%89%E3%81%9B'
DIGIASSET_ID = '4010001193912'
DIGIASSET_SPOT = 'https://www.digiasset.co.jp/'
DIGIASSET_BTC = 'https://corp.digiasset.co.jp/news/20260526'
DIGIASSET_DEALER = ('ZPG', 'ZPGAG', 'ZPGPT')
BTCBOX_ID = '7020001104824'
BTCBOX_LIMITS = ('https://support.btcbox.co.jp/hc/ja/articles/62298359546265-'
                 '%E5%8F%96%E5%BC%95%E6%89%80%E3%82%B5%E3%83%BC%E3%83%93%E3%82%B9%E3%81%AE'
                 '%E5%88%B6%E9%99%90%E3%81%AB%E3%81%A4%E3%81%84%E3%81%A6')
BTCBOX_DEALER_SOURCE = ('https://support.btcbox.co.jp/hc/ja/articles/900002570286--'
                        '%E3%81%8B%E3%82%93%E3%81%9F%E3%82%93%E5%A3%B2%E8%B2%B7-'
                        '%E3%81%A7%E5%A3%B2%E8%B2%B7%E3%81%A7%E3%81%8D%E3%82%8B%E9%80%9A%E8%B2%A8%E3%81%AF')
BTCBOX_BOOK_SOURCE = ('https://support.btcbox.co.jp/hc/ja/articles/900002464566--'
                      '%E3%81%8B%E3%82%93%E3%81%9F%E3%82%93%E5%A3%B2%E8%B2%B7-%E3%81%A8-'
                      '%E5%8F%96%E5%BC%95%E6%89%80-%E3%81%AE%E9%81%95%E3%81%84%E3%81%AF')
BITBANK_ID = '1010801024625'
BITBANK_SPOT = 'https://bitbank.cc/guide/pair'
BITBANK_MARKETS = ('BTC XRP LTC ETH MONA BCC XLM QTUM BAT OMG XYM LINK BOBA POL DOT DOGE ASTR ADA AVAX AXS '
                   'FLR SAND APE GALA CHZ OAS MANA GRT RENDER BNB ARB OP DAI KLAY IMX MASK SOL CYBER TRX LPT ATOM SUI SKY').split()
OSL_ID = '3010001185935'
OSL_SPOT = 'https://www.osl.com/jp/public/cdn/pdf/torihikikingaku.pdf?ts=1772650732377#page=2'
OSL_DEALER = ('BTC', 'ETH', 'DAI', 'ETC', 'ADA')
CUSTODIEM_ID = '7010401115356'
CUSTODIEM_HALT = ('https://support.custodiem.com/hc/ja/articles/19334744763021-'
                  '%E6%9A%97%E5%8F%B7%E8%B3%87%E7%94%A3%E3%81%AE%E5%8F%96%E5%BC%95-'
                  '%E5%A3%B2%E5%8D%B4%E3%81%AF%E3%81%A7%E3%81%8D%E3%81%BE%E3%81%99%E3%81%8B')
CUSTODIEM_REPORTED = 'BTC ETH BCH XRP BAT LTC FTT SOL DOT ENJ OMG DOGE AVAX MKR'.split()
OKJ_ID = '8030001122337'
OKJ_SPOT = 'https://assets.okj.com/support/doc/clause/1791508740165.pdf'
OKJ_MARKETS = ('BTC BCH ETH ETC LTC XRP LSK OKB IOST ENJ BAT TRX QTUM PLT AVAX XLM ADA DEP DOT ZIL XTZ EFI '
               'SAND SHIB POL DAI FIL ARB ASTR FNCT OAS SUI MASK KAIA DOGE APT SOL APE MKR OP NEO GRAM IOTX '
               'PEPE BNB SEI TRUMP LINK SKY MEME GMT BERA HBAR CC NIGHT').split()
OKJ_OTC = {'BTC', 'ETH', 'CC'}
COINESTATE_ID = '8020001084891'
COINESTATE_SPOT = ('https://coinestate.co.jp/static/resource/'
                   'service_manual_of_crypto_assets_spot_trading_document_delivered_prior_to_conclusion_of_a_contract_ja.pdf'
                   '?v=20260108#page=8')
COINESTATE_OAS_END = 'https://www.coinestate.co.jp/notification_public/351'
COINESTATE_DEALER = 'BTC ETH XRP BCH XLM DOT LTC SHIB ADA AVAX BNB DOGE PEPE POL SOL TRX ARB LINK HBAR SUI'.split()
COINTRADE_ID = '4010401133641'
COINTRADE_SPOT = 'https://coin-trade.cc/assets/pdf/about/rule/rule20261007.pdf#page=10'
COINTRADE_DEALER = 'BTC LTC XRP ETH BCH ADA DOT XTZ AVAX HBAR POL NEAR ZPG ZPGAG ZPGPT SOL ATOM ARB OP BNB GRAM ALGO SUI IOTX SVL XDC'.split()
BACKSEAT_ID = '4010001192022'
BACKSEAT_SPOT = 'https://www.backseat-exchange.com/policy/a2-crypt-trading-instructions'
BACKSEAT_ASSETS = 'https://www.backseat-exchange.com/policy/a5-crypt-assets-handled'
BACKSEAT_HOURS = 'https://www.backseat-exchange.com/2026news/info2026112701'
BACKSEAT_MODES = {'BTC': ['otc'], 'ETH': ['otc'], 'ADA': ['order_book', 'otc'],
                  'NIDT': ['dealer', 'order_book', 'otc']}
LASER_ID = '3010601063904'
LASER_SPOT = 'https://www.laserdigital.com/docs/ldj-crypto-asset-trading-guide-ja#page=9'
LASER_LAUNCH = 'https://www.laserdigital.com/japan/announcements/laser-digital-japan-launches-otc-trading-service'
LASER_ASSETS = ('BTC', 'ETH', 'XRP', 'BCH', 'LTC', 'SHIB')
GARAGE_ID = '6011001124112'
GARAGE_PRO_PAUSE = 'https://cryptogarage.co.jp/news/20260909/'
GARAGE_SERVICES = 'https://cryptogarage.co.jp/about/'
HASHKEY_JP_ID = '3010401136678'
HASHKEY_JP_SPOT = 'https://www.tokyohash.jp/'
COINHUB_ID = '2010601046190'
COINHUB_ATM = 'https://coinhub.co.jp/en/'
MONEYPARTNERS_ID = '6010401075907'
MONEYPARTNERS_DISCLOSURE = 'https://moneypartners.co.jp/docs/aboutus/disclosure_2024.pdf#page=5'
BINANCE_JP_ID = '9120001205916'
BINANCE_JP_ASSETS = 'https://www.binance.com/ja/legal/tokens-and-products'
BINANCE_JP_MARKETS = ('BTC ETC DOT QTUM ALGO ETH ADA ENJ SAND ASTR BCH BNB POL XLM ATOM XRP BAT FET XTZ AVAX LTC '
                      'DAI IOST LINK AXS CHZ DOGE JASMY ZIL SHIB SOL TRX ONT ARB HBAR NEAR OP IMX GALA GRT RENDER '
                      'MANA A FIL APE KAIA LSK WBTC THETA SUI CYBER MASK APT NEO TAO GRAM PEPE SEI IOTX NEIRO LPT '
                      'SKY TRUMP GIGGLE TRB MEME').split()
BINANCE_JP_NEW = {'TRB', 'GIGGLE', 'MEME'}
BINANCE_JP_LISTING = 'https://www.binance.com/ja/support/announcement/detail/11736f7eb40e480c9d35b93572f8ba4f'
BINANCE_JP_PAUSED = {'ATOM', 'ETC', 'RENDER', 'THETA', 'XTZ'}
BINANCE_JP_BOOK_PAUSE = 'https://www.binance.com/ja/support/announcement/detail/95b56ef80213461aaf0a06098a8a1cb6'
BINANCE_JP_BTC_BOOKS = set('ADA ARB AVAX BCH DOT ETH FET FIL LINK LTC NEAR SOL SUI WBTC XRP'.split())
BINANCE_JP_BTC_RULES = 'https://www.binance.com/ja/support/announcement/detail/86fee8f6a3c24a91a584d60c84962e83'

# The operator's current regulated product disclosure can be newer than the FSA snapshot.
SUPPLEMENTAL_ASSETS = {
    'SHX': dict(name='ストロングホールド', operator_id=BITTRADE_ID, reviewed_at='2026-12-03', source_url=BITTRADE_SPOT),
}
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
COINCHECK_POL_IDENTITY = 'https://coincheck.com/ja/article/593?category_id=28'
COINCHECK_ONRAMP = 'https://faq.coincheck.com/answer/68756c1cda9d91b9b6ed6ae0/'
COINCHECK_SPOT_END = 'https://corporate.coincheck.com/news/E_wqVjoR'
COINCHECK_END = '2026-12-10T14:00:00+09:00'
COINCHECK_ENDING = {'GRT', 'IMX', 'LSK', 'MANA', 'MASK', 'SAND'}
COINCHECK_DEALER = set(('BTC ETH ETC LSK XRP LTC BCH MONA XLM IOST SAND DOT FNCT CHZ LINK SOL '
                       'IMX APE AXS WBTC AVAX SHIB BRIL DOGE PEPE MASK MANA GRT FPL TRX SUI ZPG NAC').split())
COINCHECK_ORDER_BOOK = set(('BTC BRIL MONA WBTC LSK FNCT ETC ETH XRP SHIB XEM IOST AVAX BCH IMX CHZ '
                           'DOGE PEPE MASK MANA GRT FPL SOL TRX SUI').split())

# Individual account eligibility is checked separately from a reported asset.
RETAIL_ACCOUNT_DEC_05 = {
    (MERCOIN_ID, None): 'https://help.jp.mercari.com/guide/articles/1336/',
    (DIGIASSET_ID, None): DIGIASSET_SPOT,
}
RETAIL_ACCOUNT = {
    (COINCHECK_ID, None): 'https://faq.coincheck.com/answer/6886c199d5225ee0cf695a6a/',
    ('2011101068824', None): 'https://bitflyer.com/ja-jp/trading-requirements',
    ('7011001113188', None): 'https://coin.z.com/jp/corp/guide/flow/',
    (BITBANK_ID, None): 'https://support.bitbank.cc/hc/ja/articles/360005259814',
    (BITTRADE_ID, None): 'https://www.bittrade.co.jp/support/account-instruction/',
    (SBI_ID, 'VCTRADE'): 'https://www.sbivc.co.jp/account-guide',
    (COINTRADE_ID, None): 'https://support.coin-trade.cc/hc/ja/articles/900002847643',
    (ZAIF_ID, None): 'https://zaif.jp/terms_commencement_standards',
    (OKJ_ID, None): 'https://support.okj.com/hc/ja/articles/59000157007641',
    (COINESTATE_ID, None): ('https://www.coinestate.co.jp/static/resource/'
                           'crypto_assets_spot_trading_service_terms_and_conditions_ja.pdf?v=20260612#page=3'),
    (SBLOX_ID, None): 'https://support.sblox.jp/hc/ja/articles/40769982254233',
    (RAKUTEN_ID, None): 'https://www.rakuten-wallet.co.jp/start/signup-guide-jpki.html',
    (BTCBOX_ID, None): 'https://support.btcbox.co.jp/hc/ja/articles/360000236801',
    (BINANCE_JP_ID, None): 'https://www.binance.com/ja/support/faq/detail/360027287111',
    (BACKSEAT_ID, None): 'https://www.backseat-exchange.com/rules/a4-solicitation-and-start-transaction-standard',
    **RETAIL_ACCOUNT_DEC_05,
}


def retail_evidence(notices, reported):
    full_stops = {'cutoff_passed', 'custody_only', 'delisted', 'spot_paused'}
    blocked = {(row['operator_id'], row.get('service'), row['symbol'])
               for row in notices if row['state'] in full_stops}
    documented = {}
    for row in notices:
        operator, service, symbol = row['operator_id'], row.get('service'), row['symbol']
        key = (operator, service)
        if (key not in RETAIL_ACCOUNT or (operator, service, symbol) in blocked or row.get('restricted')
                or row.get('institutional_only') or row['state'] != 'spot_modes_listed'):
            continue
        if {'dealer', 'order_book', 'brokered_dealer'}.intersection(row.get('modes', ())):
            row['retail_account_source_url'] = RETAIL_ACCOUNT[key]
            row['retail_account_reviewed_at'] = '2026-12-05' if key in RETAIL_ACCOUNT_DEC_05 else '2026-12-04'
            documented.setdefault(operator, set()).add(symbol)
    pairs = sum(len(symbols & reported.get(operator, set())) for operator, symbols in documented.items())
    return dict(documented_reported_pairs=pairs, reported_pairs=sum(map(len, reported.values())),
                documented_symbols=len(set().union(*documented.values())),
                by_operator={operator: len(symbols) for operator, symbols in sorted(documented.items())})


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
    {'symbol': 'MATIC', 'operator_id': COINCHECK_ID, 'state': 'uses_pol',
     'date': None, 'reviewed_at': '2026-12-04', 'source_url': COINCHECK_POL_IDENTITY},
    {'symbol': 'POL', 'operator_id': COINCHECK_ID, 'service': 'Coincheck OnRamp', 'state': 'spot_modes_listed',
     'modes': ['onramp'], 'restricted': True, 'date': None, 'reviewed_at': '2026-12-04',
     'source_url': COINCHECK_ONRAMP},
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
    *({'symbol': symbol, 'operator_id': SBI_ID, 'service': 'BITPOINT', 'state': 'delisted',
       'date': BITPOINT_DELIST_AT, 'reviewed_at': '2026-12-04', 'source_url': BITPOINT_DELIST}
      for symbol in BITPOINT_DELISTED),
    *({'symbol': symbol, 'operator_id': MERCOIN_ID, 'state': 'spot_modes_listed',
       'modes': ['dealer'], 'date': None, 'reviewed_at': '2026-12-03', 'source_url': MERCOIN_SPOT}
      for symbol in ('BTC', 'ETH', 'XRP')),
    *({'symbol': symbol, 'operator_id': MERCOIN_ID, 'state': 'spot_modes_listed',
       'modes': ['brokered_dealer'], 'date': None, 'reviewed_at': '2026-12-03',
       'source_url': MERCOIN_SPOT} for symbol in sorted(MERCOIN_BROKERED)),
    *({'symbol': symbol, 'operator_id': RAKUTEN_ID, 'state': 'spot_modes_listed',
       'modes': ['dealer'], 'date': None, 'reviewed_at': '2026-12-03', 'source_url': RAKUTEN_SPOT}
      for symbol in RAKUTEN_DEALER),
    *({'symbol': symbol, 'operator_id': ZAIF_ID, 'state': 'spot_modes_listed',
       'modes': [mode for mode, market in (('dealer', ZAIF_DEALER), ('order_book', ZAIF_ORDER_BOOK)) if symbol in market],
       'date': '2026-12-25' if symbol in ZAIF_DELIST_SYMBOLS else '2026-02-04',
       'reviewed_at': '2026-12-27' if symbol in ZAIF_DELIST_SYMBOLS else '2026-12-03',
       'source_url': ZAIF_DELIST if symbol in ZAIF_DELIST_SYMBOLS else ZAIF_SPOT,
       **({'paused_modes':['dealer']} if symbol in ZAIF_DEALER_PAUSED else {})}
      for symbol in sorted(ZAIF_DEALER | ZAIF_ORDER_BOOK)),
    *({'symbol': symbol, 'operator_id': SBLOX_ID, 'state': 'spot_modes_listed',
       'modes': ['dealer'], 'date': None, 'reviewed_at': '2026-12-03', 'source_url': SBLOX_SPOT}
      for symbol in SBLOX_DEALER),
    *({'symbol': symbol, 'operator_id': GAIA_ID, 'service': 'BTM', 'state': 'spot_modes_listed',
       'modes': ['cash_machine'], 'date': None, 'reviewed_at': '2026-12-03', 'source_url': GAIA_SPOT}
      for symbol in GAIA_ASSETS),
    *({'symbol': symbol, 'operator_id': GAIA_ID, 'state': 'web_exchange_paused',
       'date': '2026-12-02', 'reviewed_at': '2026-12-03', 'source_url': GAIA_PAUSE}
      for symbol in GAIA_ASSETS),
    *({'symbol': symbol, 'operator_id': BITTRADE_ID, 'state': 'spot_modes_listed',
       'modes': [mode for mode, market in (('dealer', BITTRADE_DEALER), ('order_book', BITTRADE_ORDER_BOOK))
                 if symbol in market],
       'date': '2026-12-01', 'reviewed_at': '2026-12-03', 'source_url': BITTRADE_SPOT}
      for symbol in sorted(BITTRADE_DEALER | BITTRADE_ORDER_BOOK)),
    *({'symbol': symbol, 'operator_id': DIGIASSET_ID, 'state': 'spot_modes_listed',
       'modes': ['dealer'], 'date': None, 'reviewed_at': '2026-12-03', 'source_url': DIGIASSET_SPOT}
      for symbol in DIGIASSET_DEALER),
    {'symbol': 'BTC', 'operator_id': DIGIASSET_ID, 'state': 'spot_modes_listed', 'modes': ['otc'],
     'institutional_only': True, 'date': '2026-05-26', 'reviewed_at': '2026-12-04',
     'source_url': DIGIASSET_BTC, 'eligibility_source_url': DIGIASSET_BTC},
    *({'symbol': symbol, 'operator_id': BTCBOX_ID, 'state': 'spot_modes_listed',
       'modes': [mode], 'date': None, 'reviewed_at': '2026-12-04', 'source_url': source,
       **(dict(limit_order_only_source=BTCBOX_LIMITS) if mode == 'order_book' else {})}
      for mode, source, symbols in (
          ('dealer', BTCBOX_DEALER_SOURCE, ('BTC', 'ETH', 'DOGE', 'DOT', 'TRX')),
          ('order_book', BTCBOX_BOOK_SOURCE, ('BTC', 'BCH', 'LTC', 'ETH')),
      ) for symbol in symbols),
    *({'symbol': symbol, 'operator_id': BITBANK_ID, 'state': 'spot_modes_listed',
       'modes': ['dealer', 'order_book'], 'date': None, 'reviewed_at': '2026-12-03', 'source_url': BITBANK_SPOT}
      for symbol in BITBANK_MARKETS),
    *({'symbol': symbol, 'operator_id': OSL_ID, 'state': 'spot_modes_listed',
       'modes': ['dealer', 'otc'] if symbol == 'DAI' else ['dealer'],
       'date': None, 'reviewed_at': '2026-12-03', 'source_url': OSL_SPOT}
      for symbol in OSL_DEALER),
    *({'symbol': symbol, 'operator_id': CUSTODIEM_ID, 'state': 'spot_paused',
       'date': None, 'reviewed_at': '2026-12-03', 'source_url': CUSTODIEM_HALT}
      for symbol in CUSTODIEM_REPORTED),
    *({'symbol': symbol, 'operator_id': OKJ_ID, 'state': 'spot_modes_listed',
       'modes': ['dealer'] + ([] if symbol == 'PLT' else ['order_book']) + (['otc'] if symbol in OKJ_OTC else []),
       'date': '2026-10-13', 'reviewed_at': '2026-12-03', 'source_url': OKJ_SPOT}
      for symbol in OKJ_MARKETS),
    *({'symbol': symbol, 'operator_id': COINESTATE_ID, 'state': 'spot_modes_listed', 'modes': ['dealer'],
       'date': None, 'reviewed_at': '2026-12-03', 'source_url': COINESTATE_SPOT}
      for symbol in COINESTATE_DEALER),
    {'symbol': 'OAS', 'operator_id': COINESTATE_ID, 'state': 'delisted',
     'date': '2026-10-30', 'reviewed_at': '2026-12-03', 'source_url': COINESTATE_OAS_END},
    *({'symbol': symbol, 'operator_id': COINTRADE_ID, 'state': 'spot_modes_listed', 'modes': ['dealer'],
       'date': None, 'reviewed_at': '2026-12-03', 'source_url': COINTRADE_SPOT}
      for symbol in COINTRADE_DEALER),
    *({'symbol': symbol, 'operator_id': BACKSEAT_ID, 'state': 'spot_modes_listed', 'modes': modes,
       'date': None, 'reviewed_at': '2026-12-03', 'source_url': BACKSEAT_SPOT}
      for symbol, modes in BACKSEAT_MODES.items()),
    {'symbol': 'XRP', 'operator_id': BACKSEAT_ID, 'state': 'not_in_spot_disclosure',
     'date': None, 'reviewed_at': '2026-12-04', 'source_url': BACKSEAT_ASSETS},
    *({'symbol': symbol, 'operator_id': LASER_ID, 'state': 'spot_modes_listed', 'modes': ['otc'],
       'institutional_only': True, 'date': None, 'reviewed_at': '2026-12-03',
       'source_url': LASER_SPOT, 'eligibility_source_url': LASER_LAUNCH}
      for symbol in LASER_ASSETS),
    *({'symbol': symbol, 'operator_id': GARAGE_ID, 'state': 'institutional_provider',
       'date': None, 'reviewed_at': '2026-12-04', 'source_url': GARAGE_SERVICES}
      for symbol in ('ADA', 'AVAX', 'BTC', 'DAI', 'ETH', 'MATIC', 'SAND', 'SOL')),
    {'symbol': 'JMY', 'operator_id': BITTRADE_ID, 'state': 'uses_jasmy',
     'date': None, 'reviewed_at': '2026-12-04', 'source_url': BITTRADE_SPOT},
    {'symbol': 'L-BTC', 'operator_id': GARAGE_ID, 'service': 'SETTLENET Pro', 'state': 'spot_paused',
     'date': '2026-09-09', 'reviewed_at': '2026-12-03', 'source_url': GARAGE_PRO_PAUSE},
    *({'symbol': symbol, 'operator_id': HASHKEY_JP_ID, 'state': 'spot_modes_listed', 'modes': ['otc'],
       'date': None, 'reviewed_at': '2026-12-03', 'source_url': HASHKEY_JP_SPOT}
      for symbol in ('BTC', 'ETH')),
    {'symbol': 'BTC', 'operator_id': COINHUB_ID, 'state': 'atm_locations_unverified',
     'date': None, 'reviewed_at': '2026-12-03', 'source_url': COINHUB_ATM},
    {'symbol': 'BTC', 'operator_id': MONEYPARTNERS_ID, 'state': 'not_started_in_disclosure',
     'date': '2024-03-31', 'reviewed_at': '2026-12-03', 'source_url': MONEYPARTNERS_DISCLOSURE},
    *({'symbol': symbol, 'operator_id': BINANCE_JP_ID, 'state': 'spot_modes_listed',
       'modes': ['dealer', 'order_book'], 'date': '2026-06-26', 'reviewed_at': '2026-12-03',
       'source_url': BINANCE_JP_LISTING} for symbol in sorted(BINANCE_JP_NEW)),
    *({'symbol': symbol, 'operator_id': BINANCE_JP_ID, 'state': 'spot_modes_listed',
       'modes': ['order_book'], 'quote_asset': 'BTC', 'date': '2026-11-19', 'reviewed_at': '2026-12-05',
       'source_url': BINANCE_JP_BTC_RULES} for symbol in sorted(BINANCE_JP_BTC_BOOKS)),
    *({'symbol': symbol, 'operator_id': BINANCE_JP_ID, 'state': 'order_book_paused',
       'date': '2026-10-30', 'reviewed_at': '2026-12-03', 'source_url': BINANCE_JP_BOOK_PAUSE}
      for symbol in sorted(BINANCE_JP_PAUSED)),
    *({'symbol': symbol, 'operator_id': BINANCE_JP_ID, 'state': 'modes_unverified',
       'date': None, 'reviewed_at': '2026-12-03', 'source_url': BINANCE_JP_ASSETS}
      for symbol in sorted(set(BINANCE_JP_MARKETS) - BINANCE_JP_NEW - BINANCE_JP_PAUSED - BINANCE_JP_BTC_BOOKS)),
)

SPOT_CUTOFFS = {
    **{(COINCHECK_ID, None, symbol): (COINCHECK_END, COINCHECK_SPOT_END)
       for symbol in COINCHECK_ENDING},
    **{(MERCOIN_ID, None, symbol): (MERCOIN_END, MERCOIN_BROKERAGE_END)
       for symbol in MERCOIN_ENDING},
    **{(SBI_ID, 'BITPOINT', symbol): (BITPOINT_END, BITPOINT_CLOSURE) for symbol in BITPOINT_DEALER},
    **{(BITTRADE_ID, None, symbol): (BITTRADE_END, BITTRADE_MODE_END) for symbol in BITTRADE_ENDING},
}


# Future dates are announced cutoffs, not confirmation that a service ended.
# After the announced cutoff conservative access counts drop the mode until
# fresh evidence establishes its status again.
PLANNED_MODE_ENDS = {
    **{(ZAIF_ID, None, symbol): {'order_book': '2027-01-22T13:00:00+09:00'}
       for symbol in ZAIF_DELIST_SYMBOLS},
    (ZAIF_ID, None, 'SKEB'): {'dealer': '2027-01-21T15:00:00+09:00',
                             'order_book': '2027-01-22T13:00:00+09:00'},
    **{(BITTRADE_ID, None, symbol): {'dealer': '2027-01-20T15:00:00+09:00',
                                    'order_book': '2027-01-20T15:00:00+09:00'}
       for symbol in ('COT', 'XYM')},
}


def current_spot_notice(notice, now):
    key = notice['operator_id'], notice.get('service'), notice['symbol']
    row = dict(notice)
    if 'modes' not in row:
        return row
    if key in SPOT_CUTOFFS:
        cutoff, source = SPOT_CUTOFFS[key]
        row.update(scheduled_end=cutoff, schedule_source_url=source)
        if notice['operator_id'] == BITTRADE_ID:
            row['ending_modes'] = [BITTRADE_ENDING[notice['symbol']]]
        if now >= datetime.fromisoformat(cutoff):
            remaining = [mode for mode in row['modes'] if mode not in row.get('ending_modes', row['modes'])]
            if remaining: row['modes'] = remaining
            else: row.pop('modes'); row.update(state='cutoff_passed',source_url=source)
    if key in PLANNED_MODE_ENDS:
        source = ZAIF_DELIST if notice['operator_id'] == ZAIF_ID else BITTRADE_DELIST
        schedule = PLANNED_MODE_ENDS[key]
        row.update(planned_mode_ends=schedule, planned_mode_source_url=source)
        if 'modes' in row:
            remaining = [mode for mode in row['modes'] if mode not in schedule or now < datetime.fromisoformat(schedule[mode])]
            if remaining: row['modes'] = remaining
            else: row.pop('modes'); row.update(state='cutoff_passed',source_url=source)
    return row
