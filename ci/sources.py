"""Exact endpoints cleared for collection, analysis and publication."""
from urllib.parse import urlsplit
from ci.operators import BINANCE_JP_LISTING

FSA = 'https://www.fsa.go.jp/menkyo/menkyoj/kasoutuka.xlsx'
STALE_BLOCKS = 'https://raw.githubusercontent.com/bitcoin-data/stale-blocks/refs/heads/master/stale-blocks.csv'

BIT_PRIMITIVE = 'https://github.com/Bit-Primitive/open-data/releases/download/2026-10-22/'
ETH_FEES = BIT_PRIMITIVE + 'ethereum-transaction-fees-sample.parquet'
SOL_PRICES = BIT_PRIMITIVE + 'solana-onchain-token-prices-sample.parquet'

MAKETO = 'https://raw.githubusercontent.com/Maketocom/bitcoin-historical-returns/refs/heads/main/bitcoin_daily_prices.csv'
BTC_CHART_FALLBACK = 'https://thebitcointm.com/api/bitcoin/price/daily'

VERO = 'https://gitlab.com/bitcoinvero/bitcoinvero-data/-/raw/v2.0.0/data/onchain_daily.csv'

SOURCES = {
    VERO: dict(publisher='BitcoinVero / Kirill Kiselev', title='BitcoinVero daily UTXO dataset v2.0.0',
        terms='https://bitcoinvero.com/data/v2.0.0/', license='CC BY 4.0', reviewed_at='2026-12-02',
        scope='Price-independent daily UTXO observations. Final partial day excluded.'),
    MAKETO: dict(publisher='Maketo', title='Bitcoin Historical Prices and Returns',
        terms='https://github.com/Maketocom/bitcoin-historical-returns#licence-and-credit',
        license='CC BY 4.0', reviewed_at='2026-12-02',
        scope='Historical BTC/USD candles only. Commercial reuse expressly granted with credit.'),
    BTC_CHART_FALLBACK: dict(publisher='The Bitcoin Time Machine', title='Closed UTC daily BTC/USD prices',
        terms='https://thebitcointm.com/follow', attribution='https://thebitcointm.com/',
        license='CC BY 4.0', reviewed_at='2026-12-23',
        scope='Chart-only fallback on availability failure of the primary Maketo record. Unobserved, forward-filled and unclosed days excluded. Not used in research, market cap or signal outcomes.'),
    FSA: {
        'publisher': '金融庁 / Japan Financial Services Agency',
        'title': '暗号資産交換業者登録一覧',
        'terms': 'https://www.fsa.go.jp/rules/',
        'license': 'PDL 1.0',
        'reviewed_at': '2026-12-02',
        'scope': 'Registry facts; operator names and listed asset identifiers, normalized and attributed.',
    },
    STALE_BLOCKS: {
        'publisher': 'bitcoin-data contributors',
        'title': 'Bitcoin stale blocks',
        'terms': 'https://github.com/bitcoin-data/stale-blocks/blob/master/LICENSE-DATA',
        'license': 'CC0 1.0',
        'reviewed_at': '2026-12-02',
        'scope': 'Observed stale block records, excluding address or transaction inference.',
    },
}

for _url, _title in (
    (ETH_FEES, 'Ethereum transaction fees sample'),
    (SOL_PRICES, 'Solana on-chain token prices sample'),
):
    SOURCES[_url] = dict(publisher='Bit Primitive', title=_title,
        terms='https://github.com/Bit-Primitive/open-data/blob/main/LICENSE',
        license='CC BY 4.0', reviewed_at='2026-12-02',
        scope='Frozen sample; publish derived aggregates with attribution and coverage caveat.')


def require_approved(url):
    endpoint = urlsplit(url)
    if endpoint.scheme != 'https' or url not in SOURCES:
        raise ValueError('Source has not been cleared for commercial collection')

KEYHOLE_PAGE = 'https://cryptokeyhole.com'
# Exact free first-party indices observed on 2026-12-02.
# Migration aliases and ambiguous ticker matches require separate identity evidence.
KEYHOLE_PRICE_SYMBOLS = (
    'ADA', 'ALGO', 'APE', 'APT', 'ARB', 'ATOM', 'AVAX', 'AXS', 'BAT',
    'BCH', 'BNB', 'CHZ', 'CYBER', 'DOGE', 'DOT', 'ENJ', 'ETC', 'ETH',
    'FET', 'FIL', 'GALA', 'GRT', 'HBAR', 'IMX', 'JASMY', 'KAIA', 'LINK', 'LPT', 'LTC',
    'MANA', 'MASK', 'MNT', 'NEAR', 'NEO', 'NIGHT', 'OKB', 'ONT', 'OP', 'PEPE', 'POL', 'RENDER',
    'SAND', 'SEI', 'SHIB', 'SKY', 'SOL', 'SUI', 'TAO', 'THETA', 'TON', 'TRUMP', 'TRX',
    'WBTC', 'XLM', 'XRP', 'XTZ', 'ZIL',
)
KEYHOLE_NETWORKS = {
    'ETH': 'CryptoKeyhole Ethereum archive node',
    'BCH': 'CryptoKeyhole Bitcoin Cash node',
    'DOGE': 'CryptoKeyhole Dogecoin node',
    'LTC': 'CryptoKeyhole Litecoin node',
}
KEYHOLE_NATIVE_BTC = {'addresses.ActiveCount': 'addresses', 'transactions.Count': 'transactions', 'fees.VolumeSum': 'BTC'}
KEYHOLE_FEES = {'BTC': 'fees.VolumeSum', **{symbol: symbol.lower() + '.FeesTotal' for symbol in KEYHOLE_NETWORKS}}
KEYHOLE_TOKEN_SYMBOLS = ('APE', 'AXS', 'BAT', 'FET', 'GALA', 'GRT', 'IMX', 'JASMY', 'LINK', 'MANA',
                         'MASK', 'MNT', 'PEPE', 'POL', 'SAND', 'SHIB', 'SKY', 'WBTC')
