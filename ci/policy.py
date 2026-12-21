"""Static, crawlable publisher policy pages in both supported languages."""
import json
from html import escape
from urllib.parse import urlencode

CONTACT = 'https://github.com/Mike05102/crypto-intelligence/issues'
RESEARCH_CORRECTIONS = CONTACT + '/new?template=research-correction.md'
SOURCE_LEDGER = 'https://github.com/Mike05102/crypto-intelligence/blob/main/SOURCES.md'
PAGES = {
    'privacy': {
        'ja': ('プライバシーポリシー', (
            ('端末に保存する情報', '選択した言語をURLとローカルストレージに保存します。サイトへのログインは不要です。ブラウザーのサイトデータ設定で保存内容を削除できます。'),
            ('アクセス時の処理', '本サイトはCloudflare Pagesで配信します。ページを配信し不正利用を防ぐため、ホスティング事業者がIPアドレスその他のリクエスト情報を処理する場合があります。'),
            ('ニュースの更新確認', 'トップ、ニュース、銘柄分析、通貨紹介で公式発表の索引を取得する際にGitHubへ接続します。配信と不正利用防止のためGitHubがIPアドレス等を処理する場合があります。この取得には認証情報や参照元URLを送信しません。'),
            ('広告とCookie', '現在は広告と広告Cookieを有効にしていません。将来Google AdSenseを使う場合は、認定同意管理プラットフォームを接続し、このページにデータ利用と選択肢を明示します。'),
            ('問い合わせ', '下記の公開窓口には、本人確認資料、パスワード、ウォレットの秘密鍵などの機密情報を書き込まないでください。'),
        )),
        'en': ('Privacy policy', (
            ('Information stored on your device', 'Your language preference is stored in the URL and in your browser’s local storage. The site does not require a login. You can clear stored settings using your browser’s site-data controls.'),
            ('Request processing', 'Cloudflare Pages hosts this site. The host may process the IP address and other request information to deliver pages and protect the service from abuse.'),
            ('News refresh', 'The home page, News, asset analysis and asset guides can contact GitHub for an index of official releases. GitHub may process the IP address and other request information to deliver the index and prevent abuse. The request omits credentials and referrer information.'),
            ('Advertising and cookies', 'Advertising and advertising cookies are currently disabled. If Google AdSense is enabled, a certified consent platform will be connected and this page will describe the data use and choices.'),
            ('Contact', 'Please keep identity documents, passwords, wallet private keys and other confidential information out of the public contact channel.'),
        )),
    },
    'terms': {
        'ja': ('利用規約・免責', (
            ('情報の用途', 'Crypto Intelligenceは無料の調査サービスです。個々の利用者への投資助言、注文の取次、暗号資産の保管は行いません。'),
            ('価格・業者・シグナル', '登録上の取扱記載は現在の購入可否とは異なります。参考円換算は国内現物の約定値ではありません。公開シグナルには取得範囲・検証期間の制約があります。'),
            ('更新と欠損', '公表元の変更、配信費用の上限、発表時刻、システム障害により収録範囲や鮮度が変わる場合があります。重要な判断は出典と現在の取引条件をご確認ください。'),
            ('運営・訂正', '運営者はGitHubのMike05102です。掲載内容の誤りや出典の問題は下記の公開窓口で受け付けます。'),
        )),
        'en': ('Terms and financial disclaimer', (
            ('Purpose', 'Crypto Intelligence is a free research service. It does not provide individual investment advice, route orders or hold crypto assets.'),
            ('Prices, operators and signals', 'Reported handling does not establish current purchase availability. Indicative JPY conversions are not executed domestic spot prices. Signal results depend on data coverage and validation periods.'),
            ('Updates and unavailable data', 'Coverage and freshness can change with publication schedules, cost limits, source changes and outages. Confirm primary sources and current market terms before relying on this information.'),
            ('Operator and corrections', 'The operator is Mike05102 on GitHub. The public contact channel accepts corrections and source concerns.'),
        )),
    },
}


DESCRIPTIONS = {
    'privacy': {
        'ja': 'Crypto Intelligenceの配信、言語設定、アクセス解析、広告とCookieの取扱方針。',
        'en': 'How Crypto Intelligence handles site delivery, language preferences, analytics, ads and cookies.',
    },
    'terms': {
        'ja': 'Crypto Intelligenceの利用条件、金融情報の免責、データ出典、分析の検証方法、運営者と訂正窓口。',
        'en': 'Crypto Intelligence terms, financial disclaimer, data sources, research methods, operator and public corrections.',
    },
}

