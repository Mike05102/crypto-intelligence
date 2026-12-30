"""Source-backed SOL network fee examples; never submit transactions."""
from decimal import Decimal
from ci.asset_price_reference import observation
from ci.briefing import href, timestamp
from ci.sources import SPECTRUM_LIVE, ECB_FX

SOL_FEE = 'https://solana.com/developers/docs/core/fees/fee-structure'
SOL_COSTS = 'https://solana.com/developers/docs/core/fees'
REVIEWED = '2026-12-30'
LAMPORTS_PER_SOL = 10**9
MICRO_PER_LAMPORT = 10**6


def network_fee(signatures, cu_limit=0, micro_price=0, *, absolute_priority=None):
    """Return base, priority and total lamports. v1 uses absolute_priority."""
    if any(type(v) is not int for v in (signatures, cu_limit, micro_price)):
        raise ValueError('integer signature count, CU limit and micro-lamports required')
    if signatures < 1 or not 0 <= cu_limit <= 1_400_000 or micro_price < 0:
        raise ValueError('invalid network fee parameters')
    if absolute_priority is not None:
        if type(absolute_priority) is not int or absolute_priority < 0 or cu_limit or micro_price:
            raise ValueError('absolute priority and CU-based fee cannot be combined')
        priority = absolute_priority
    else:
        priority = (cu_limit*micro_price+MICRO_PER_LAMPORT-1)//MICRO_PER_LAMPORT
    base = signatures*5000
    return base, priority, base+priority


def _sol(lamports):
    return format(Decimal(lamports)/LAMPORTS_PER_SOL, 'f')


def render(language, market=None):
    ja = language == 'ja'
    price = observation(market, 'SOL')
    def amount(lamports):
        suffix = f' ≈ ¥{(Decimal(lamports)*price["yen"]/LAMPORTS_PER_SOL):,.4f}' if price else ''
        return f'{_sol(lamports)} SOL{suffix}'

    plain = network_fee(1)
    # Equal signature count and requested CU limit, deliberately hypothetical prices.
    variants = [network_fee(1), network_fee(1,100_000,10_000), network_fee(1,100_000,100_000)]
    title = 'SOLの送金手数料はいくら？' if ja else 'How much does a SOL transfer cost?'
    intro = ('1署名・優先手数料なしのネットワーク基本料金は5,000 lamports。送金額の大きさではなく署名数と優先手数料で変わります。'
             if ja else 'One signature with no priority fee costs 5,000 lamports on the network. Fees change with signatures and priority, not the amount sent.')
    caption = ('legacy / v0 の仮定例（1署名、追加料金の例は上限10万CU）。'
               if ja else 'Illustrative legacy/v0 cases (one signature; priority cases request 100,000 CU).')
    labels = [('優先料金なし','No priority'),('優先料金：10,000 μlamports/CU','10,000 μlamports/CU'),
              ('優先料金：100,000 μlamports/CU','100,000 μlamports/CU')]
    rows = ''.join(f'<tr><th scope="row">{label[not ja]}</th><td data-priority-lamports="{priority}">{_sol(priority)} SOL</td>'
                   f'<td data-total-lamports="{total}">{amount(total)}</td></tr>'
                   for label, (_,priority,total) in zip(labels, variants))
    if price:
        clock = timestamp(price['observed'], language)
        fx = href(ECB_FX,'ECB '+price['fx_day'])
        source = href(SPECTRUM_LIVE,'CoinSpectrum · CC BY 4.0')
        conversion = (f'<p class="asset-visual-source">{("参考円換算" if ja else "Indicative JPY conversion")} · 1 SOL ≈ ¥{price["yen"]:,.2f} · '
                      f'{clock} · {source} × {fx}. {("実測手数料・見積もりではありません。" if ja else "Not an observed fee or quote.")}</p>')
    else:
        conversion = ''
    explanation = ('1 SOL = 10億 lamports。legacy / v0 は上限CU × CU単価（micro-lamports）÷100万を端数切り上げ。v1では優先料金の総額を直接設定します。上限CUを使い、実際に消費したCUではありません。'
                   if ja else 'One SOL equals one billion lamports. Legacy/v0 rounds up the product of requested CU and micro-lamports per CU divided by one million. V1 sets the priority amount directly. Legacy/v0 uses the requested limit, not actual compute used.')
    caveat = ('ここで計算したのはネットワーク料金のみ。台帳上で処理され失敗した取引でも手数料はかかります。トークン口座の新規作成に必要な預け入れ、取引所の出庫料金、アプリ手数料やスリッページは別です。'
              if ja else 'Only network fees are calculated here. Processed transactions that fail still pay fees. New token-account deposits, exchange withdrawal charges, app fees and slippage are separate.')
    fees = href(SOL_FEE,'Solana公式：料金の仕様' if ja else 'Solana: fee structure')
    overview = href(SOL_COSTS,'公式：手数料の概要' if ja else 'Solana: fee overview')
    alt = 'Crypto IntelligenceのSOLキャラクター' if ja else 'Crypto Intelligence SOL character'
    return f"""<section id="sol-network-fees" class="asset-visual-use">
<div class="asset-visual-lead"><img src="/art/sol.webp" width="512" height="1024" alt="{alt}" decoding="async"><div><h2>{title}</h2><p>{intro}</p></div></div>
<div class="asset-visual-route"><strong>{'1署名・基本料金' if ja else 'One signature, base fee'}</strong><div><span data-total-lamports="{plain[2]}">{amount(plain[2])}</span></div></div>
{conversion}
<details class="source-details"><summary>{'優先手数料の計算例・内訳' if ja else 'Priority fee examples and breakdown'}</summary><p>{caption}</p>
<table><thead><tr><th scope="col">{'仮の設定' if ja else 'Example setting'}</th><th scope="col">{'優先料金' if ja else 'Priority'}</th><th scope="col">{'合計' if ja else 'Total'}</th></tr></thead><tbody>{rows}</tbody></table>
<p>{explanation}</p><p>{caveat}</p></details>
<p class="asset-visual-source">{fees} · {overview} · <time datetime="{REVIEWED}">{'12/30確認' if ja else 'Reviewed Dec 30'}</time></p></section>"""