KEYHOLE_TOKENS = {symbol: 'CryptoKeyhole Ethereum archive node' +
                  (' (LINK token transfers)' if symbol == 'LINK' else '') for symbol in KEYHOLE_TOKEN_SYMBOLS}
KEYHOLE_TOKEN_METRICS = tuple(symbol.lower() + '.' + metric for symbol in KEYHOLE_TOKENS
                             for metric in ('ActiveAddresses', 'TransferCount'))
KEYHOLE_SUPPLY = {
    'ARB': ('CryptoKeyhole supply and valuation', 'arb_circulating'),
    'ETH': (KEYHOLE_NETWORKS['ETH'], 'eth_total'),
    **{symbol: (KEYHOLE_NETWORKS[symbol], 'issued_pow') for symbol in ('BCH', 'DOGE', 'LTC')},
    **{symbol: ('CryptoKeyhole Ethereum archive node', 'token_ex_burn') for symbol in KEYHOLE_TOKENS},
}
KEYHOLE_SUPPLY_METRICS = tuple(symbol.lower() + '.CirculatingSupply' for symbol in KEYHOLE_SUPPLY)
KEYHOLE_NETWORK = (
    *(symbol.lower() + '.' + metric for symbol in KEYHOLE_NETWORKS for metric in ('TransactionCount', 'ActiveAddresses', 'FeesTotal')),
    *KEYHOLE_SUPPLY_METRICS, *KEYHOLE_TOKEN_METRICS,
)
KEYHOLE_CAP_GROUPS = {
    'CryptoKeyhole supply and valuation': (
        'ADA', 'ALGO', 'ARB', 'ATOM', 'AVAX', 'BNB', 'DASH', 'DOT', 'ETC', 'FIL',
        'HBAR', 'NEAR', 'SOL', 'SUI', 'TAO', 'THETA', 'TRX', 'XLM', 'XRP',
        'XTZ',
    ),
    'CryptoKeyhole price index': (
        'APE', 'AXS', 'BAT', 'FET', 'GALA', 'GRT', 'IMX', 'JASMY', 'LINK', 'MANA',
        'MASK', 'MNT', 'PEPE', 'POL', 'SAND', 'SHIB', 'SKY', 'WBTC',
    ),
    'CryptoKeyhole Bitcoin Cash node': (
        'BCH',
    ),
    'CryptoKeyhole Dogecoin node': (
        'DOGE',
    ),
    'CryptoKeyhole Ethereum archive node': (
        'ETH',
    ),
    'CryptoKeyhole Litecoin node': (
        'LTC',
    ),
}
KEYHOLE_CAPS = {symbol: method for method, members in KEYHOLE_CAP_GROUPS.items() for symbol in members}
KEYHOLE = {
    metric: f'{KEYHOLE_PAGE}/api/v1/series?metric={metric}&interval=24h&limit=20000'
    for metric in (*(symbol.lower() + '.PriceUSD' for symbol in KEYHOLE_PRICE_SYMBOLS),
                   *(symbol.lower() + '.MarketCapUSD' for symbol in KEYHOLE_CAPS), *KEYHOLE_NETWORK, *KEYHOLE_NATIVE_BTC)
}
for _metric, _url in KEYHOLE.items():
    _chain = 'btc' if _metric in KEYHOLE_NATIVE_BTC else _metric.split('.')[0]
    _checked = '2026-12-04' if _metric in {*KEYHOLE_FEES.values(), *KEYHOLE_TOKEN_METRICS, *KEYHOLE_SUPPLY_METRICS} else '2026-12-03' if _metric in KEYHOLE_NATIVE_BTC else '2026-12-02'
    SOURCES[_url] = dict(publisher='CryptoKeyhole', title=_metric,
        terms=KEYHOLE_PAGE + '/methodology/#license-and-reuse',
        license='CC BY 4.0', reviewed_at=_checked,
        scope='Free first-party index or archive-node series; no raw exchange data.',
        attribution=f'{KEYHOLE_PAGE}/charts/{_chain}/?metric={_metric}')

ECB_FX = 'https://www.ecb.europa.eu/stats/eurofxref/eurofxref-hist-90d.xml'
FSA_NEWS = 'https://www.fsa.go.jp/fsaNewsListAll_rss2.xml'
FSA_EN_NEWS = 'https://www.fsa.go.jp/fsaEnNewsList_rss2.xml'
SESC_ENFORCEMENT = 'https://www.fsa.go.jp/sescReportList_rss2.xml'
GMO_NEWS = 'https://coin.z.com/jp/news/feed/'
ZAIF_NEWS = 'https://corp.zaif.jp/info/rss.xml'
BTC_BULLETINS = 'https://bitcoincore.org/en/rss.xml'
STRATEGY_FILINGS = 'https://data.sec.gov/submissions/CIK0001050446.json'
BITMINER_ENFORCEMENT = 'https://bitminer.io/data/enforcement.json'
BITMINER_CREDIT = 'https://bitminer.io/ledger/enforcement/'
SOURCES[ECB_FX] = dict(publisher='European Central Bank', title='Euro foreign exchange reference rates',
    terms='https://www.ecb.europa.eu/stats/ecb_statistics/governance_and_quality_framework/html/usage_policy.en.html',
    license='ECB public statistics reuse policy', reviewed_at='2026-12-02',
    scope='Publish the unchanged constituent reference rates with credit; separate informational JPY estimate.')
