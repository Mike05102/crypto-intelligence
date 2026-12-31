"""Small, source-backed visual lessons for existing asset guides."""
from decimal import Decimal
from datetime import datetime, timezone
from math import isfinite
from ci.briefing import href, timestamp
from ci.turnover_position import turnover_rank_rows
from ci.solana_fee import render as solana_lesson

REVIEWED = '2026-12-30'
ENJ_REVIEWED = '2026-12-31'
ENJ_COIN='https://docs.enjin.io/enjin-products/enjin-coin'
ENJ_FUEL='https://docs.enjin.io/guides/platform/managing-users/using-fuel-tanks'
ENJ_UPGRADE='https://enjin.io/blog/enjin-blockchain-fort-canning-upgrade'
XRP_PAYMENT = 'https://xrpl.org/docs/concepts/payment-types/cross-currency-payments'
XRP_PATHS = 'https://xrpl.org/docs/concepts/tokens/fungible-tokens/paths'
ETH_GAS = 'https://ethereum.org/ja/developers/docs/gas/'
ETH_GAS_EN = 'https://ethereum.org/en/developers/docs/gas/'
ETH_EIP = 'https://eips.ethereum.org/EIPS/eip-1559'
ETH_FEE_SOURCE = 'https://cryptokeyhole.com/api/v1/series?metric=eth.FeesTotal&interval=24h&limit=20000'
ETH_TX_SOURCE = 'https://cryptokeyhole.com/api/v1/series?metric=eth.TransactionCount&interval=24h&limit=20000'


def compare_paths(amount, direct_rate, xrp_rate, target_rate):
    """Illustrative gross conversion only: no fees, slippage or actual quote."""
    a, d, x, t = map(Decimal, (amount, direct_rate, xrp_rate, target_rate))
    if any(not v.is_finite() or v <= 0 for v in (a, d, x, t)):
        raise ValueError('positive finite values required')
    return a*d, a*x, a*x*t


def render(symbol, language, market=None):
    if symbol == 'ENJ':
        return enjin_lesson(language, market)
    if symbol == 'SOL':
        return solana_lesson(language, market)
    if symbol == 'ETH':
        return eth_lesson(language, market)
    if symbol != 'XRP':
        return ''
    ja = language == 'ja'
    direct, xrp, via = compare_paths('100', '17', '2', '8.6')
    a, _, b = compare_paths('100', '17', '2', '8.4')
    title = 'XRPは何に使う？ 送金の橋渡し' if ja else 'What is XRP used for? A bridge between currencies'
    summary = ('XRP Ledgerでは異なる通貨のトークン間の決済に、XRPを中継して交換できる。直接交換のほうが有利なら、XRPを経由する必要はない。'
               if ja else 'The XRP Ledger can use XRP as an intermediate asset for cross-currency payments. If a direct route offers better terms, XRP need not be used as the bridge.')
    example = ('ある店が100 USD相当のトークンで支払い、相手がMXN建てトークンを受け取る場面。以下は仕組みを示す仮の交換率で、実際の価格や送金サービスではない。'
               if ja else 'Imagine a shop paying 100 USD-denominated tokens and a supplier receiving MXN-denominated tokens. The exchange rates below are invented to illustrate the mechanism, not market quotes or a remittance service.')
    direct_label = '直接交換' if ja else 'Direct exchange'
    bridge_label = 'XRPを経由' if ja else 'Via XRP'
    compare_label = '仮の交換率で比較' if ja else 'Compare hypothetical rates'
    result = (f'この例では中継ルートは{via-direct:.0f} MXN分有利。逆に1 XRP = 8.4 MXNなら、中継は{b:.0f} MXNとなり、直接交換の{a:.0f} MXNが有利。'
              if ja else f'Here the bridge delivers {via-direct:.0f} more MXN. If 1 XRP instead converts to 8.4 MXN, then bridging yields {b:.0f} MXN and direct exchange yields {a:.0f} MXN.')
    limits = ('実際の成立には受け入れ可能な経路と十分な流動性が必要。発行者・交換率・手数料・価格変動も関係する。法定通貨の入出金や銀行振込の完了時間とは別である。'
              if ja else 'Execution needs an eligible path and sufficient liquidity. Issuers, exchange rates, fees and price moves also matter. This is distinct from fiat deposits, withdrawals and bank settlement.')
    src = href(XRP_PAYMENT, 'XRPL公式：異通貨決済' if ja else 'XRPL: cross-currency payments')
    paths = href(XRP_PATHS, '交換経路の仕様' if ja else 'Path specification')
    alt = 'Crypto IntelligenceのXRPキャラクター' if ja else 'Crypto Intelligence XRP character'
    return f'''<section id="xrp-bridge" class="asset-visual-use">
<div class="asset-visual-lead"><img src="/art/xrp.webp" width="512" height="1024" alt="{alt}" decoding="async"><div><h2>{title}</h2><p>{summary}</p></div></div>
<details class="source-details"><summary>{compare_label}</summary><p>{example}</p>
<div class="asset-visual-route"><strong>{direct_label}</strong><div><span>100 USD</span><b aria-hidden="true">→</b><span>{direct:,.0f} MXN</span></div><small>1 USD = 17 MXN</small></div>
<div class="asset-visual-route"><strong>{bridge_label}</strong><div><span>100 USD</span><b aria-hidden="true">→</b><span class="asset-visual-xrp">{xrp:,.0f} XRP</span><b aria-hidden="true">→</b><span>{via:,.0f} MXN</span></div><small>1 USD = 2 XRP · 1 XRP = 8.6 MXN</small></div>
<p>{result}</p><p>{limits}</p></details>
<p class="asset-visual-source">{src} · {paths} · <time datetime="{REVIEWED}">{'12/30確認' if ja else 'Reviewed Dec 30'}</time></p></section>'''

