"""Original explanations for verified news and conservative labels for new releases."""
import re
import unicodedata
from collections import defaultdict

SOL_UPDATE = 'https://solana.com/news/solana-accelerates-post-quantum-roadmap-to-february-including-consensus'
SOL_FINALITY_PROPOSAL = 'https://github.com/solana-foundation/solana-improvement-documents/pull/772'
SUI_PAYMENTS = 'https://www.sui.io/blog/sui-agent-payments-launches-on-sui-in-public-beta'
SEC_LENDING = 'https://www.sec.gov/newsroom/speeches-statements/corpfin-statement-onchain-lending-pools-121626'
BITBANK_PASSKEY = 'https://bitbank.cc/blog/articles/504812812'
BITBANK_POLYGON = 'https://bitbank.cc/blog/articles/943731231'
BITBANK_KUCOIN = 'https://bitbank.cc/blog/articles/276066890'
BITBANK_ETH_SUSPENSION = 'https://bitbank.cc/blog/articles/606720354'
BITBANK_HOLIDAYS = 'https://bitbank.cc/blog/articles/544215134'
ZCASH_NU8 = 'https://zfnd.org/nu8-is-live-post-quantum-signatures-arrive-on-zcash-mainnet'
BASE_QUANTUM = 'https://www.base.org/blog/post-quantum-working-group'
ECB_DECISION = 'https://www.ecb.europa.eu/press/pr/date/2026/html/ecb.mp261217~97b834c192.en.html'
BOJ_DECISION = 'https://www.boj.or.jp/mopo/mpmdeci/mpr_2026/k261218a.pdf'
SEC_BROKER_PROPOSAL = ('https://www.federalregister.gov/documents/2026/12/17/2026-25711/'
                       'broker-dealer-financial-responsibility-rules-as-applied-to-tokenized-securities-and-non-security')
STRATEGY_PURCHASE = ('https://www.sec.gov/Archives/edgar/data/1050446/000119312526495265/'
                     '0001193125-26-495265-index.htm')
SEC_EQUINITI = ('https://www.sec.gov/rules-regulations/no-action-interpretive-exemptive-letters/'
                'division-corporation-finance-no-action/equiniti-tokenization-program-121826')

