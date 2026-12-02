"""Exact endpoints cleared for collection, analysis and publication."""
from urllib.parse import urlsplit

FSA = 'https://www.fsa.go.jp/menkyo/menkyoj/kasoutuka.xlsx'
STALE_BLOCKS = 'https://raw.githubusercontent.com/bitcoin-data/stale-blocks/refs/heads/master/stale-blocks.csv'

BIT_PRIMITIVE = 'https://github.com/Bit-Primitive/open-data/releases/download/2026-10-22/'
ETH_FEES = BIT_PRIMITIVE + 'ethereum-transaction-fees-sample.parquet'
SOL_PRICES = BIT_PRIMITIVE + 'solana-onchain-token-prices-sample.parquet'

MAKETO = 'https://raw.githubusercontent.com/Maketocom/bitcoin-historical-returns/refs/heads/main/bitcoin_daily_prices.csv'

VERO = 'https://gitlab.com/bitcoinvero/bitcoinvero-data/-/raw/v2.0.0/data/onchain_daily.csv'

SOURCES = {
    VERO: dict(publisher='BitcoinVero / Kirill Kiselev', title='BitcoinVero daily UTXO dataset v2.0.0',
        terms='https://bitcoinvero.com/data/v2.0.0/', license='CC BY 4.0', reviewed_at='2026-12-02',
        scope='Price-independent daily UTXO observations. Final partial day excluded.'),
    MAKETO: dict(publisher='Maketo', title='Bitcoin Historical Prices and Returns',
        terms='https://github.com/Maketocom/bitcoin-historical-returns#licence-and-credit',
        license='CC BY 4.0', reviewed_at='2026-12-02',
        scope='Historical BTC/USD candles only. Commercial reuse expressly granted with credit.'),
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
KEYHOLE = {
    metric: f'{KEYHOLE_PAGE}/api/v1/series?metric={metric}&interval=24h&limit=20000'
    for metric in ('eth.PriceUSD', 'sol.PriceUSD', 'eth.TransactionCount',
                   'eth.ActiveAddresses', 'eth.MarketCapUSD', 'eth.CirculatingSupply')
}
for _metric, _url in KEYHOLE.items():
    SOURCES[_url] = dict(publisher='CryptoKeyhole', title=_metric,
        terms=KEYHOLE_PAGE + '/methodology/#license-and-reuse',
        license='CC BY 4.0', reviewed_at='2026-12-02',
        scope='Free first-party index or archive-node series; no raw exchange data.',
        attribution=f'{KEYHOLE_PAGE}/charts/{_metric.split(".")[0]}/?metric={_metric}')

ECB_FX = 'https://www.ecb.europa.eu/stats/eurofxref/eurofxref-hist-90d.xml'
FSA_NEWS = 'https://www.fsa.go.jp/fsaNewsListAll_rss2.xml'
SOURCES[ECB_FX] = dict(publisher='European Central Bank', title='Euro foreign exchange reference rates',
    terms='https://www.ecb.europa.eu/stats/ecb_statistics/governance_and_quality_framework/html/usage_policy.en.html',
    license='ECB public statistics reuse policy', reviewed_at='2026-12-02',
    scope='Publish the unchanged constituent reference rates with credit; separate informational JPY estimate.')
SOURCES[FSA_NEWS] = dict(publisher='金融庁 / Japan Financial Services Agency', title='Financial Services Agency news feed',
    terms='https://www.fsa.go.jp/rules/', license='PDL 1.0', reviewed_at='2026-12-02',
    scope='Publication metadata and original bilingual descriptions for crypto-related official notices.')