SOURCES[FSA_NEWS] = dict(publisher='金融庁 / Japan Financial Services Agency', title='Financial Services Agency news feed',
    terms='https://www.fsa.go.jp/rules/', license='PDL 1.0', reviewed_at='2026-12-02',
    scope='Publication metadata and original bilingual descriptions for crypto-related official notices.')
SOURCES[FSA_EN_NEWS] = dict(SOURCES[FSA_NEWS], title='Financial Services Agency English news feed',
    attribution='https://www.fsa.go.jp/en/rss.html')
SOURCES[SESC_ENFORCEMENT] = dict(SOURCES[FSA_NEWS],
    publisher='証券取引等監視委員会 / Securities and Exchange Surveillance Commission',
    title='SESC enforcement recommendations feed', attribution='https://www.fsa.go.jp/sesc/news/rss.html')
for _feed, _publisher, _listing in (
    (GMO_NEWS, 'GMOコイン / GMO Coin', 'https://coin.z.com/jp/news/'),
    (ZAIF_NEWS, 'Zaif', 'https://corp.zaif.jp/info'),
):
    SOURCES[_feed] = dict(publisher=_publisher, title='Official announcement index', terms=_listing,
        license='Public RSS publication facts only', reviewed_at='2026-12-11',
        scope='Official announcement links and factual publication timestamps from the public feed. Published display text is original; no publisher headlines, body text, images, or trading data are copied.',
        attribution=_listing)
SOURCES[STRATEGY_FILINGS] = dict(publisher='SEC EDGAR / Strategy Inc', title='Official Strategy Inc submission history',
    terms='https://www.sec.gov/search-filings/edgar-application-programming-interfaces', license='Public EDGAR filing metadata',
    reviewed_at='2026-12-20', attribution='https://www.sec.gov/edgar/browse/?CIK=1050446',
    scope='Issuer, form number, acceptance time and filing link only, with original descriptions; no filing text or images redistributed.')
SOURCES[BITMINER_ENFORCEMENT] = dict(publisher='Bitminer.io', title='Bitminer.io enforcement ledger',
    terms='https://bitminer.io/standards/', license='CC BY 4.0 compilation and classifications',
    reviewed_at='2026-12-21', attribution=BITMINER_CREDIT,
    scope='Dates, classifications and links to US DOJ announcements only, with credit. Ledger dates do not establish an hour of publication.')
SOURCES[BTC_BULLETINS] = dict(publisher='Bitcoin Core', title='Bitcoin Core development and security bulletins',
    terms='https://github.com/bitcoin-core/bitcoincore.org/blob/master/LICENSE', license='MIT site repository; publication facts only',
    reviewed_at='2026-12-11', attribution='https://bitcoincore.org/en/',
    scope='Link, timestamp and public notice identifier. Software release announcements and bulletin text are excluded.')

# Factual publication metadata from official open-source release repositories.
RELEASE_REPOSITORIES = {
    'ADA': 'IntersectMBO/cardano-node',
    'ALGO': 'algorand/go-algorand',
    'APT': 'aptos-labs/aptos-core',
    'ARB': 'OffchainLabs/nitro',
    'ASTR': 'AstarNetwork/Astar',
    'ATOM': 'cosmos/gaia',
    'AVAX': 'ava-labs/avalanchego',
    'AXS': 'ronin-chain/ronin',
    'BERA': 'berachain/beacon-kit',
    'BCH': 'bitcoin-cash-node/bitcoin-cash-node',
    'BNB': 'bnb-chain/bsc',
    'BOBA': 'bobanetwork/boba',
    'BSV': 'bitcoin-sv/bitcoin-sv',
    'BTC': 'bitcoin/bitcoin',
    'CHZ': 'chiliz-chain/v2',
    'DOGE': 'dogecoin/dogecoin',
    'DOT': 'paritytech/polkadot-sdk',
    'ETC': 'etclabscore/core-geth',
    'ETH': 'ethereum/go-ethereum',
    'FET': 'fetchai/fetchd',
    'FIL': 'filecoin-project/lotus',
    'ELF': 'AElfProject/AElf',
    'FLR': 'flare-foundation/go-flare',
    'GRT': 'graphprotocol/graph-node',
    'HBAR': 'hiero-ledger/hiero-consensus-node',
    'MANA': 'decentraland/unity-explorer',
    'IMX': 'immutable/ts-immutable-sdk',
    'IOST': 'iost-official/go-iost',
    'IOTX': 'iotexproject/iotex-core',
    'KAIA': 'kaiachain/kaia',
    'L-BTC': 'ElementsProject/elements',
    'LINK': 'smartcontractkit/chainlink',
    'LPT': 'livepeer/go-livepeer',
    'LTC': 'litecoin-project/litecoin',
    'MNT': 'mantlenetworkio/mantle-v2',
    'MONA': 'monacoinproject/monacoin',
    'NEAR': 'near/nearcore',
    'NEO': 'neo-project/neo',
    'NIGHT': 'midnightntwrk/midnight-node',
    'OAS': 'oasysgames/oasys-validator',
    'ONT': 'ontio/ontology',
    'OP': 'ethereum-optimism/optimism',
    'POL': '0xPolygon/bor',
    'QTUM': 'qtumproject/qtum',
    'SEI': 'sei-protocol/sei-chain',
    'SOL': 'anza-xyz/agave',
    'SUI': 'MystenLabs/sui',
    'TAO': 'opentensor/subtensor',
    'THETA': 'thetatoken/theta-protocol-ledger',
    'TON': 'ton-blockchain/ton',
    'TRB': 'tellor-io/layer',
    'TRX': 'tronprotocol/java-tron',
    'XDC': 'XinFinOrg/XDPoSChain',
    'XCP': 'CounterpartyXCP/counterparty-core',
    'XLM': 'stellar/stellar-core',
    'XRP': 'XRPLF/rippled',
    'XYM': 'symbol/symbol',
    'ZIL': 'Zilliqa/zq2',
}
RELEASE_FEEDS = {
    symbol: f'https://api.github.com/repos/{repo}/releases?per_page=5'
    for symbol, repo in RELEASE_REPOSITORIES.items()
}
HOURLY_RELEASE_ASSETS = tuple(RELEASE_REPOSITORIES)
QUANTUM_PROPOSALS = {
    'BTC': ('https://api.github.com/repos/bitcoin/bips/commits?path=bip-0360.mediawiki&per_page=2', 'bitcoin/bips'),
    'ETH': ('https://api.github.com/repos/ethereum/EIPs/commits?path=EIPS/eip-8530.md&per_page=2', 'ethereum/EIPs'),
}
for _url, _repo in QUANTUM_PROPOSALS.values():
    SOURCES[_url] = dict(publisher=_repo, title='Post-quantum proposal revision history',
        terms='https://docs.github.com/en/site-policy/github-terms/github-terms-of-service#h-api-terms',
        license='Factual proposal revision metadata only', reviewed_at='2026-12-11',
        scope='Official commit URL and commit timestamp; no source code or proposal text redistributed.')