AD_PRIVACY = {
    'ja': '対象地域のホームではGoogle AdSenseの広告が表示される場合があります。Googleと広告パートナーは、CookieやIPアドレスなどを広告の配信、不正防止、効果測定に使用する場合があります。欧州経済領域・英国・スイスで広告を提供する場合は、Googleの同意画面にデータ利用の選択肢が表示され、ホーム下部から選択を変更できます。',
    'en': 'The home page may display Google AdSense ads in supported regions. Google and its advertising partners may use cookies and information such as your IP address to serve and measure ads and prevent fraud. When ads are enabled in the EEA, UK or Switzerland, Google provides consent choices and a way to change them at the bottom of the home page.',
}


def research_policy(language, base):
    ja = language == 'ja'
    heading = 'データ出典・編集・訂正方針' if ja else 'Data sources, editorial methods and corrections'
    methods = ('価格・出来高・オンチェーン指標は、出典ごとの利用許諾を確認できた系列を収録します。参考円価格の換算値、現物市場で観測した価格、同種の利用指標は、指標名と観測時点を添えて掲載します。金額や日時が揃わない項目は欠測として扱います。'
               if ja else 'Price, turnover and on-chain series are included when reuse terms have been checked. Indicative JPY conversions, observed spot prices and comparable usage metrics retain their units and observation times. Missing values and dates remain missing.')
    schedule = ('市場データと判定は6時間枠で更新し、公式ニュースは約20分間隔、量子関連の一次情報は日次で確認します。出典や実行基盤の状況により遅延・欠測が生じます。過去検証は時系列で分割して評価期間の重複を除き、前向き検証は別に集計します。'
                if ja else 'Market observations and signals use six-hour refresh slots. News checks are scheduled about every 20 minutes, and primary sources on quantum readiness are checked daily. Source and runner delays can produce gaps. Historical studies split by time and exclude overlapping windows. Prospective results are reported separately.')
    authors = ('BTC、SOL、XRP、SUI、ETHの量子耐性比較は、Mike05102が運営するCrypto Intelligenceの編集資料です。日英の要約作成と一次資料の照合にAI支援を使用しています。独立査読は実施していません。'
               if ja else 'Crypto Intelligence, operated by Mike05102, publishes the BTC, SOL, XRP, SUI and ETH quantum-readiness comparison. Its Japanese and English summaries and primary-source checks use AI assistance. The comparison has not been independently peer reviewed.')
    verification = ('仕様草案やプロジェクト公式発表の記述を照合し、草案、試験、本番での機能対応、利用者の鍵移行を区別します。公表日と目標時期を分け、日程の確定や稼働を資料で確認できない場合はその旨を記載します。自動取得は新着資料の確認に使い、要約の正確性を保証するものではありません。'
                    if ja else 'We compare the wording of draft specifications and official project announcements. We distinguish drafts, tests, mainnet feature support and users’ key migration, and keep publication dates separate from targets. We flag dates or deployments that the sources do not confirm. Automated checks track new material. They do not validate the summaries.')
    corrections = ('誤りの報告には、対象ページ、修正が必要な記述、確認日または観測時刻、一次資料のURLを添えてください。投稿は公開されます。メールアドレスや機密情報は記載しないでください。報告と対応はIssue、本文の変更は公開リポジトリの履歴で確認できます。'
                   if ja else 'Include the affected page, the wording to check, the observation date or time, and the primary-source URL. Issues are public. Leave out email addresses and confidential information. The report and its resolution can be checked in the issue, and text changes in the public repository history.')
    report = 'GitHubで訂正を報告する（公開）' if ja else 'Report a correction on GitHub (public)'
    history = '訂正報告の一覧' if ja else 'Public issue list'
    labels = ('提供元・利用許諾の台帳', '判定の定義と過去検証', '観測と判定の充足率', '公開データのOpenAPI定義') if ja else (
              'Source and reuse terms ledger', 'Definitions and historical study', 'Observation and signal coverage', 'OpenAPI definition')
    paths = (SOURCE_LEDGER, base + '#spike-study', '/signal-coverage.json', '/openapi.json')
    links = ''.join(f'<li><a href="{escape(path, quote=True)}">{escape(label)}</a></li>' for path,label in zip(paths,labels))
    return (f'<section class="motion-panel" id="research-policy"><h2>{heading}</h2>'
            f'<p>{escape(methods)}</p><p>{escape(schedule)}</p><ul>{links}</ul>'
            f'<h3>{"量子耐性比較の編集と検証" if ja else "Editing and checking the quantum-readiness comparison"}</h3>'
            f'<p>{escape(authors)}</p><p>{escape(verification)}</p>'
            f'<h3 id="research-corrections">{"訂正を報告する" if ja else "Report a correction"}</h3>'
            f'<p>{escape(corrections)}</p><p><a href="{RESEARCH_CORRECTIONS}">{report}</a> · '
            f'<a href="{CONTACT}">{history}</a></p></section>')