EXPLAINERS = {
    BITBANK_ETH_SUSPENSION: ('service',
        ('bitbank、Ethereumネットワークの入出金を一時停止', 'bitbank temporarily suspends Ethereum-network deposits and withdrawals'),
        ('bitbankは12月21日13:00（日本時間）から、Ethereumネットワーク経由の対象銘柄の入出金を停止したと発表しました。',
         'bitbank announced that it suspended deposits and withdrawals of affected assets on the Ethereum network from 04:00 UTC on December 21.'),
        ('送金前に対象銘柄と再開状況を確認してください。取引所の入出金停止に関する告知です。',
         'Check affected assets and the resumption status before transferring funds. The notice concerns transfers at the exchange.')),
    BITBANK_HOLIDAYS: ('service',
        ('bitbank、年末年始の入出金とサポート日程を公表', 'bitbank publishes its year-end transfer and support schedule'),
        ('bitbankは12月29日から1月3日までの入出金や問い合わせ対応の予定を公表しました。',
         'bitbank published its schedule for transfers and customer support from December 29 through January 3.'),
        ('円と暗号資産で取扱時間が異なる場合があります。年末の振込や送金はサービスごとの日程を確認できます。',
         'JPY and crypto services can follow different schedules. Check the relevant service before transferring funds over the holidays.')),
    SEC_EQUINITI: ('regulation',
        ('米SECスタッフ、Equinitiの株式トークン化に関する見解を公表',
         'SEC staff issues a letter on Equiniti’s stock tokenization program'),
        ('米SECスタッフは、文書に記載された条件で発行企業が対象証券をトークン化しても、執行措置を勧告しないと回答しました。',
         'SEC staff said it would not recommend enforcement action when participating issuers tokenize eligible securities under the conditions described in the letter.'),
        ('対象は文書に記載されたプログラムです。ほかのトークン化事業への適用は個別に確認が必要です。',
         'The position covers the program described in the letter. Other tokenization programs need their own assessment.')),
    SEC_BROKER_PROPOSAL: ('regulation',
        ('米SEC、暗号資産を扱う証券業者の顧客保護ルール案', 'SEC proposes crypto customer-protection rules for broker-dealers'),
        ('米SECは、トークン化証券や暗号資産を扱う証券業者に適用する財務・顧客保護ルールの改正案を公表しました。',
         'The SEC proposed changes to broker-dealer financial and customer-protection rules covering tokenized securities and crypto assets.'),
        ('採択されれば、対象業者が顧客の資産をどう管理するかに関わります。意見募集は2027年2月16日までです。',
         'If adopted, the proposal could change how covered firms handle customer assets. The comment period ends February 16, 2027.')),
    BOJ_DECISION: ('market',
        ('日銀、短期金利の誘導目標を1.5%程度に', 'Bank of Japan sets its overnight rate target at around 1.5%'),
        ('日銀は12月18日、短期金利の誘導目標を1.5%程度とし、21日から適用すると発表しました。',
         'On December 18, the Bank of Japan announced an overnight rate target of around 1.5%, effective December 21.'),
        ('円建ての仮想通貨価格を比較するときは、暗号資産のドル価格と円相場の両方を確認できます。',
         'When comparing crypto prices in yen, check both the dollar price of the asset and the yen exchange rate.')),
    STRATEGY_PURCHASE: ('adoption',
        ('Strategy、株式売却を原資としたビットコインの追加購入を報告',
         'Strategy reports buying more bitcoin with proceeds from stock sales'),
        ('Strategyは12月14日の米SEC提出書類で、前週の普通株の売却代金の一部をビットコインの追加購入に使ったと報告しました。',
         'In a December 14 SEC filing, Strategy reported using part of the proceeds from its common stock sales to buy more bitcoin the previous week.'),
        ('上場企業によるBTC購入の実例です。購入期間と公表日は異なるため、公表日に買い注文が出たとは判断できません。',
         'The filing documents demand from a listed company. The purchases took place before the filing date.')),
    ECB_DECISION: ('market',
        ('ECBが主要政策金利を0.25ポイント引き上げ', 'ECB raises its key interest rates by 0.25 points'),
        ('欧州中央銀行（ECB）は12月17日に利上げを決め、預金ファシリティ金利を2.75%に引き上げると発表しました。',
         'The European Central Bank announced a rate increase on December 17, including a rise in the deposit facility rate to 2.75%.'),
        ('金利は投資家の資金配分に影響し得ます。BTC価格と発表時刻を照合する際は、同時刻の別の材料も確認します。',
         'Rates can affect how investors allocate funds. Compare BTC prices around the announcement alongside other events from the same period.')),
    SOL_UPDATE: ('protocol',
        ('Solana、耐量子対策の本番目標を2027年2月に前倒し', 'Solana moves its mainnet post-quantum target to February 2027'),
        ('Solana財団は取引署名とブロックを確定する仕組みを、2027年2月に本番で耐量子化する目標を公表しました。',
         'Solana Foundation is targeting February 2027 for post-quantum transaction signatures and block finality on mainnet.'),
        ('取引を送る側と取引を確定する側の両方に関わります。対応開始は本番の有効化を確認して判断します。',
         'The roadmap covers both sending transactions and finalizing them. Mainnet activation will determine when the changes apply.')),
    SOL_FINALITY_PROPOSAL: ('protocol',
        ('Solana、取引の確定を耐量子化する提案SIMD-0772を公開',
         'Solana’s SIMD-0772 proposes post-quantum finality'),
        ('開発者は、Alpenglowでブロックを確定する際に使う署名を耐量子方式で検証できるように提案しました。',
         'Developers proposed adding verification of post-quantum signatures to Alpenglow’s block finalization process.'),
        ('合意方式に関する提案です。利用できる時期は採択と本番での有効化で確認します。',
         'The proposal addresses consensus. Adoption and mainnet activation will determine when the change is available.')),
    SUI_PAYMENTS: ('adoption',
        ('Sui、AIエージェント向け決済を公開ベータで提供', 'Sui launches a public beta for payments by AI agents'),
        ('Suiはソフトウェアが利用したサービスに支払いを行う仕組みの公開ベータを始めました。',
         'Sui opened a public beta that lets software pay for the services it uses.'),
        ('利用者にとっては自動決済を試せる段階です。実際の普及は対応サービスや継続利用で確認できます。',
         'Users can now try automated payments. Supported services and sustained usage will show whether adoption grows.')),
    SEC_LENDING: ('regulation',
        ('米SEC部門、暗号資産の自動貸付に関する見解を公表', 'SEC staff outline their view on automated crypto lending'),
        ('米SECの企業金融部門は、条件を満たした変更不能の仕組みで非証券の暗号資産を貸す場合の見解を示しました。',
         'The SEC’s Division of Corporation Finance set out its view on lending non-security crypto assets through eligible immutable pools.'),
        ('運営者の権限や対象資産で判断が変わります。利用するサービスに同じ見解が適用されるかは個別の確認が必要です。',
         'Operator control and the assets involved affect the analysis. Application to a particular service depends on its facts.')),
    BITBANK_PASSKEY: ('service',
        ('bitbank、暗号資産の出金などにパスキーを必須化', 'bitbank gives a date for requiring passkeys on crypto withdrawals'),
        ('bitbankは、暗号資産の出金などで端末の認証機能を使うパスキーを必須にする実施日を案内しました。',
         'bitbank announced when passkeys, which use device-based authentication, will become mandatory for crypto withdrawals and related actions.'),
        ('利用者は出金前に登録状況と対象サービスを公式案内で確認できます。',
         'Customers can check their enrollment and which actions are affected before making a withdrawal.')),
    BITBANK_KUCOIN: ('service',
        ('bitbankがKuCoinとの暗号資産の入出金を制限', 'bitbank restricts crypto transfers to and from KuCoin'),
        ('bitbankはEUの措置を受け、KuCoinへの送金を停止し、KuCoinからの入金も制限しています。',
         'Citing EU measures, bitbank stopped outgoing transfers to KuCoin and restricted incoming transfers from it.'),
        ('対象の入金は残高への反映が保留される場合があります。送金前に取引所が示す対象範囲を確認できます。',
         'Affected deposits may be held before they appear in the account balance. Check the exchange’s notice before transferring.')),
    BITBANK_POLYGON: ('service',
        ('bitbank、Polygonの入出金再開を案内', 'bitbank reports resumed Polygon deposits and withdrawals'),
        ('bitbankは一時停止のお知らせを更新し、Polygonネットワークの入出金再開を案内しました。',
         'bitbank updated its suspension notice to report the resumption of deposits and withdrawals over Polygon.'),
        ('送金の可否は取引所とネットワークごとに変わります。送金前に取引所の対応状況を確認できます。',
         'Transfer availability varies by exchange and network. Customers can check the exchange’s status before sending funds.')),
    ZCASH_NU8: ('protocol',
        ('Zcash、本番で耐量子署名に対応した公開アドレスを追加', 'Zcash adds transparent post-quantum addresses on mainnet'),
        ('Zcash財団はブロック3,685,000でNU8が有効になり、耐量子署名を使う公開アドレスが追加されたと発表しました。',
         'Zcash Foundation reported that NU8 activated at block 3,685,000 and added transparent addresses using post-quantum signatures.'),
        ('新方式を使うには対応ウォレットで資産を移す必要があります。秘匿送金の仕組みは今回の変更の対象外です。',
         'Users need a compatible wallet and must move funds to use the new protection. NU8 leaves shielded transfers unchanged.')),
    BASE_QUANTUM: ('protocol',
        ('Base、ウォレットなど33の参加者で耐量子化を検討', 'Base forms a post-quantum working group with 33 founding members'),
        ('Baseはウォレット、取引所、分散型金融などの33の参加者と、2027年の耐量子アカウントに向けた作業部会を設置しました。',
         'Base formed a working group with 33 founding members from wallets, exchanges, DeFi and infrastructure to prepare for post-quantum accounts in 2027.'),
        ('ウォレットやサービスが対応して初めて利用者が新方式を使えます。対応状況は実装と稼働の発表で確認できます。',
         'Users will need support from their wallets and services. Implementation and activation announcements will show when it is available.')),
}