for _symbol, _url in RELEASE_FEEDS.items():
    SOURCES[_url] = dict(publisher=RELEASE_REPOSITORIES[_symbol], title=f'{_symbol} software releases',
        terms='https://docs.github.com/en/site-policy/github-terms/github-terms-of-service#h-api-terms',
        license='Factual public release metadata only', reviewed_at='2026-12-02',
        scope='Version identifiers, published timestamps and release links; release-note text and binaries are not republished.')

ZAIF_SNPT_LISTING = 'https://corp.zaif.jp/info/20241204_1'
SNPT_LISTED_AT = '2024-12-04T09:00:00+00:00'
SNPT_LISTING_REVIEWED_AT = '2026-12-02T13:51:09+00:00'
SOURCES[ZAIF_SNPT_LISTING] = dict(
    publisher='Zaif', title='SNPT spot listing confirmation',
    terms=ZAIF_SNPT_LISTING, license='Editorial citation of a public historical fact',
    reviewed_at='2026-12-02',
    scope='Confirmed listing date and time only. Venue text and pricing data are not reproduced.')

COINCHECK_NAC = 'https://corporate.coincheck.com/en/press/s1oKtyyd'
SBLOX_LISTING = ('https://support.sblox.jp/hc/ja/articles/'
                 '61489094334489-%E3%83%8A%E3%82%A4%E3%83%88-NIGHT-%E3%81%8A%E3%82%88%E3%81%B3'
                 '%E3%82%AB%E3%83%AB%E3%83%80%E3%83%8E-ADA-%E3%81%AE%E5%8F%96%E6%89%B1%E3%81%84'
                 '%E9%96%8B%E5%A7%8B%E3%81%AE%E3%81%8A%E7%9F%A5%E3%82%89%E3%81%9B')
SOURCES[SBLOX_LISTING] = dict(
    publisher='S.BLOX', title='ADA and Cardano-network NIGHT dealer launch',
    terms=SBLOX_LISTING, license='Editorial citation of public historical facts',
    reviewed_at='2026-12-03', scope='Confirmed spot opening date and network identity; no dealer quotes.')
COINCHECK_LISTINGS = {
    'NAC': ('2026-10-08', COINCHECK_NAC),
    'SOL': ('2025-12-11', 'https://coincheck.com/ja/article/682'),
    'TRX': ('2026-01-29', 'https://corporate.coincheck.com/news/66jDFyF4'),
    'SUI': ('2026-04-23', 'https://corporate.coincheck.com/news/6A22fKmO'),
}
for _symbol, (_day, _url) in COINCHECK_LISTINGS.items():
    SOURCES[_url] = dict(
        publisher='Coincheck', title=f'{_symbol} spot listing confirmation',
        terms=_url, license='Editorial citation of a public historical fact',
        reviewed_at='2026-12-03',
        scope='Confirmed listing date only. Planned auction times and market data are excluded.')

BINANCE_JP_TAO = 'https://www.binance.com/ja/support/announcement/detail/50f5a35ea8d9471da16081b8d7805fa4'
for _url, _assets in ((BINANCE_JP_LISTING, 'TRB, GIGGLE and MEME'), (BINANCE_JP_TAO, 'TAO')):
    SOURCES[_url] = dict(publisher='Binance Japan', title=f'{_assets} JPY spot openings',
        terms=_url, license='Editorial citation of publicly confirmed facts', reviewed_at='2026-12-12',
        scope='Spot opening date and publication time only. No exchange market data or article text.')

