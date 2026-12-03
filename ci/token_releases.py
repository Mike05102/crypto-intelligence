"""Historical unlock schedules verified against publicly dated first-party documents."""
from ci.sources import ARB_UNLOCK_SOURCE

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
