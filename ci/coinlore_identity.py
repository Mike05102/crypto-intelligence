"""Reviewed CoinLore base asset and canonical token IDs, no symbol resolution."""
import json
from pathlib import Path
import re

ROOT=Path(__file__).resolve().parents[1]/'data'
PATH=ROOT/'coinlore-native-identities.json'
DATA=json.loads(PATH.read_text(encoding='utf-8'))
ADDITIONAL=json.loads((ROOT/'coinlore-additional-identities.json').read_text(encoding='utf-8'))
BASE={s:dict(row,kind='native') for s,row in DATA['identities'].items()}
NEW=ADDITIONAL['identities']
if DATA['version']!=1 or ADDITIONAL['version']!=1 or set(BASE)&set(NEW):
    raise ValueError('Invalid reviewed CoinLore identity maps')
IDENTITIES={**BASE,**NEW}
# Preserve the original 23-ID sequence for downstream consumers. Append only
# the disjoint audited expansion, so exactly one batched request is needed.
FIRST=ADDITIONAL['first_expansion_symbols']
if len(FIRST)!=10 or len(set(FIRST))!=len(FIRST) or not set(FIRST)<=set(NEW):
    raise ValueError('Invalid preserved first expansion sequence')
IDS=[row['id'] for _,row in sorted(BASE.items())]+[NEW[s]['id'] for s in FIRST]+[NEW[s]['id'] for s in sorted(set(NEW)-set(FIRST))]
if len(IDS)!=len(set(IDS)) or not 1<=len(IDS)<=100 or len({r['nameid'] for r in IDENTITIES.values()})!=len(IDS):
    raise ValueError('Duplicate or invalid CoinLore identities')
contracts=set()
for symbol,row in IDENTITIES.items():
    if (row['symbol']!=symbol or not row['id'].isdigit() or not row['name'] or not row['nameid']
            or row['provider_details']!='https://api.coinlore.net/api/v2/coin/info/?id='+row['id']
            or not row.get('protocol_source','').startswith('https://')):
        raise ValueError('Invalid asset identity evidence')
    if row['kind']=='native':
        if (row['provider_platform'] not in (None,'') and str(row['provider_platform'])!=row['id']
                or row.get('canonical_contract') is not None):
            raise ValueError('Invalid native-asset identity evidence')
    elif row['kind']=='canonical_token':
        verified=row['canonical_contract'];chain,address=verified['chain'],verified['address'].lower()
        key=(chain,address)
        if (not re.fullmatch(r'0x[0-9a-f]{40}',address) or chain not in {'ethereum','optimism','arbitrum'}
                or key in contracts or not any(x['chain']==chain and x['address'].lower()==address for x in row['provider_contracts'])):
            raise ValueError('Canonical contract differs from reviewed provider evidence')
        contracts.add(key)
    else:raise ValueError('Unknown CoinLore identity category')
PRICE_URL='https://api.coinlore.net/api/v2/price/?ids='+','.join(IDS)+'&vs=usd&include=market_cap,volume_24h,change_24h'
DOCS='https://www.coinlore.com/cryptocurrency-data-api'
CREDIT='https://www.coinlore.com/'