SBI_DMM_SPOT = 'https://www.sbivc.co.jp/newsview/xf-vj47pwq'
SBI_TON_SUI_SPOT = 'https://www.sbivc.co.jp/newsview/2avqyrpszh'
SBI_CC_BERA_SPOT = 'https://www.sbivc.co.jp/newsview/5xy0v1h_i'
SBI_APT_HBAR_ZPG_SPOT = 'https://www.sbivc.co.jp/newsview/bcp-t_8pw'
SBI_NEAR_SPOT = 'https://www.sbivc.co.jp/newsview/gz01389ddguj'
for _url, _assets in ((SBI_DMM_SPOT, '14 spot assets after the DMM Bitcoin transfer'),
                      (SBI_TON_SUI_SPOT, 'TON and SUI'), (SBI_CC_BERA_SPOT, 'Canton Coin and BERA'),
                      (SBI_APT_HBAR_ZPG_SPOT, 'APT, HBAR and ZPG'), (SBI_NEAR_SPOT, 'NEAR')):
    SOURCES[_url] = dict(publisher='SBI VC Trade', title=f'Spot opening: {_assets}', terms=_url,
        license='Editorial citation of publicly confirmed facts', reviewed_at='2026-12-12',
        scope='Official publication date, assets and spot opening only. No exchange market data or article text.')

GMO_MNT_NOTICE = 'https://coin.z.com/jp/news/2026/11/16771/'
SOURCES[GMO_MNT_NOTICE] = dict(
    publisher='GMO Coin', title='MNT spot listing confirmation',
    terms=GMO_MNT_NOTICE, license='Editorial citation of a public historical fact',
    reviewed_at='2026-12-03', scope='Confirmed spot opening date and notice publication date.')

BTC_ISSUANCE = KEYHOLE_PAGE + '/api/v1/series?metric=ckh.CumulativeIssued&interval=24h&limit=20000'
BTC_DAILY_VALUE = (KEYHOLE_PAGE + '/api/v1/series?metric=ckh.DailyIssuedSupplyMarketValueUSD'
                   '&interval=24h&start=1790985600&limit=20000')
BTC_BOUNDARY_QUOTE_TERMS = 'https://alternative.me/crypto/api/'
SOL_TURNOVER = 'https://api.alternative.me/v2/ticker/solana/'
MARKET_TICKERS = 'https://api.alternative.me/v2/ticker/?limit=0'
SOURCES[BTC_ISSUANCE] = dict(
    publisher='CryptoKeyhole', title='Bitcoin cumulative actual issuance (UTC daily)',
    terms=KEYHOLE_PAGE + '/methodology/#license-and-reuse', license='CC BY 4.0',
    reviewed_at='2026-12-03', scope='First-party Bitcoin Core-derived issuance, including lost coins.',
    attribution=KEYHOLE_PAGE + '/charts/btc/?metric=ckh.CumulativeIssued',
)
SOURCES[BTC_DAILY_VALUE] = dict(
    publisher='CryptoKeyhole · Data from Alternative.me', title='Bitcoin daily issued-supply market valuation',
    terms=KEYHOLE_PAGE + '/learn/bitcoin-market-cap/', license='CC BY 4.0; Alternative.me API terms',
    reviewed_at='2026-12-11', attribution=KEYHOLE_PAGE + '/learn/bitcoin-market-cap/',
    scope='Final UTC daily valuations and the underlying Alternative.me quote at or within 15 minutes before the closing boundary. Scope includes historic issuance and excludes domestic execution prices, open-day estimates and historical backtests.',
)
SOURCES[SOL_TURNOVER] = dict(publisher='Alternative.me', title='Solana reported 24-hour turnover',
    terms=BTC_BOUNDARY_QUOTE_TERMS, license='Alternative.me API terms allow commercial reuse',
    reviewed_at='2026-12-11', attribution=BTC_BOUNDARY_QUOTE_TERMS,
    scope='Native Solana (asset ID 11733) only. Publisher-reported USD-equivalent rolling 24-hour aggregate, sampled and converted to indicative JPY. Coverage differs from the CoinSpectrum spot aggregate.')
SOURCES[MARKET_TICKERS] = dict(publisher='Alternative.me', title='Asset tickers and published 24-hour USD changes',
    terms=BTC_BOUNDARY_QUOTE_TERMS, license='Alternative.me API terms allow commercial reuse',
    reviewed_at='2026-12-11', attribution=BTC_BOUNDARY_QUOTE_TERMS,
    scope='Verified symbol and provider slug, quote-level observation time, USD price and published USD 24-hour change. Market capitalization requires consistency with published circulating supply times the same quote.')

ARB_UNLOCK_SOURCE = ('https://github.com/ArbitrumFoundation/docs/blob/'
                     '4f551317361e0880aab2cac1724da5834444f81c/docs/token-circulating-supply.md')
SOURCES[ARB_UNLOCK_SOURCE] = dict(
    publisher='Arbitrum Foundation', title='ARB circulating supply and March 2024 vesting schedule',
    terms=ARB_UNLOCK_SOURCE, license='Editorial citation of public factual figures',
    reviewed_at='2026-12-03', scope='Dated circulation estimate, cliff date and team/investor allocation figures.')

APT_UNLOCK_PLAN = 'https://aptosnetwork.com/currents/aptos-tokenomics-overview'
ARB_VESTING_UPDATE = 'https://blog.arbitrum.foundation/arbitrum-foundation-reports-first-half-2026-progress-update/'
for _url, _publisher, _scope in (
        (APT_UNLOCK_PLAN, 'Aptos Foundation', 'Public initial allocations and the monthly vesting formula.'),
        (ARB_VESTING_UPDATE, 'Arbitrum Foundation', 'Public aggregate remaining vesting as of the H1 2026 report.'),
):
    SOURCES[_url] = dict(publisher=_publisher, title='Official token vesting disclosure',
        terms=_url, license='Editorial citation of public factual figures',
        reviewed_at='2026-12-04', scope=_scope)