def write_policies(output, origin, public, *, analytics=False, ads=False):
    paths = []
    for slug, translations in PAGES.items():
        for language, (title, sections) in translations.items():
            base = '/en/' if language == 'en' else '/'
            path = f'{base}{slug}/'
            alternate = f'/en/{slug}/' if language == 'ja' else f'/{slug}/'
            headings = ''
            for name, content in sections:
                if ads and name in ('広告とCookie', 'Advertising and cookies'):
                    label = 'Googleによるデータ利用' if language == 'ja' else 'How Google uses data'
                    content = escape(AD_PRIVACY[language]) + (
                        f' <a href="https://policies.google.com/technologies/partner-sites">{label}</a>')
                else:
                    content = escape(content)
                headings += f'<section class="motion-panel"><h2>{escape(name)}</h2><p>{content}</p></section>'
            if analytics and slug == 'privacy':
                label, description = (('アクセス解析', 'Cloudflare Web Analyticsで閲覧と表示速度を集計します。計測に広告Cookieは使用しません。') if language == 'ja' else
                                      ('Site analytics', 'Cloudflare Web Analytics measures visits and page performance without advertising cookies.'))
                headings += f'<section class="motion-panel"><h2>{label}</h2><p>{description}</p></section>'
            if slug == 'terms':
                headings += research_policy(language, base)
                if public:
                    ja = language == 'ja'
                    title = 'サイト協賛のお問い合わせ' if ja else 'Website sponsorship inquiries'
                    prompt = ('企業・団体名、公式サイト、掲載したい内容の概要をご記入ください。メールアドレス、個人情報、支払い情報は記入しないでください。'
                              if ja else 'Provide your organization name, official website and a short description of the proposed sponsorship. Leave out email addresses, personal information and payment details.')
                    url = CONTACT + '/new?' + urlencode({'title': title, 'body': prompt})
                    policy = ('サイトの運営を支援する協賛のご相談を受け付けます。掲載する場合は広告・協賛と明示し、協賛先は編集内容や分析結果に関与しません。'
                              if ja else 'We accept inquiries about sponsorship to support the site. Any placement will be labeled as sponsored. Sponsors have no role in editorial decisions or analysis results.')
                    label = '協賛の相談を投稿する（公開GitHub）' if ja else 'Start a sponsorship inquiry (public GitHub)'
                    headings += (f'<section class="motion-panel" id="sponsorship"><h2>{title}</h2>'
                                 f'<p>{policy}</p><p>{prompt}</p><p><a href="{escape(url, quote=True)}">{label}</a></p></section>')
            noindex = '' if public else '<meta name="robots" content="noindex,nofollow">'
            localized_contact = 'Contact and corrections (public GitHub)' if language == 'en' else '問い合わせ・訂正窓口（公開GitHub）'
            description = DESCRIPTIONS[slug][language]
            schema = json.dumps({
                '@context': 'https://schema.org', '@type': 'WebPage',
                '@id': origin + path + '#webpage', 'url': origin + path, 'inLanguage': language,
                'name': title, 'description': description, 'isPartOf': {'@id': origin + '/#website'},
            }).replace('<', '\\u003c')
            content = f'''<!doctype html>
<html lang="{language}">
<head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
{noindex}
<meta name="description" content="{escape(description, quote=True)}">
<script type="application/ld+json">{schema}</script>
<link rel="canonical" href="{origin}{path}">
<link rel="alternate" hreflang="ja" href="{origin}/{slug}/">
<link rel="alternate" hreflang="en" href="{origin}/en/{slug}/">
<link rel="alternate" hreflang="x-default" href="{origin}/{slug}/">
<link rel="stylesheet" href="/world.css"><link rel="stylesheet" href="/crypto.css">
<script type="module" src="/policy-language.mjs"></script>
<title>{escape(title)} · Crypto Intelligence</title>
</head>
<body>
<header class="world-header"><a href="{base}">Crypto Intelligence</a>
<a lang="{'ja' if language == 'en' else 'en'}" href="{alternate}">{'日本語' if language == 'en' else 'English'}</a></header>
<main class="world-main world-article"><h1>{escape(title)}</h1>{headings}
<p><a href="{CONTACT}">{localized_contact}</a></p>
</main></body></html>'''
            target = output / path.strip('/') / 'index.html'
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(content, encoding='utf-8')
            paths.append(path)
    return paths