def gas_split(units, base_gwei, tip_gwei):
    """Example EIP-1559 execution fee, with an adequate fee cap."""
    units, base, tip = map(Decimal, (units, base_gwei, tip_gwei))
    if (not all(v.is_finite() for v in (units, base, tip)) or units <= 0
            or units != units.to_integral_value() or base < 0 or tip < 0):
        raise ValueError('nonnegative finite gas prices and positive integer gas used required')
    burned = units*base/Decimal(10**9)
    reward = units*tip/Decimal(10**9)
    return burned+reward, burned, reward


def observed_eth_fee(market):
    """Average historical fee per counted transaction in the same provider/day."""
    n = (market or {}).get('network_activities', {}).get('ETH', {})
    f, d = n.get('daily_fees', {}), n.get('latest', {})
    if (n.get('scope') != 'native_transactions' or f.get('currency') != 'ETH'
            or f.get('source_url') != ETH_FEE_SOURCE or ETH_TX_SOURCE not in n.get('source_urls', [])
            or f.get('end') != d.get('time')):
        return None
    fees, tx = f.get('amount'), d.get('transactions')
    if not all(type(v) in (int,float) and isfinite(v) and v>0 for v in (fees,tx)) or tx != int(tx):
        return None
    try:
        day, f_get, n_get, built = map(datetime.fromisoformat,(f['end'],f['retrieved_at'],n['retrieved_at'],market['built_at']))
        if any(x.tzinfo is None for x in (day,f_get,n_get,built)) or not day<=min(f_get,n_get)<=max(f_get,n_get)<=built:
            return None
    except (ValueError,TypeError,KeyError,OverflowError):
        return None
    return day.astimezone(timezone.utc).date().isoformat(), Decimal(str(fees)), int(tx), Decimal(str(fees))/Decimal(str(tx))