BITFLYER_SEPT_LISTING = 'https://bitflyer.com/pub/20260929-handling-TRX-GRAM-ATOM-XDC-ja.pdf'
SOURCES[BITFLYER_SEPT_LISTING] = dict(
    publisher='bitFlyer', title='TRX, GRAM, ATOM and XDC dealer opening notice',
    terms=BITFLYER_SEPT_LISTING, license='Editorial citation of public historical facts',
    reviewed_at='2026-12-03', scope='Confirmed launch day, approximate local launch time and dealer channel.')

TON_DEX = 'https://docs.ton.org/ecosystem/analytics'
TON_NATIVE_IDENTITY = 'https://ton.org/media/'
TON_DEX_TERMS = 'https://registry.opendata.aws/aws-public-blockchain/'
TON_DEX_POOL = '0:8649CAD97B5C5BC96A960EF748EA6CCFF8601C01616FE995EE6893AE4AA7A6C6'
SOURCES[TON_NATIVE_IDENTITY] = dict(publisher='TON', title='Native GRAM and TON network identity',
    terms=TON_NATIVE_IDENTITY, license='Editorial citation of an identity disclosed by the project',
    reviewed_at='2026-12-04', scope='Native GRAM, former Toncoin (TON) ticker, and chain naming.')
SOURCES[TON_DEX] = dict(
    publisher='TON Studio / AWS Registry of Open Data',
    title='Raw TON DEX fills: STON.fi v2 and DeDust v2 GRAM/USDT',
    terms=TON_DEX_TERMS, license='MIT license listed for AWS Public Blockchain Data',
    reviewed_at='2026-12-03',
    scope='Independent daily summaries of direct public on-chain fills. Only aggregate statistics; no trader addresses or exchange quotes.')

TON_BALANCES = 'https://github.com/ton-studio/ton-etl/blob/main/datalake/README.md#balances-history'
SOURCES[TON_BALANCES] = dict(
    publisher='TON Studio / AWS Registry of Open Data',
    title='Native TON balance changes from verified daily partitions',
    terms=TON_DEX_TERMS, license='MIT license listed for AWS Public Blockchain Data',
    reviewed_at='2026-12-03',
    scope='Aggregates for a fixed pre-selected sample of large addresses with balance changes on the cohort date.')

BTC_PUBLISHED_BALANCES = KEYHOLE_PAGE + '/api/v1/series?metric=ckh.ProofOfReservesBTC&interval=24h&limit=20000'
SOURCES[BTC_PUBLISHED_BALANCES] = dict(
    publisher='CryptoKeyhole', title='BTC balances of disclosed Bitfinex addresses',
    terms=KEYHOLE_PAGE + '/methodology/#license-and-reuse', license='CC BY 4.0', reviewed_at='2026-12-12',
    scope='Final USD-independent BTC balances for the Bitfinex 2022 public reserve address set only, after its disclosure. Excludes the exchange total, cash flow, liabilities, inferred balances and other venues.',
    attribution=KEYHOLE_PAGE + '/charts/btc/?metric=ckh.ProofOfReservesBTC')

SPECTRUM_ASSETS = 'https://coin-spectrum.com/api/v1/assets.json'
PUBLIC_NEWS_INDEX = 'https://raw.githubusercontent.com/Mike05102/crypto-intelligence/refs/heads/news-index/official-news.json'
ALTERNATE_NEWS_INDEX = PUBLIC_NEWS_INDEX.replace('/refs/heads/', '/')
SOURCES[PUBLIC_NEWS_INDEX] = dict(publisher='Crypto Intelligence', title='Public official-news fact index',
    terms='https://crypto-intelligence.pages.dev/terms/', license='First-party factual index and outbound sources',
    attribution='https://crypto-intelligence.pages.dev/#news', reviewed_at='2026-12-11',
    scope='Dated primary-source publication metadata and quantum verification. Excludes publisher article text.')
SOURCES[ALTERNATE_NEWS_INDEX] = SOURCES[PUBLIC_NEWS_INDEX]
SPECTRUM_LIVE = 'https://coin-spectrum.com/api/v1/live.json'
SPECTRUM_ADDRESSES = 'https://coin-spectrum.com/api/v1/active-addresses.json'
GROWTHEPIE = 'https://api.growthepie.com/v1/fundamentals.json'
SOURCES[GROWTHEPIE] = dict(
    publisher='growthepie / orbal GmbH', title='growthepie daily chain activity',
    terms='https://www.growthepie.com/data-terms', license='CC BY 4.0', reviewed_at='2026-12-05',
    scope='Derived on-chain counts of unique senders and transactions for identified chains. Excludes third-party prices and converted fees.',
    attribution='https://www.growthepie.com/fundamentals/daily-active-addresses',
)
for _source, _scope in (
        (SPECTRUM_ASSETS, 'Canonical asset slug and publisher-computed multi-venue median from the asset row only. Excludes upstream fallbacks, supplies and caps.'),
        (SPECTRUM_LIVE, 'Publisher-computed multi-venue median, summed in-band spot turnover, and 30-day volume baselines after the start of own observations. Provider-declared ticker-owner slug and unique qualifying catalog anchor required for colliding tickers. Same-feed 23–24-hour prior median and reconciled percentage only for separate activity-price context, with exact slug and explicit timestamps. No single-venue quotes, upstream fallbacks or seeded observations; no caps, supply, or inferred market capitalization.'),
        (SPECTRUM_ADDRESSES, 'Daily native-chain address counts from CoinSpectrum’s own P2P reads. Third-party counts excluded.'),
):
    SOURCES[_source] = dict(
        publisher='CoinSpectrum', title='CoinSpectrum USD median or asset identity',
        terms='https://coin-spectrum.com/api/#attribution', license='CC BY 4.0',
        reviewed_at='2026-12-03', scope=_scope, attribution='https://coin-spectrum.com/api/')
