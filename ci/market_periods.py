"""7/30-day price-table views derived only from the existing aligned cohort."""
from datetime import datetime, timezone
from html import escape
from ci.briefing import href, timestamp
from ci.return_windows import compute
from ci.close_extremes import render as close_extremes
from ci.drawdown_report import drawdown_home_link

SOURCE='https://cryptokeyhole.com/data-access/'

def period_payload(market):
    data=compute(market)
    if not data:return None
    return dict(version=1,source=SOURCE,license='CC BY 4.0',currency='USD',
                end=datetime.fromtimestamp(data['end'],timezone.utc).isoformat(),
                eligible=data['eligible'],rows=[dict(symbol=row['symbol'],days7=row['returns'][0],days30=row['returns'][1])
                                                for row in data['rows']])

def period_summary(market,language):
    data=period_payload(market)
    if not data:return ''
    ja=language=='ja';base='/' if ja else '/en/'
    heading='仮想通貨の7日・30日騰落率ランキング（確定日足・USD）' if ja else 'Crypto 7-day and 30-day return rankings (closed USD prices)'
    explanation=(f'同じ61日分の確定終値が揃う{len(data["rows"])}/{data["eligible"]}銘柄。共通終点' if ja else
                 f'{len(data["rows"])}/{data["eligible"]} assets with the same 61 closed daily prices. Common end')
    labels=('期間','高い順 上位2','低い順 下位2') if ja else ('Window','Two highest returns','Two lowest returns')
    def sample(rows,key,reverse):
        ordered=sorted(rows,key=lambda r:((-1 if reverse else 1)*r[key],r['symbol']))[:2]
        return '<br>'.join(href(base+'assets/'+r['symbol'].lower()+'/',r['symbol'])+' '+f'{r[key]:+.2%}' for r in ordered)
    rows=[]
    for key,days in [('days7',7),('days30',30)]:
        rows.append(f'<tr><th scope="row">{days}{"日" if ja else " days"}</th><td>{sample(data["rows"],key,True)}</td><td>{sample(data["rows"],key,False)}</td></tr>')
    note=('終値の比−1。UTC日界の2日前を固定終点とし、別配信のBTCや保存チャートで埋めません。現在から遡るリアルタイム騰落率ではありません。' if ja else
          'Ending close / starting close − 1. The end is fixed two UTC days before build day. No separately sourced BTC or saved chart fallback is inserted. These are not rolling live returns.')
    return (f'<section id="market-period-returns"><h3>{escape(heading)}</h3><p class="market-meta">{escape(explanation)} {timestamp(data["end"],language)}.</p>'
            '<table class="search-report-table"><thead><tr>'+''.join(f'<th scope="col">{label}</th>' for label in labels)+'</tr></thead><tbody>'+''.join(rows)+'</tbody></table>'
            f'<p class="market-meta">{escape(note)} {href(SOURCE,"CryptoKeyhole · CC BY 4.0")} · {href(base+"price-move-research/#return-windows","全銘柄・算出方法" if ja else "All assets and methodology")}</p></section>' + close_extremes(market,language,compact=True) + drawdown_home_link(market,language))
