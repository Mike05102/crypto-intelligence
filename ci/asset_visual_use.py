"""Small, source-backed visual lessons for existing asset guides."""
from decimal import Decimal
from ci.briefing import href

REVIEWED = '2026-12-30'
XRP_PAYMENT = 'https://xrpl.org/docs/concepts/payment-types/cross-currency-payments'
XRP_PATHS = 'https://xrpl.org/docs/concepts/tokens/fungible-tokens/paths'


def compare_paths(amount, direct_rate, xrp_rate, target_rate):
    """Illustrative gross conversion only: no fees, slippage or actual quote."""
    a, d, x, t = map(Decimal, (amount, direct_rate, xrp_rate, target_rate))
    if any(not v.is_finite() or v <= 0 for v in (a, d, x, t)):
        raise ValueError('positive finite values required')
    return a*d, a*x, a*x*t


def render(symbol, language):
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
