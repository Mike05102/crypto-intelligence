"""Historical unlock schedules verified against publicly dated first-party documents."""
from ci.sources import APT_UNLOCK_PLAN, ARB_UNLOCK_SOURCE, ARB_VESTING_UPDATE

ARB_PUBLICATION = '2024-03-12T16:16:05+00:00'
ARB_RELEASE_DAY = '2024-03-16'
ARB_SUPPLY_DAY = '2024-03-07'


def collect(symbols, reviewed_at):
    if 'ARB' not in symbols:
        return []
    return [dict(
        symbol='ARB', observed_at=ARB_PUBLICATION, retrieved_at=reviewed_at,
        circulating_supply=1_537_398_145, supply_day=ARB_SUPPLY_DAY,
        source_urls=[ARB_UNLOCK_SOURCE],
        releases=[dict(release_id='arb-first-investor-team-cliff', kind='newly_circulating',
                       published_at=ARB_PUBLICATION, release_day=ARB_RELEASE_DAY,
                       # The public document gives the day. Use its conservative upper bound.
                       release_at='2024-03-17T00:00:00+00:00', quantity=673_500_000 + 438_250_000)])]


def disclosures(symbols):
    """Publish official quantities with their scope, apart from date-specific S05 inputs."""
    rows = {
        'APT': dict(source_url=APT_UNLOCK_PLAN, reviewed_on='2026-12-04',
                    tokens_per_month=round((510_217_359.767 + 165_000_000 - 130_000_000) / 120),
                    scope='initial_community_foundation_formula'),
        'ARB': dict(source_url=ARB_VESTING_UPDATE, reviewed_on='2026-12-04',
                    remaining_tokens=770_000_000, observed_on='2026-08-17', maturity_month='2027-03',
                    scope='original_allocations_at_report'),
    }
    return {symbol: row for symbol, row in rows.items() if symbol in symbols}
