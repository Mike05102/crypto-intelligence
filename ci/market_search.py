"""A lightweight, local search index from the existing official register and guides."""
from collections import defaultdict
from ci.asset_pages import CORE_NAMES, catalog

def asset_search_names(registry, guides=None):
    names=defaultdict(set)
    for operator in registry.get('operators',[]):
        for symbol,name in operator.get('assets',{}).items():
            if isinstance(name,str) and name.strip():
                names[symbol].add(name.strip())
    for symbol,row in registry.get('supplemental_assets',{}).items():
        if isinstance(row.get('name'),str) and row['name'].strip():
            names[symbol].add(row['name'].strip())
    guides = catalog() if guides is None else guides
    for symbol,values in names.items():
        english=guides.get(symbol,{}).get('name') or CORE_NAMES.get(symbol)
        if english:
            values.add(english)
    return {symbol:sorted(values) for symbol,values in sorted(names.items())}
