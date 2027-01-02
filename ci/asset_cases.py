"""Reviewed protocol case studies, not market observations or trading recommendations."""
from decimal import Decimal
from html import escape
from ci.briefing import href

REVIEWED = '2026-12-27'
XRP_REVIEWED = '2027-01-03'
BAT_REVIEWED = '2027-01-03'
LINK_REVIEWED = '2027-01-03'
LINK_FEEDS = 'https://docs.chain.link/data-feeds/overview'
LINK_HISTORICAL = 'https://docs.chain.link/data-feeds/historical-data'
LINK_API = 'https://docs.chain.link/data-feeds/price-feeds/api-reference'
LINK_DIRECTORY = 'https://data.chain.link/'
BAT_JAPAN = 'https://support.brave.app/hc/ja/articles/360034841711'
BAT_IOS = 'https://support.brave.app/hc/ja/articles/42904749586445'
BAT_PAYOUT = 'https://bitflyer.com/ja-jp/faq/9-50'
BAT_FAQ = 'https://support.brave.app/hc/ja/articles/360027276731'
XRP_ESCROW = 'https://xrpl.org/docs/concepts/payment-types/escrow'
XRP_FINISH = 'https://xrpl.org/docs/references/protocol/transactions/types/escrowfinish'
XRP_REPORT = 'https://ripple.com/insights/q1-2022-xrp-markets-report/'

def review_date(symbol):
    return {'XRP':XRP_REVIEWED,'BAT':BAT_REVIEWED,'LINK':LINK_REVIEWED}.get(symbol,REVIEWED)
GALA_PROPOSAL = 'https://news.gala.com/gala/founders-node-vote-the-network-continuity-floor/'
GALA_VOTE = 'https://news.gala.com/gala/galachain-evolution-community-vote-result/'
IOST_L2 = 'https://docs.iost.io/layer2-solutions/developer/connect'
IOST_ANNOUNCEMENT = 'https://docs.iost.io/announcement/official-launch'
DEP_PICTREE = 'https://how-to-play.pictree.playmining.com/en/'


def gala_shortfall(price, normal):
    if price <= 0 or normal < 0:
        raise ValueError('Positive price and nonnegative ordinary allocation required')
    return max(Decimal(0),Decimal('33333.33')/price-normal)