def eth_lesson(language, market=None):
    ja = language == 'ja'
    total,burned,tip=gas_split('21000','20','2')
    high,_,_=gas_split('21000','40','2')
    title = 'ETHは何に使う？ ガス代と焼却の仕組み' if ja else 'What is ETH used for? Gas fees and burning'
    lead = ('送金やアプリ操作に必要な計算処理の料金をETHで支払う。基本料金は焼却され、優先手数料はブロックの提案者に渡る。'
            if ja else 'ETH pays for the computation behind transfers and apps. The base fee is burned; the priority fee goes to the block proposer.')
    ex = ('単純なETH送金で21,000ガスを消費した仮の例' if ja else 'Illustrative simple ETH transfer using 21,000 gas')
    pay = '支払う手数料' if ja else 'Execution fee'
    burn = '焼却' if ja else 'Burned'
    reward = '提案者への報酬' if ja else 'Proposer tip'
    label = '料金の計算例' if ja else 'Worked fee example'
    source=href(ETH_GAS if ja else ETH_GAS_EN,'Ethereum公式：ガス' if ja else 'Ethereum: gas')
    spec=href(ETH_EIP,'EIP-1559')
    alt='Crypto IntelligenceのETHキャラクター' if ja else 'Crypto Intelligence ETH character'
    observation=''
    if observed:=observed_eth_fee(market):
        day,fee,tx,mean=observed
        title_obs='メインネットの実測' if ja else 'Observed mainnet fees'
        detail=(f'UTC日足終了 {day} · 合計 {fee:,.3f} ETH ÷ {tx:,}件' if ja else f'UTC daily close {day} · {fee:,.3f} ETH across {tx:,} transactions')
        avg=('全取引の平均' if ja else 'Mean across transactions')
        caution=('様々な種類の取引を含む過去の日平均で、個別送金の見積もりとは異なる。' if ja else 'A past daily average across many transaction types, not a transfer quote.')
        observation=(f'<div class="asset-visual-route"><strong>{title_obs}</strong><div><span>{avg} <b>{mean:.8f} ETH</b></span></div><small>{detail}</small>'
                     f'<details><summary>{("データ出典" if ja else "Data source")}</summary><p>{caution}</p>'
                     f'{href("https://cryptokeyhole.com/charts/eth/?metric=eth.FeesTotal","CryptoKeyhole · CC BY 4.0")} · '
                     f'{href("https://cryptokeyhole.com/charts/eth/?metric=eth.TransactionCount",("取引件数" if ja else "Transaction count"))}</details></div>')
    info=('基本料金が40 Gweiに上がると、同じ21,000ガスでも手数料は'+f'{high:.6f} ETH。これは例示の料金で実際の見積もりではない。'
          if ja else f'At a base fee of 40 Gwei the same transfer would cost {high:.6f} ETH. These are hypothetical fees, not quotes.')
    note=('EIP-1559の通常の実行手数料。上限設定が十分な場合で、取引所の出庫手数料やL2固有の費用は含まない。'
          if ja else 'Ordinary EIP-1559 execution fees with a sufficient maximum fee; excludes exchange withdrawals and L2-specific fees.')
    return f'''<section id="eth-gas" class="asset-visual-use">
<div class="asset-visual-lead"><img src="/art/eth.webp" width="512" height="1024" alt="{alt}" decoding="async"><div><h2>{title}</h2><p>{lead}</p></div></div>
{observation}
<details class="source-details"><summary>{label}</summary><p>{ex}</p>
<div class="asset-visual-route"><strong>{pay}: {total:.6f} ETH</strong><div><span>{burn} {burned:.6f} ETH</span><b aria-hidden="true">+</b><span>{reward} {tip:.6f} ETH</span></div><small>21,000 × (20 + 2) Gwei</small></div>
<p>{info}</p><p>{note}</p></details>
<p class="asset-visual-source">{source} · {spec} · <time datetime="{REVIEWED}">{'12/30確認' if ja else 'Reviewed Dec 30'}</time></p></section>'''

