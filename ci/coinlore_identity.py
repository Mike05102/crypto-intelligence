"""Reviewed CoinLore native-asset IDs, never provider symbol resolution."""
import json
from pathlib import Path

PATH = Path(__file__).resolve().parents[1] / 'data' / 'coinlore-native-identities.json'
DATA = json.loads(PATH.read_text(encoding='utf-8'))
IDENTITIES = DATA['identities']
IDS = [row['id'] for _,row in sorted(IDENTITIES.items())]
if DATA['version'] != 1 or len(IDS) != len(set(IDS)) or not 1 <= len(IDS) <= 100:
    raise ValueError('Invalid reviewed CoinLore identity map')
for symbol,row in IDENTITIES.items():
    if (row['symbol'] != symbol or not row['id'].isdigit() or not row['name'] or not row['nameid']
            or row['provider_platform'] not in (None,'') and str(row['provider_platform']) != row['id']
            or row['provider_details'] != 'https://api.coinlore.net/api/v2/coin/info/?id='+row['id']):
        raise ValueError('Invalid native-asset identity evidence')
PRICE_URL = 'https://api.coinlore.net/api/v2/price/?ids='+','.join(IDS)+'&vs=usd&include=market_cap,volume_24h,change_24h'
DOCS = 'https://www.coinlore.com/cryptocurrency-data-api'
CREDIT = 'https://www.coinlore.com/'
