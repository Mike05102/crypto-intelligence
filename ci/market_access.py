"""Same saved register/spot-account evidence scope as the market price row."""
from datetime import datetime

SPOT = {'dealer','order_book','brokered_dealer'}
EXCEPTIONS = {'dealer_paused','order_book_paused','spot_paused','cutoff_passed','delisted'}

def available_modes(row,now):
    modes=set(row.get('modes',()))
    if row.get('scheduled_end') and datetime.fromisoformat(row['scheduled_end']) <= now:
        modes.difference_update(row.get('ending_modes',modes))
    modes.difference_update(mode for mode,end_at in row.get('planned_mode_ends',{}).items() if datetime.fromisoformat(end_at)<=now)
    return modes

def market_access_evidence(registry,symbol,now):
    reported={o['id'] for o in registry.get('operators',[]) if symbol in o.get('assets',{})}
    notices=[n for n in registry.get('venue_notices',[]) if n['symbol']==symbol]
    count=len({n['operator_id'] for n in notices if n.get('operator_id') in reported and n.get('retail_account_source_url')
               and n['state']=='spot_modes_listed' and available_modes(n,now)&SPOT})
    warning=any(n.get('paused_modes') or n.get('planned_mode_ends') or n['state'] in EXCEPTIONS for n in notices)
    return count,warning,bool(reported)