def enjin_lesson(language, market=None):
    """ENJ utility, separating saved market observations from protocol mechanics."""
    ja=language=='ja'
    heading='エンジンコイン（ENJ）は何に使う？' if ja else 'What is Enjin Coin (ENJ) used for?'
    lead=('ゲーム内のアイテムをNFTとして発行・移転するための通貨。運営側がFuel TankにENJを入れれば、対象プレイヤーの取引手数料を負担できる。' if ja else
          'ENJ pays for creating and moving blockchain game items. A developer can fund a Fuel Tank to cover eligible players’ transaction fees.')
    when,rows=turnover_rank_rows(market,{'enj'})
    row=next((r for r in rows if r[0]=='ENJ'),None)
    evidence=''
    if row and when:
        _,ratio,volume,change=row
        median=market['rolling_turnover']['ENJ']['volume_median_usd_30d']
        title='ENJの価格・出来高の変化' if ja else 'ENJ price and turnover'
        labels=('24時間出来高','通常の出来高（30日中央値）','出来高倍率','約24時間価格変化') if ja else ('24h turnover','30-day median turnover','Turnover ratio','Approx. 24h price move')
        numbers=[f'${volume:,.0f}',f'${median:,.0f}',f'{ratio:.2f}×']
        if change is not None: numbers.append(f'{change:+.2%}')
        items=''.join(f'<li><strong>{label}</strong>：{value}</li>' for label,value in zip(labels,numbers))
        caveat=('出来高や価格の変化は市場の観測値。買い手・売り手の動機や急騰の原因は、この数字だけでは判定できない。' if ja else
                'These are observed changes in market activity, not evidence of buyers’ or sellers’ motives or the cause of a rally.')
        evidence=f'<div class="asset-visual-route" id="enj-market-observation"><strong>{title}</strong><ul>{items}</ul><p>{caveat}</p><p>{timestamp(when.isoformat(),language)} · {href("https://coin-spectrum.com/api/","CoinSpectrum · CC BY 4.0")}</p></div>'
    examples=('例えば100個のゲームアイテムを発行し、各1個に5 ENJを任意で組み込むなら500 ENJがアイテムに固定される。所有者は対応するアイテムを破棄して組み込まれたENJを取り戻せる。' if ja else
              'For example, minting 100 game items infused with a hypothetical 5 ENJ each ties up 500 ENJ. A holder may melt an infused item to retrieve its backing ENJ.')
    tank=('Fuel Tankは対象の取引・利用者・支払い上限を指定できる。無料になるのは対応するプレイヤー側の手数料で、運営側のENJは必要。' if ja else
          'The tank can limit eligible transactions, accounts and spending. Players may avoid paying directly, but the sponsor still needs ENJ.')
    new=('2026年11月16日の公式更新では、NFTの期限付き貸し出しなども稼働したと報告。実際のゲーム利用者の増加や価格への影響とは別。' if ja else
         'The November 16, 2026 upgrade reports that fixed-term NFT lending is live. That does not establish growth in real player activity or any price impact.')
    summary='仕組みと計算例' if ja else 'How it works: a worked example'
    src=' · '.join((href(ENJ_COIN,'ENJ公式の用途' if ja else 'ENJ utility'),href(ENJ_FUEL,'Fuel Tankの公式仕様' if ja else 'Fuel Tank specification'),href(ENJ_UPGRADE,'11/16更新' if ja else 'Nov 16 upgrade')))
    return f'''<section id="enj-fuel-tanks" class="asset-visual-use"><div class="asset-visual-lead"><img src="/art/enj.webp" width="512" height="1024" alt="ENJ" decoding="async"><div><h2>{heading}</h2><p>{lead}</p></div></div>{evidence}<details class="source-details"><summary>{summary}</summary><p>{tank}</p><div class="asset-visual-route"><div><span>100 NFT</span><b>×</b><span>5 ENJ</span><b>=</b><span>500 ENJ</span></div><p>{examples}</p></div><p>{new}</p></details><p class="asset-visual-source">{src} · <time datetime="{ENJ_REVIEWED}">{'12/31確認' if ja else 'Reviewed Dec 31'}</time></p></section>'''