SOURCES[SPECTRUM_ADDRESSES]['title'] = 'CoinSpectrum native-chain active addresses'
SOURCES[SPECTRUM_ADDRESSES]['attribution'] = 'https://coin-spectrum.com/active-addresses/'

WHALE_ARCHIVE_PAGE = KEYHOLE_PAGE + '/large-crypto-transfers/'
WHALE_ARCHIVE = KEYHOLE_PAGE + '/api/v1/whale-archive?format=csv'
SOURCES[WHALE_ARCHIVE] = dict(
    publisher='CryptoKeyhole', title='Large on-chain transfers of at least USD 100 million',
    terms=WHALE_ARCHIVE_PAGE + '#what-each-plan-sees', license='CC BY 4.0',
    reviewed_at='2026-12-04', attribution=WHALE_ARCHIVE_PAGE,
    scope='Free first-party blockchain archive. Publish count aggregates with attribution, excluding wallet identifiers.')

SEC_NEWS = 'https://www.sec.gov/news/pressreleases.rss'
SEC_STATEMENTS = 'https://www.sec.gov/news/speeches-statements.rss'
SEC_LITIGATION = 'https://www.sec.gov/enforcement-litigation/litigation-releases/rss'
SOURCES[SEC_LITIGATION] = dict(publisher='U.S. Securities and Exchange Commission', title='SEC Litigation Releases RSS',
    terms='https://www.sec.gov/about/rss-feeds', license='US government work / factual release metadata',
    reviewed_at='2026-12-20', attribution='https://www.sec.gov/enforcement-litigation/litigation-releases',
    scope='Official links and publication timestamps for crypto-related SEC civil proceedings. No article text or court attachments.')
FEDERAL_REGISTER_CRYPTO = ('https://www.federalregister.gov/api/v1/documents.json?'
                           'conditions%5Bterm%5D=digital+asset&per_page=20&order=newest')
SOURCES[FEDERAL_REGISTER_CRYPTO] = dict(publisher='Office of the Federal Register', title='Federal Register digital-asset documents API',
    terms='https://www.federalregister.gov/developers/documentation/api/v1', license='US government publication metadata',
    reviewed_at='2026-12-20', attribution='https://www.federalregister.gov/',
    scope='Official document paths, calendar publication date and document type for named digital-asset rules and notices. No agency text or third-party material.')
BOE_NEWS = 'https://www.bankofengland.co.uk/rss/news'
BOJ_NEWS = 'https://www.boj.or.jp/rss/whatsnew.xml'
SOURCES[BOJ_NEWS] = dict(publisher='Bank of Japan', title='Bank of Japan official updates RSS',
    terms='https://www.boj.or.jp/about/copyright.htm', attribution='https://www.boj.or.jp/',
    license='Public announcement facts only', reviewed_at='2026-12-20',
    scope='Official monetary policy release URLs and publication timestamps. Original wording only. No title, text, PDF, chart or image reproduction.')
BITBANK_NEWS = 'https://bitbank.cc/blog/feed'
SOLANA_NEWS = 'https://solana.com/news/rss.xml'
SOLANA_PROPOSALS_REPO = 'solana-foundation/solana-improvement-documents'
SOLANA_PROPOSALS = (f'https://api.github.com/repos/{SOLANA_PROPOSALS_REPO}/'
                    'pulls?state=all&sort=created&direction=desc&per_page=15')
SOURCES[SOLANA_PROPOSALS] = dict(publisher='Solana Foundation', title='Solana Improvement Documents',
    terms='https://docs.github.com/en/site-policy/github-terms/github-terms-of-service#h-api-terms',
    license='Public proposal facts only', reviewed_at='2026-12-18',
    scope='Dated proposal URLs and technical subjects. Publish original explanations and omit source titles and bodies.')
SUI_NEWS = 'https://www.sui.io/blog/rss.xml'
ZCASH_NEWS = 'https://zfnd.org/feed/'
BASE_NEWS = 'https://www.base.org/blog/rss.xml'
for _feed, _publisher, _page in (
    (SEC_STATEMENTS, 'U.S. Securities and Exchange Commission', 'https://www.sec.gov/newsroom/speeches-statements'),
    (BOE_NEWS, 'Bank of England', 'https://www.bankofengland.co.uk/news'),
    (BITBANK_NEWS, 'bitbank', 'https://bitbank.cc/blog'),
    (SOLANA_NEWS, 'Solana Foundation', 'https://solana.com/news'),
    (SUI_NEWS, 'Sui Foundation', 'https://www.sui.io/blog'),
    (ZCASH_NEWS, 'Zcash Foundation', 'https://zfnd.org/blog/'),
    (BASE_NEWS, 'Base', 'https://www.base.org/blog'),
):
    SOURCES[_feed] = dict(publisher=_publisher, title='Publisher’s official public RSS feed',
        terms=_page, attribution=_page, license='Public publication facts only', reviewed_at='2026-12-18',
        scope='Collect announcement URLs, dates and subjects. Publish original bilingual wording; exclude article text, headlines and images.')
SOURCES[SEC_NEWS] = dict(publisher='U.S. Securities and Exchange Commission', title='SEC Press Releases RSS',
    terms='https://www.sec.gov/about/rss-feeds', license='US government work / factual release metadata',
    reviewed_at='2026-12-04', scope='Official press release titles, URLs and publication dates. No press release text or third-party exhibits.')