TOPICS = (
    (r'量子|post[- ]quantum|quantum[- ]resistan', 'protocol', ('耐量子対策', 'post-quantum work'),
     ('署名や鍵の移行時期に関わります。発表で対象と実施段階を確認できます。',
      'This may affect signature or key migration. Check the scope and implementation stage in the announcement.')),
    (r'廃止|取扱.*終了|delist|上場|取扱.*開始|\bspot listing', 'listing', ('現物取扱の変更', 'a change to spot availability'),
     ('取引の可否や開始・終了日を、対象地域とあわせて確認できます。',
      'Check where and when spot trading becomes available or ends.')),
    (r'出金|入金|入出金|passkey|パスキー|メンテナンス|障害|outage|suspension|security|CVE', 'service',
     ('サービス・セキュリティ情報', 'a service or security update'),
     ('入出金や利用条件への影響を確認するための案内です。', 'The notice helps users check whether access or transfers are affected.')),
    (r'ETF|institutional|treasury|filing|大口|機関投資家', 'adoption', ('機関投資・運用情報', 'an institutional or investment update'),
     ('資金の動きや提供条件に関わります。対象と規模は公表資料で確認できます。',
      'The disclosure can help readers assess changes in exposure or product availability.')),
    (r'価格|価格乖離|market price|price move|liquidations?', 'market', ('価格・取引状況の情報', 'a price or trading update'),
     ('心当たりのある銘柄は、対象市場と観測時刻を確認できます。', 'Check which market and observation time the report covers.')),
    (r'upgrade|mainnet|hard fork|ハードフォーク|network update', 'protocol', ('技術更新', 'a technical update'),
     ('利用環境によって対応時期が異なります。対象バージョンと適用段階を確認できます。',
      'Check the affected versions and rollout stage for your setup.')),
    (r'launch|partnership|payments?|提携|導入', 'adoption', ('サービス導入の情報', 'an adoption update'),
     ('サービスが実際に使える時期や地域を確認できます。', 'Check when and where the announced service is available.')),
)


