"""Conditional spot-access evidence after specifically announced mode cutoffs."""
from datetime import datetime
from html import escape
from ci.briefing import href, timestamp
from ci.market_access import available_modes, SPOT
from ci.operators import ZAIF_DELIST,BITTRADE_DELIST

TARGET = datetime.fromisoformat('2027-01-23T00:00:00+09:00')
ASSETS = ('COT','MONA','XCP','SKEB','XYM')
SOURCES = {ZAIF_DELIST,BITTRADE_DELIST}


def compute(registry, observed_at):
    if not observed_at:
        return []
    now=datetime.fromisoformat(observed_at)
    if now.tzinfo is None or now>=TARGET:
        return []
    operators={o['id']:o for o in registry.get('operators',[])}
    report=[]
    for symbol in ASSETS:
        current={};projected={};remaining_sources={};affected=False
        for row in registry.get('venue_notices',[]):
            oid=row.get('operator_id')
            if (row.get('symbol')!=symbol or oid not in operators or symbol not in operators[oid].get('assets',[])
                or row.get('state')!='spot_modes_listed' or not row.get('retail_account_source_url')):
                continue
            modes=available_modes(row,now)&SPOT
            if not modes:continue
            current.setdefault(oid,set()).update(modes)
            # Remove only the specifically announced modes between the real
            # snapshot and this hypothetical future cutoff.
            removed={mode for mode,end in row.get('planned_mode_ends',{}).items()
                     if row.get('planned_mode_source_url') in SOURCES and now<datetime.fromisoformat(end)<=TARGET}
            remaining=modes-removed
            affected=affected or bool(modes&removed)
            if remaining:
                projected.setdefault(oid,set()).update(remaining)
                urls={u for u in (row.get('source_url'),row.get('retail_account_source_url')) if isinstance(u,str) and u.startswith('https://')}
                remaining_sources.setdefault(oid,set()).update(urls)
        if not affected:continue
        def counts(items):
            return [len(items),sum('order_book' in modes for modes in items.values()),sum(bool(modes&{'dealer','brokered_dealer'}) for modes in items.values())]
        after=[dict(name=operators[oid]['name'],id=oid,modes=sorted(modes),sources=sorted(remaining_sources[oid]))
               for oid,modes in projected.items()]
        after.sort(key=lambda row:(row['name'],row['id']))
        report.append(dict(symbol=symbol,current=counts(current),projected=counts(projected),after=after))
    return report


def render(registry, observed_at, language):
    rows=compute(registry,observed_at)
    if not rows:return ''
    ja=language=='ja';base='/' if ja else '/en/'
    heading='取扱停止予定の後、国内の現物取扱資料は何社残る？（条件付き）' if ja else 'How many documented Japanese spot venues would remain after the planned stops?'
    zero=sum(r['projected'][0]==0 for r in rows)
    lead=(f'比較対象{len(rows)}銘柄のうち、発表済みの停止予定だけを現在の資料に反映すると、{zero}銘柄で現物取扱資料が0社になります。'
          if ja else f'Applying only the announced stops to the current evidence leaves zero documented spot venues for {zero} of these {len(rows)} affected tickers.')
    note=('計算時点は下記の保存観測。2027年1月23日0時（JST）までに発表済み停止予定がすべて実施され、他社の新規・停止・変更がないと仮定した比較です。'
          '個人口座の現物の資料のみ。板・販売所は重複し得るので合計社数とは分けます。0社は確認資料が残らない意味で、国内で絶対に取引できないことを示しません。'
          '実施状況、口座条件、入出金や受取ネットワークは未保証。発表予定と取扱廃止完了は別です。' if ja else
          'Hypothetical comparison at Jan 23, 2027, 00:00 JST, applying only the announced stops to the saved evidence below and assuming no other changes. '
          'Individual-account spot documentation only. Book and dealer counts can overlap, so they are distinct from total venues. Zero means no evidence would remain, not proof that domestic trading is impossible. '
          'Implementation, account access, transfers and receipt networks are not guaranteed; planned dates are not confirmed completions.')
    labels={'order_book':('板','Order book'),'dealer':('販売所','Dealer'),'brokered_dealer':('仲介販売所','Brokered dealer')}
    html=[]
    for row in rows:
        before,after=row['current'],row['projected']
        arrow=f'<strong>{before[0]} → {after[0]}</strong>'
        breakdown=(f'板 {before[1]}→{after[1]}<br>販売所 {before[2]}→{after[2]}' if ja else f'Book {before[1]}→{after[1]}<br>Dealer {before[2]}→{after[2]}')
        names=[]
        for operator in row['after']:
            mode=', '.join(labels[m][0 if ja else 1] for m in operator['modes'])
            links=' · '.join(href(u,('資料' if ja else 'Source')+str(i)) for i,u in enumerate(operator['sources'],1))
            names.append(f'<li>{escape(operator["name"])} ({mode})<br>{links}</li>')
        remain='<ul>'+''.join(names)+'</ul>' if names else ('資料なし' if ja else 'No evidence')
        html.append(f'<tr data-planned-symbol="{row["symbol"]}" data-before="{before[0]}" data-after="{after[0]}"><th scope="row">{href(base+"assets/"+row["symbol"].lower()+"/#spot-access",row["symbol"])}</th><td>{arrow}<br>{breakdown}</td><td>{remain}</td></tr>')
    columns=''.join(f'<th scope="col">{label}</th>' for label in (('銘柄','現在→条件付き社数','残る業者の資料・方式') if ja else ('Asset','Now → hypothetical','Remaining evidence and mode')))
    return (f'<section id="planned-access-projection"><h2>{heading}</h2><p class="research-answer">{lead}</p><p>{note}</p>'
            f'<p>{"保存観測" if ja else "Saved observation"} {timestamp(observed_at,language)}</p>'
            f'<table class="search-report-table"><thead><tr>{columns}</tr></thead><tbody>{"".join(html)}</tbody></table>'
            f'<p>{href(ZAIF_DELIST,"Zaif公式予定" if ja else "Zaif announcement")} · {href(BITTRADE_DELIST,"BitTrade公式予定" if ja else "BitTrade announcement")} · '
            f'{href("https://jvcea.or.jp/information/statistics-reports/20261225-001/","JVCEA Zaif")} · {href("https://jvcea.or.jp/information/statistics-reports/20261218-001/","JVCEA BitTrade")}</p></section>')
