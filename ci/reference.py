"""Same-day reference conversions using the GCFI ECB rate cross."""
from datetime import date, datetime, timezone
from urllib.error import URLError
from xml.etree import ElementTree

from ci.market import get, numeric
from ci.sources import ECB_FX

CUBE = '{http://www.ecb.int/vocabulary/2002-08-01/eurofxref}Cube'
SENDER = '{http://www.gesmes.org/xml/2002-08-01}Sender/{http://www.gesmes.org/xml/2002-08-01}name'


def rates(body, today):
    source = ElementTree.fromstring(body)
    if source.findtext(SENDER) != 'European Central Bank':
        raise ValueError('Unexpected rate publisher')
    result = {}
    for row in source.findall(f'{CUBE}/{CUBE}'):
        day = row.attrib['time']
        if date.fromisoformat(day) > today or day in result:
            raise ValueError('Duplicate or future rate')
        raw = {part.attrib['currency']: part.attrib['rate'] for part in row}
        if {'USD', 'JPY'} <= raw.keys():
            result[day] = {currency: raw[currency] for currency in ('USD', 'JPY')}
    if not result:
        raise ValueError('Missing cross rate')
    return result


def collect(history, today):
    try:
        body, retrieved = get(ECB_FX, 21600)
        observed = rates(body, today)
    except (ValueError, KeyError, URLError, TimeoutError, ElementTree.ParseError):
        return {}
    result = {}
    for symbol, series in history.items():
        if series['currency'] != 'USD':
            continue
        prices = []
        for row in series['rows'][-90:]:
            day = datetime.fromtimestamp(row['start'], timezone.utc).date().isoformat()
            fx = observed.get(day)
            if not fx:
                continue
            usd, jpy = (numeric(fx[currency], price=True) for currency in ('USD', 'JPY'))
            prices.append(dict(day=day, end=row['end'], close=row['close'] * jpy / usd,
                               usd_price=row['close'], usd_per_eur=fx['USD'], jpy_per_eur=fx['JPY']))
        if prices:
            result[symbol] = dict(source_urls=[series['source_url'], ECB_FX], rate_retrieved_at=retrieved,
                                  price_retrieved_at=series['retrieved_at'], rows=prices)
    return result
