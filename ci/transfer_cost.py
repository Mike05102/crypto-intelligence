"""Ordinary minimum quantities and fixed published external transfer fees.

One source of truth for the editorial tables and the local quantity calculator.
Fee ratio is relative to the desired amount; never promises amount received.
"""
import json
from html import escape
from datetime import datetime,timedelta
from ci.asset_price_reference import observation
from ci.briefing import timestamp
from ci.sources import ECB_FX,SPECTRUM_LIVE
ASSETS=('BTC','ETH','XRP','BCH','LTC','SOL','DOT','LINK')
OPERATORS=(
 ('GMOコイン','GMO Coin',(('0','0.02'),('0','0.1'),('0','50'),('0','0.02'),('0','0.1'),('0','0.1'),('0','0.01'),('0','1'))),
 ('bitFlyer','bitFlyer',(('0.0004','0.001'),('0.005','0.001'),('0','20'),('0.0002','0.001'),('0.001','0.001'),('0','0.002'),('0.1','1'),('1','1'))),
 ('SBI VCトレード','SBI VC Trade',(('0','0.00000547'),('0','0.000000000000000001'),('0','10'),('0','0.00000547'),('0','0.0000547'),('0','0.000000001'),('0','0.01'),('0','0.000000000000000001'))),
)
DEFAULTS={'BTC':'0.001','ETH':'0.01','XRP':'50','BCH':'0.001','LTC':'0.01','SOL':'0.01','DOT':'1','LINK':'1'}

def terms_rows(language, assets):
    ja=language=='ja';free='無料' if ja else 'Free';minimum='最小' if ja else 'min.'
    return [(op[0 if ja else 1],*(f'{free if op[2][ASSETS.index(s)][0]=="0" else op[2][ASSETS.index(s)][0]+" "+s} / {minimum} {op[2][ASSETS.index(s)][1]} {s}'
                                 for s in assets)) for op in OPERATORS]

def asset_summary(symbol, language):
    """Single-asset answer from the same dated conditions used by the calculator."""
    if symbol not in ASSETS:
        return ''
    ja=language=='ja'
    base='/' if ja else '/en/'
    target=base+'guides/japan-crypto-spot-check/#transfer-cost-calculator'
    conditions=base+'guides/japan-crypto-spot-check/#crypto-transfer-fees'
    label='送金手数料・通常最小送付数量' if ja else 'Published withdrawal fee / ordinary minimum'
    compare='希望数量で3社を比較' if ja else 'Compare three operators for your amount'
    note=('個人口座の外部送付。2026-12-31公式確認。全残高・API・受取条件は別。' if ja else
          'Individual external withdrawals; official terms reviewed 2026-12-31. Whole-balance, API and receiver conditions differ.')
    links= ' · '.join(escape(name)+' '+escape(value) for name,value in terms_rows(language,(symbol,)))
    source='公式資料・条件' if ja else 'Operator sources and exceptions'
    return (f'<p id="asset-transfer-fee-comparison"><strong>{symbol} {label}</strong>: {links}. '
            f'<a href="{target}">{compare}</a> · <a href="{conditions}">{source}</a> · {escape(note)}</p>')


def calculator_data(market,language):
    ja=language=='ja';out={}
    for i,s in enumerate(ASSETS):
        ref=observation(market,s,allow_generic=True)
        if ref and not timedelta(0)<=datetime.fromisoformat(market['built_at'])-datetime.fromisoformat(ref['observed'])<=timedelta(hours=1):
            ref=None
        out[s]={'default':DEFAULTS[s],
                'rate':str(ref['yen']) if ref else None,
                'observed':ref['observed'] if ref else None,'fx_day':ref['fx_day'] if ref else None,
                'terms':[{'name':op[0 if ja else 1],'fee':op[2][i][0],'minimum':op[2][i][1]} for op in OPERATORS]}
    return out

def render(market,language):
    ja=language=='ja';data=calculator_data(market,language);btc=data['BTC']
    opts=''.join(f'<option value="{s}">{s}</option>' for s in ASSETS)
    header=('取引所','固定手数料','希望数量に対する割合','通常最小数量') if ja else ('Operator','Fixed fee','Fee / desired amount','Ordinary minimum')
    summary='送付する数量で比較する' if ja else 'Compare your intended transfer amount'
    note=('公表の固定手数料÷希望数量。通常最小数量と比較します。残高全量・API・追加手数料・受取条件は別です。円は保存した海外参考価格×ECB為替。' if ja else 'Published fixed fee / desired quantity; compares ordinary minimums only. Whole-balance, API, optional fees and receiver conditions are separate. Yen uses saved global reference and ECB FX.')
    return (f'<section id="transfer-cost-calculator" class="transfer-calc" data-language="{language}"><h2>{summary}</h2>'
            f'<p>{("0.001 BTCの例：bitFlyerの固定手数料は希望数量の40%。" if ja else "For 0.001 BTC: bitFlyer’s fixed fee equals 40% of the desired quantity.")}</p>'
            '<div data-transfer-controls hidden class="transfer-calc-controls">'
            f'<label for="transfer-asset">{"銘柄" if ja else "Asset"}</label><select id="transfer-asset">{opts}</select>'
            f'<label for="transfer-quantity">{"希望数量" if ja else "Desired amount"}</label><input id="transfer-quantity" type="text" inputmode="decimal" maxlength="32" value="{btc["default"]}" autocomplete="off">'
            '<table class="search-report-table"><thead><tr>'+''.join(f'<th scope="col">{h}</th>' for h in header)+'</tr></thead><tbody data-transfer-result></tbody></table>'
            '<p data-transfer-rate aria-live="polite"></p></div>'
            f'<details class="source-details"><summary>{"計算条件" if ja else "Calculation terms"}</summary><p>{escape(note)} '
            f'<a href="{SPECTRUM_LIVE}">CoinSpectrum · CC BY 4.0</a> · <a href="{ECB_FX}">ECB</a> · <a href="#crypto-transfer-fees">{"取引所公式資料" if ja else "Operator sources"}</a></p></details>'
            f'<script type="application/json" data-transfer-model>{json.dumps(data,ensure_ascii=False,separators=(",",":"))}</script>'
            '<script type="module" src="/transfer-cost.mjs"></script></section>')
