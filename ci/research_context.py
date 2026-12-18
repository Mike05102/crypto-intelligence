"""Shared evidence labels and links for the priority research pages."""
from ci.briefing import href

FOCUS_ASSETS = ('BTC', 'ETH', 'XRP', 'SOL', 'SUI')
SPOT_MODES = {
    'order_book': ('現物板取引', 'Spot order book'),
    'dealer': ('販売所', 'Dealer'),
    'brokered_dealer': ('仲介販売', 'Brokered dealer'),
}
HISTORY = 'https://github.com/Mike05102/crypto-intelligence/commits/main/'
REPORTS = {
    'quantum-readiness': ('量子耐性を比較', 'Compare quantum readiness'),
    'price-move-research': ('急騰・急落の検証', 'Study sharp gains and losses'),
    'japan-crypto-listings': ('国内取扱を比較', 'Compare Japan spot listings'),
}


def spot_mode_counts(notices):
    return {mode: len({notice['operator_id'] for notice in notices if mode in notice.get('modes', ())})
            for mode in SPOT_MODES}


def research_footer(language, filename, current):
    ja = language == 'ja'
    column = int(not ja)
    base = '/' if ja else '/en/'
    policy = href(base + 'terms/#research-policy', '編集・出典・訂正窓口' if ja else 'Methods, sources and corrections')
    history = href(HISTORY + filename, '根拠データ・方法の変更履歴' if ja else 'Source and method change history')
    owner = '編集・運営' if ja else 'Edited and operated by'
    related = '関連する調査' if ja else 'Related research'
    links = ''.join(f'<li>{href(base + slug + "/", labels[column])}</li>'
                    for slug, labels in REPORTS.items() if slug != current)
    return (f'<footer class="research-footer"><p>{owner} Crypto Intelligence · Mike05102 · '
            f'{policy} · {history}</p><nav aria-label="{related}"><ul class="search-reports">{links}</ul></nav></footer>')
