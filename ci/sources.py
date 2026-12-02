"""Exact endpoints cleared for collection, analysis and publication."""
from urllib.parse import urlsplit

FSA = 'https://www.fsa.go.jp/menkyo/menkyoj/kasoutuka.xlsx'
STALE_BLOCKS = 'https://raw.githubusercontent.com/bitcoin-data/stale-blocks/refs/heads/master/stale-blocks.csv'

BIT_PRIMITIVE = 'https://github.com/Bit-Primitive/open-data/releases/download/2026-10-22/'
ETH_FEES = BIT_PRIMITIVE + 'ethereum-transaction-fees-sample.parquet'
SOL_PRICES = BIT_PRIMITIVE + 'solana-onchain-token-prices-sample.parquet'

SOURCES = {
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
