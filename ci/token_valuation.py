"""Comparable Ethereum L1 observations for gaming and virtual-world tokens."""
from statistics import median

from ci.keyhole import stamp
from ci.network_signals import timestamp, valuation

COHORT = ('APE', 'AXS', 'GALA', 'IMX', 'MANA', 'SAND')
CATEGORY = 'ethereum_gaming'
METRIC = 'distinct_ethereum_transfer_addresses'


def collect(networks, caps):
    # Compare the same ERC-20 ledger boundary and the same held-token
    # valuation method for every member of this pre-specified cohort.
    if any(symbol not in networks or symbol not in caps for symbol in COHORT):
        return None, []
    pairs = {}
    for symbol in COHORT:
        network = networks[symbol]
        if network.get('scope') != 'ethereum_token_transfers':
            return None, []
        valuation_days = {row['end']: row['amount_usd'] for row in caps[symbol]['recent'] if row['amount_usd'] > 0}
        pairs[symbol] = {row['end']: (row['count'], valuation_days[row['end']]) for row in network['recent_addresses']
                         if row['count'] > 0 and row['end'] in valuation_days}
    common = set.intersection(*(set(rows) for rows in pairs.values()))
    if not common:
        return None, []
    day = max(common)
    observed = stamp(day)
    known = max((document['retrieved_at'] for symbol in COHORT
                 for document in (networks[symbol], caps[symbol])), key=timestamp)
    if timestamp(known) < day:
        return None, []
    rows = [dict(symbol=symbol, asset_id=symbol, category=CATEGORY, usage_metric=METRIC, time=observed,
                 currency='USD', usage=pairs[symbol][day][0], capitalization=pairs[symbol][day][1])
            for symbol in COHORT]
    sources = sorted({source for symbol in COHORT for source in (
        networks[symbol]['source_urls'][0], caps[symbol]['source_url'])})
    inputs = [dict(row, peers=[peer for peer in rows if peer is not row], observed_at=observed,
                   available_at=known, retrieved_at=known, source_urls=sources) for row in rows]
    # This is a comparison made with the latest source vintage. Only the
    # current observation enters detection, with its real availability time.
    history = {symbol: [] for symbol in COHORT}
    for end in sorted(common):
        multiples = {}
        for symbol in COHORT:
            addresses, cap = pairs[symbol][end]
            multiples[symbol] = cap / addresses
        for symbol, multiple in multiples.items():
            baseline = median(value for peer, value in multiples.items() if peer != symbol)
            history[symbol].append(dict(end=end, value=multiple / baseline))
    panel = dict(history=history, time=observed, aligned_days=len(common), retrieved_at=known, source_urls=sources,
                 rows=[dict(symbol=row['symbol'], addresses=row['usage'], scope=CATEGORY,
                            cap_usd=row['capitalization'], cap_source=caps[row['symbol']]['attribution'],
                            detected=bool(valuation(row, day))) for row in inputs])
    return panel, inputs
