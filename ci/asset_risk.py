"""Asset-specific interpretation of the existing aligned 30-day study."""
from datetime import datetime,timezone
from html import escape
from ci.briefing import href,timestamp
from ci.volatility_report import compute

def entry(study,symbol):
    if not study:return None
    return next((r for r in study['rows'] if r['symbol']==symbol),None)


def description(study,symbol,language):
    row=entry(study,symbol)
    if not row:return ''
    end=datetime.fromtimestamp(study['end'],timezone.utc).date().isoformat()
    if language=='ja':
        return f' {end}UTC終値までの30日騰落率{row["change"]:+.2%}・日次ボラティリティ{row["daily"]:.2%}。'
    return f' Through {end} UTC: 30-day return {row["change"]:+.2%}; daily volatility {row["daily"]:.2%}.'


def report(study,symbol,language):
    row=entry(study,symbol)
    if not row:return ''
    ja=language=='ja';n=len(study['rows']);mid=study['median_daily']
    below=sum(r['daily']<row['daily'] for r in study['rows'])
    above=sum(r['daily']>row['daily'] for r in study['rows'])
    ties=n-below-above
    heading=f'{symbol}の30日価格変動・ボラティリティ' if ja else f'{symbol}: 30-day price moves and volatility'
    values=(('30日騰落率','日次ボラティリティ','5%以上下落した日','最大終値下落率','最悪日の騰落率') if ja else
            ('30-day return','Daily volatility','5% loss days','Maximum closing drawdown','Worst daily return'))
    amounts=(f'{row["change"]:+.2%}',f'{row["daily"]:.2%}',f'{row["down"]}/30',f'{-row["max_drawdown"]:.2%}',f'{row["worst"]:+.2%}')
    details=''.join(f'<dt>{escape(k)}</dt><dd>{escape(v)}</dd>' for k,v in zip(values,amounts))
    relation=(f'同じ31日分の確定USD終値が揃う{n}銘柄（国内現物根拠{study["eligible"]}銘柄中）の日次ボラティリティ中央値は{mid:.2%}。この銘柄より低い銘柄は{below}、高い銘柄は{above}、同じ値は自身を含め{ties}です。'
              if ja else f'The median daily volatility of {n} assets (of {study["eligible"]} with documented Japan spot access) with the same 31 completed USD closes was {mid:.2%}. {below} had lower daily volatility, {above} higher, and {ties} tied including this asset.')
    # Interpret the actual sign and loss-day count without treating low volatility
    # as a trading signal. This sentence changes with the underlying measurements.
    if row['change']<0 and row['daily']<=mid:
        insight=('中央値以下のばらつきでも、30日間の騰落率はマイナスでした。値動きの小ささと値下がりしにくさは同じではありません。' if ja else
                 'Volatility at or below the median coexisted with a negative 30-day return. Smaller daily fluctuations do not mean the asset did not decline.')
    elif row['change']>0 and row['down']>0:
        insight=('30日間で上昇していても、その途中に1日5%以上の下落がありました。期間の合計と途中の値動きは別です。' if ja else
                 'A positive 30-day return still included daily losses of at least 5%. The ending return and the path are different.')
    else:
        insight=('30日騰落率、日次のばらつき、途中の最大下落は異なる指標です。低ボラティリティは安全性の判定ではありません。' if ja else
                 'The 30-day return, daily dispersion and maximum drawdown measure different things. Low volatility is not a safety rating.')
    note=('日次ボラティリティは30本の対数収益の標本標準偏差、5%下落日・最悪日は単純騰落率。最大下落は期間中の終値高値からその後の終値安値まで。日中高安・手数料・保存データによる補完は含みません。対象期間の歴史的参考値であり、現在価格や将来予測ではありません。' if ja else
          'Daily volatility is the sample standard deviation of 30 log returns. Loss days and the worst day use simple returns; maximum drawdown uses an earlier closing high and later closing low. No intraday extremes, fees or cached gap filling. Historical observations, not current prices or predictions.')
    base='/' if ja else '/en/'
    return (f'<section id="historical-price-risk" data-risk-symbol="{escape(symbol,quote=True)}" data-risk-cohort="{n}"><h2>{escape(heading)}</h2><p>{escape(description(study,symbol,language).strip())}</p><dl class="market-basics-terms">{details}</dl><p>{escape(relation)}</p><p>{escape(insight)}</p>'
            f'<p>{"観測区間" if ja else "Observation window"}: {timestamp(study["start"],language)} – {timestamp(study["end"],language)} · {"日足取得" if ja else "Daily data retrieved"}: {timestamp(row["retrieved_at"],language)} · {href(row["reference"],"CryptoKeyhole · CC BY 4.0")}</p><p>{escape(note)}</p>'
            f'<p>{href(base+"price-move-research/#volatility","全銘柄のボラティリティ・下落日数比較" if ja else "Compare volatility and loss days across assets")} · {href(base+"price-move-research/#drawdown-study","最大下落と回復率を比較" if ja else "Compare maximum drawdowns and recovery gains")}</p></section>')