def explanation(row, source_names, default_category, title):
    url = row['url'].rstrip('/')
    if detail := EXPLAINERS.get(url):
        category, headlines, change, why = detail
        return dict(category=category, title_ja=headlines[0], title=headlines[1], change=change, why=why)
    if default_category == 'market' and (title.casefold() == 'monetary policy decisions' or source_names[1] == 'Bank of Japan'):
        ja, en = source_names
        return dict(category=default_category, title_ja=f'{ja}、政策金利の決定を公表',
                    title=f'{en} announces an interest-rate decision',
                    change=(f'{ja}が、金融政策会合の決定を公表しました。', f'{en} published its monetary policy decision.'),
                    why=('金利の決定は他の資産との資金配分に関わります。変更の有無は公表資料で確認できます。',
                         'Interest-rate decisions can affect allocations across assets. The release states whether rates changed.'))
    ja, en = source_names
    for pattern, category, labels, why in TOPICS:
        if re.search(pattern, title, re.I):
            return dict(category=category, title_ja=f'{ja}、{labels[0]}を公表', title=f'{en} publishes {labels[1]}', why=why,
                        change=(f'{ja}が{labels[0]}に関する告知を公開しました。', f'{en} published {labels[1]}.'))
    labels = ('規制に関する資料', 'regulatory material') if default_category == 'regulation' else ('活動に関する発表', 'an update')
    return dict(category=default_category, title_ja=f'{ja}、{labels[0]}を公表', title=f'{en} publishes {labels[1]}',
                why=('適用範囲や開始時期を発表元で確認できます。', 'Check the scope and effective dates with the source.'))


def asset_matcher(names, alternate_names):
    aliases = defaultdict(set)
    for symbol, name in names.items():
        for alias in (name, alternate_names.get(symbol, '')):
            # Names such as Gate, Mask, Near and short reused tickers need the
            # unambiguous parenthesized symbol, or an exact first-party feed.
            normalized = unicodedata.normalize('NFKC', alias).strip().casefold()
            if len(normalized) >= 3 and normalized not in {
                symbol.casefold(), 'near', 'gate', 'mask', 'flow', 'render', 'beam', 'sei', 'core', 'base',
                'link', 'op', 'one', 'move', 'omni', 'internet computer', 'ethena usde',
            }:
                aliases[normalized].add(symbol)
    owners = {alias: next(iter(values)) for alias, values in aliases.items() if len(values) == 1}
    words = '|'.join(re.escape(alias) for alias in sorted(owners, key=len, reverse=True))
    names_pattern = re.compile(r'(?<![a-z0-9])(?:' + words + r')(?![a-z0-9])') if words else None

    def match(title):
        title = unicodedata.normalize('NFKC', title)
        explicit = set(re.findall(r'\(([A-Z][A-Z0-9.-]{1,11})\)|\$([A-Z][A-Z0-9.-]{1,11})\b', title))
        tickers = {code for pair in explicit for code in pair if code in names}
        if names_pattern:
            tickers.update(owners[part[0]] for part in names_pattern.finditer(title.casefold()))
        return sorted(tickers)
    return match