CFTC_NEWS = 'https://www.cftc.gov/RSS/RSSGP/rssgp.xml'
SOURCES[CFTC_NEWS] = dict(publisher='U.S. Commodity Futures Trading Commission', title='CFTC Press Releases RSS',
    terms='https://www.law.cornell.edu/uscode/text/17/105',
    license='US government work under 17 USC 105', reviewed_at='2026-12-10',
    attribution='https://www.cftc.gov/PressRoom/PressReleases',
    scope='CFTC staff release titles, official links and publication timestamps only. Third-party material is excluded.')

FED_NEWS = 'https://www.federalreserve.gov/feeds/press_all.xml'
SOURCES[FED_NEWS] = dict(publisher='Federal Reserve Board', title='Federal Reserve Press Releases RSS',
    terms='https://www.federalreserve.gov/disclaimer.htm', license='US public domain for Federal Reserve Board material',
    reviewed_at='2026-12-04', scope='Public official financial-technology and digital-asset release metadata.')

EF_NEWS = 'https://blog.ethereum.org/en/feed.xml'
SEC_CRYPTO = 'https://www.sec.gov/featured-topics/crypto-task-force/cryptosec'
SOURCES[SEC_CRYPTO] = dict(publisher='U.S. Securities and Exchange Commission', title='Crypto@SEC staff actions',
    terms='https://www.law.cornell.edu/uscode/text/17/105', license='US government work / factual announcement metadata',
    reviewed_at='2026-12-21', scope='Staff no-action letter dates and official links. No text or third-party exhibits.')
ECB_NEWS = 'https://www.ecb.europa.eu/rss/press.html'
SOURCES[ECB_NEWS] = dict(publisher='European Central Bank', title='ECB press releases and announcements RSS',
    terms='https://www.ecb.europa.eu/services/disclaimer/html/index.en.html#c',
    license='ECB website copyright terms: accurate, attributed redistribution',
    reviewed_at='2026-12-20', attribution='https://www.ecb.europa.eu/press/html/index.en.html',
    scope='ECB monetary policy decisions and digital-asset announcements: factual metadata and original bilingual summaries. Excludes named authored works.')

SOURCES[EF_NEWS] = dict(publisher='Ethereum Foundation', title='Ethereum Foundation Blog RSS',
    terms='https://ethereum.org/terms-of-use/', license='CC BY 4.0',
    reviewed_at='2026-12-05', scope='Ethereum Foundation protocol, research and ecosystem announcement metadata.')


OCC_NEWS = 'https://www.occ.gov/rss/occ_news.xml'
SOURCES[OCC_NEWS] = dict(publisher='Office of the Comptroller of the Currency', title='OCC News Releases RSS',
    terms='https://www.law.cornell.edu/uscode/text/17/105', license='US government work under 17 USC 105',
    reviewed_at='2026-12-14', attribution='https://www.occ.gov/news-issuances/news-releases/index-news-releases.html',
    scope='Official OCC releases on crypto and digital assets. Factual metadata only; third-party material excluded.')

OPTECH_NEWS = 'https://bitcoinops.org/feed.xml'
SOURCES[OPTECH_NEWS] = dict(publisher='Bitcoin Optech', title='Bitcoin Optech newsletter',
    terms='https://bitcoinops.org/en/about/', license='MIT for newsletters',
    reviewed_at='2026-12-14', attribution='https://bitcoinops.org/en/about/',
    scope='Newsletter edition and article link with independently written summaries. Podcast and other content excluded.')


ETH_MEETINGS = 'https://api.github.com/repos/ethereum/pm/issues?state=all&per_page=20'
SOURCES[ETH_MEETINGS] = dict(publisher='Ethereum core developers', title='Ethereum core-development meeting announcements',
    terms='https://github.com/ethereum/pm/blob/master/LICENSE', license='CC BY-SA 3.0 for repository materials',
    reviewed_at='2026-12-14', attribution='https://github.com/ethereum/pm',
    scope='Meeting publication timestamps and links, and independent descriptions of agenda topics. Agenda text and third-party materials excluded.')

# Explicitly reviewed native asset IDs. This secondary source remains separate
# from the existing market prices, caps, signals and historical studies.
from ci.coinlore_identity import PRICE_URL as COINLORE_PRICE, DOCS as COINLORE_DOCS, CREDIT as COINLORE_CREDIT
SOURCES[COINLORE_PRICE] = dict(publisher='CoinLore', title='Reviewed asset indicative USD price and market-cap comparison',
    terms=COINLORE_DOCS, attribution=COINLORE_CREDIT, license='Free personal/commercial use with visible attribution',
    reviewed_at='2026-12-27',
    scope='Only exact reviewed native-asset and canonical contract-token IDs, names, symbols and slugs; canonical contracts must match first-party protocol and provider metadata. Exclude legacy aliases and bridge copies; separately labeled reference USD observations and source synchronization time. Never substituted into existing price, cap, signal or research datasets.')

COINLORE_BTC_DAILY = 'https://api.coinlore.net/api/v2/coin/ohlcv/?coin=90&limit=90'
SOURCES[COINLORE_BTC_DAILY] = dict(publisher='CoinLore', title='Bitcoin daily USD candles, reviewed BTC ID 90',
    terms=COINLORE_DOCS, attribution=COINLORE_CREDIT, license='Free personal/commercial use with visible attribution',
    reviewed_at='2026-12-27',
    scope='Completed UTC daily candles, exact native Bitcoin ID 90, saved daily snapshot with actual retrieval time, standalone educational historical price comparison only. Never part of the primary historical research, signal, market-cap or chart-fallback series.')