def case_study(symbol, language):
    ja=language=='ja'
    review='2026年12月27日確認' if ja else 'Reviewed December 27, 2026 JST'
    if symbol=='GALA':
        heading='GALAの発行量と価格の関係：運営費補填案' if ja else 'GALA issuance and token price: the funding-floor proposal'
        lead=('11月19日の提案は運営側の日次配分のドル価値が33,333.33ドルを下回る場合に不足分を新規発行する構想。承認結果・実施日・実際の発行量は今回確認できていません。' if ja else
              'The November 19 proposal would issue tokens for any shortfall below $33,333.33 per day in the operator allocation. This review did not establish a voting result, implementation date or actual issuance.')
        formula=('日次の追加発行量 = max(0, 33,333.33ドル ÷ 直近3日の平均GALA/USD価格 − 通常の運営者配分枚数)' if ja else
                 'Additional issuance per day = max(0, $33,333.33 / preceding three-day average GALA/USD price − normal operator token allocation)')
        caption=('仮定：通常配分1,000万枚/日。以下は仮想価格であり実測値ではありません。' if ja else
                 'Illustration only: normal allocation of 10 million tokens per day. These prices are hypothetical, not observations.')
        rows=''.join(f'<tr><td>${price}</td><td>{gala_shortfall(Decimal(price),Decimal(10000000)):,.0f} GALA</td></tr>' for price in ('0.004','0.002','0.001'))
        labels=('仮想平均価格','試算した追加発行枚数') if ja else ('Hypothetical average price','Illustrative extra tokens')
        insight=('価格が低いほど同じドル不足額の補填に多くの枚数が必要となる。これは追加供給の可能性を説明するもので、価格の予測ではない。' if ja else
                 'At lower prices, filling a dollar shortfall takes more tokens. That illustrates potential supply pressure, not a price forecast.')
        content=(f'<p>{escape(lead)}</p><p>{escape(formula)}</p><table class="search-report-table"><caption>{escape(caption)}</caption><thead><tr><th scope="col">{labels[0]}</th><th scope="col">{labels[1]}</th></tr></thead><tbody>{rows}</tbody></table><p>{escape(insight)}</p>')
        sources=[(GALA_VOTE,'4月30日承認結果' if ja else 'April 30 vote result'),(GALA_PROPOSAL,'11月19日提案' if ja else 'November 19 proposal')]
    elif symbol=='LINK':
        review='2027年1月3日確認' if ja else 'Reviewed January 3, 2027 JST'
        heading='チェーンリンクの価格オラクル：なぜ価格が毎秒更新されない？' if ja else 'Chainlink price oracles: why prices do not update every second'
        content=('<p>Chainlink Data Feedsは、外部の価格を集約してオンチェーンで読めるようにします。例えば担保評価のアプリが価格を参照する際、取引所の約定価格そのものではなく、そのフィードの公表値を利用します。</p>'
                 '<p>代表的な更新条件は、前回公表値からの乖離が設定閾値を超える場合（deviation threshold）と、一定時間が経過した場合（heartbeat）。架空の条件1%・60分で前回100ドルなら、100.5ドルは乖離条件を満たさず、101.1ドルなら超過、変化が小さくても60分経過で時間条件となります。これは説明用で、実際の設定・更新時刻ではありません。</p>'
                 '<p>公式フィード一覧で対象チェーン・通貨ペアを選び、フィード固有のheartbeat、deviation、最新値・更新時刻を確認できます。EVMのlatestRoundDataではupdatedAtがラウンド更新時刻。更新条件を満たしても遅延や不成立が起こり得るため、利用側はデータ鮮度を確認する必要があります。フィードの更新回数とLINKの市場売買量・収益は同じではありません。</p>' if ja else
                 '<p>Chainlink Data Feeds aggregate external prices into values that applications can read onchain. A collateral valuation application, for example, consumes a published feed value rather than a specific exchange fill.</p>'
                 '<p>Typical update triggers are a move beyond a deviation threshold and elapsed heartbeat time. In a hypothetical example with 1% and 60 minutes, starting at $100, $100.50 does not meet the deviation trigger and $101.10 exceeds it. After 60 minutes, the time condition is met even for a small move. These are illustrative settings, not an actual feed configuration or update time.</p>'
                 '<p>In the official feed directory, select the chain and pair to inspect that feed’s heartbeat, deviation, latest value and update time. On EVM feeds, latestRoundData returns updatedAt for the round update time. Delays or failed updates remain possible, so applications need to check freshness. Update counts are not LINK market turnover or earnings.</p>')
        sources=[(LINK_FEEDS,'公式Data Feeds解説' if ja else 'Official Data Feeds overview'),(LINK_HISTORICAL,'公式更新条件' if ja else 'Official update conditions'),(LINK_API,'updatedAt公式仕様' if ja else 'Official updatedAt specification'),(LINK_DIRECTORY,'公式フィード検索' if ja else 'Official feed directory')]
    elif symbol=='BAT':
        review='2027年1月3日確認' if ja else 'Reviewed January 3, 2027 JST'
        heading='BATの使い道：日本のBrave Rewards、PC・Android・iPhoneの違い' if ja else 'BAT in practice: Brave Rewards in Japan on desktop, Android and iPhone'
        content=('<p>Braveは広告閲覧への報酬をBATで提供する任意参加型の仕組みです。日本向け公式手順ではPC・AndroidでbitFlyer口座とRewardsを連携し、対象広告の報酬をBATとして受け取れます。保管口座のBATは対応クリエイターへのチップにも利用可能です。</p>'
                 '<p><strong>iPhone（iOS）では個人がBATを貯められません。</strong> Brave公式は広告を有効にした場合にクリエイターへの自動分配となると説明。Web閲覧時に広告が表示されることと個人報酬を受け取れることは異なります。</p>'
                 '<p>bitFlyer案内では支払いは翌月8日以降の数日が目安。広告の配信数や報酬は保証されず、推定報酬と実額は異なる場合もあります。地域、端末、接続条件に依存する利用例で、収益や現在のトークン需要を測定したものではありません。</p>' if ja else
                 '<p>Brave Rewards is an optional program paying BAT for eligible advertising attention. Japan-specific official instructions describe connecting a bitFlyer account on desktop or Android to receive rewards. BAT in the connected account may also be used to tip eligible creators.</p>'
                 '<p><strong>iPhone (iOS) users cannot accumulate BAT personally.</strong> Brave says enabled ads instead support automatic distributions to creators. Receiving ads and receiving personal rewards are different.</p>'
                 '<p>bitFlyer describes a payment window of several days from the eighth of the following month. Ad delivery and earnings are not guaranteed; estimated and paid rewards may differ. Availability depends on region, device and account conditions. This is a documented use case, not a measurement of earnings or current token demand.</p>')
        sources=[(BAT_JAPAN,'Brave公式日本向け連携手順' if ja else 'Brave official Japan connection instructions'),(BAT_IOS,'Brave公式iOS条件' if ja else 'Brave official iOS rules'),(BAT_PAYOUT,'bitFlyer公式支払い案内' if ja else 'bitFlyer official payment FAQ'),(BAT_FAQ,'Brave報酬FAQ' if ja else 'Brave Rewards FAQ')]
    elif symbol=='XRP':
        review='2027年1月3日確認' if ja else 'Reviewed January 3, 2027 JST'
        heading='XRPのエスクロー解除は売却と同じ？' if ja else 'Does an XRP escrow release mean a sale?'
        content=('<p>時刻条件のあるエスクローはFinishAfterの時刻を過ぎても自動で移転しません。条件を満たした有効なEscrowFinish取引によって指定口座に資産が移ります。解除可能・実行済み・再保管・市場売却は別の事実です。</p>'
                 '<p>歴史的実績：Rippleの2022年第1四半期報告では、30億 XRPを解除し、24億 XRPを新しいエスクローへ再保管。再保管率は80%、差は6億 XRPです。差分は売却数量や新規発行量ではありません。</p>'
                 '<p>2027年1月分の実台帳取引・売却数量はこの資料では検証していません。解除量だけで現在の流通増加や価格変動を断定できません。</p>' if ja else
                 '<p>Reaching FinishAfter does not itself transfer a timed escrow. A valid EscrowFinish satisfying its conditions delivers the funds to the specified destination. Eligibility, actual completion, re-locking and market sales are distinct facts.</p>'
                 '<p>Historical example: Ripple reported 3 billion XRP released and 2.4 billion XRP put into new escrows in Q1 2022. This is an 80% re-lock ratio and a difference of 0.6 billion XRP, not a quantity sold or newly issued.</p>'
                 '<p>The actual January 2027 ledger transactions and sales have not been verified here. Release totals alone cannot establish a current circulation change or price effect.</p>')
        sources=[(XRP_ESCROW,'XRPLの仕組み' if ja else 'XRPL escrow concepts'),(XRP_FINISH,'EscrowFinish公式仕様' if ja else 'EscrowFinish specification'),(XRP_REPORT,'Ripple 2022年第1四半期報告' if ja else 'Ripple Q1 2022 report')]
    elif symbol=='IOST':
        heading='IOST 3.0：IOSTとBNBは何が違う？' if ja else 'IOST 3.0: What is the difference between IOST and BNB?'
        content=('<p>公式接続ガイドでは旧IOST L1とBNB Chain上のL2を別々に案内しています。</p><ul><li>旧L1：IOSTの基盤チェーン。</li><li>新L2：チェーンID182、ガス代に使う資産はBNB。</li><li>BSC上のIOST：BEP-20トークン。新L2のガス資産と同一ではありません。</li></ul><p>「IOSTネットワーク」という呼び方だけで送付経路を決めず、取引所の対応ネットワークを確認します。公式計画は実際の利用者数・取引量を意味しません。</p>' if ja else
                 '<p>The official connection guide distinguishes the original IOST L1 from the BNB Chain-based L2.</p><ul><li>Original L1: the original IOST network.</li><li>New L2: chain ID 182, with BNB used for gas.</li><li>IOST on BSC: a BEP-20 token, not the L2 gas asset.</li></ul><p>The name alone does not identify a transfer route. Check the network supported by each operator. Product plans do not establish actual transaction volume or user counts.</p>')
        sources=[(IOST_ANNOUNCEMENT,'2025年3月公式発表' if ja else 'March 2025 announcement'),(IOST_L2,'L2接続仕様' if ja else 'L2 network specification')]
    elif symbol=='DEP':
        heading='DEAPcoinの利用例：ゲームと設備点検' if ja else 'DEAPcoin use case: gaming and infrastructure inspections'
        content=('<p>公式PicTrée説明書は、設備写真を使ったチーム対戦を案内しています。写真を審査し、承認された場合にゲーム内報酬コインが付与され、条件に応じDEP等へ交換できる設計です。</p><p>ゲーム内コインはそのまま暗号資産DEPではありません。写真の承認、交換の可否、実際の現物価格と流通は別です。利用者数・点検件数・報酬額をこの説明から推計することはできません。</p>' if ja else
                 '<p>The official PicTrée manual describes a team competition using infrastructure photographs. Approved photos can earn in-game credits, and eligible credits may be exchanged for destinations including DEP.</p><p>In-game credits are not themselves on-chain DEP. Approval, exchange eligibility, market prices and circulation are separate. The manual does not establish user counts, inspection totals or earnings.</p>')
        sources=[(DEP_PICTREE,'公式ゲーム説明書' if ja else 'Official game manual')]
    else:
        return ''
    citations=' · '.join(href(url,label) for url,label in sources)
    return f'<section id="protocol-case-study"><h2>{escape(heading)}</h2>{content}<p><time datetime="{review_date(symbol)}">{review}</time> · {citations}</p></section>'
