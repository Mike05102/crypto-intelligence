"""Concise, source-linked protocol comparison for the existing asset directory."""
from datetime import datetime
from html import escape
from math import isfinite

from ci.briefing import href, timestamp
from ci.sources import SOURCES

# Concise summaries of the official protocol sources linked from the six
# existing asset guides. These are examples, not exclusive classes or rankings.
CARDS = {
    'BTC': (('ビットコイン','Bitcoin'),
            ('価値の保有・送金','Holding and transferring value'),
            ('PoW（計算作業による合意）','Proof of work (computational work)'),
            ('約2,100万BTCが上限。新規発行量は21万ブロックごとに半減。','About 21 million BTC maximum; the block subsidy halves every 210,000 blocks.'),
            'https://bitcoin.org/en/halving'),
    'ETH': (('イーサリアム','Ethereum'),
            ('スマートコントラクトの実行・手数料・ステーキング','Smart-contract execution, fees and staking'),
            ('PoS（ステークによる合意）','Proof of stake (staked ETH)'),
            ('固定上限なし。報酬による発行と基本手数料の焼却で供給が変動。','No fixed maximum; issuance and base-fee burning change supply.'),
            'https://ethereum.org/what-is-ether/supply/'),
    'XRP': (('リップル（XRP）','XRP'),
            ('XRP Ledger上の送金・価値の移転','Payments and value transfer on the XRP Ledger'),
            ('バリデーターによる台帳合意（採掘を使わない）','Validator ledger consensus (no mining)'),
            ('開始時に1,000億XRP。新規発行はなく、手数料で焼却。','The original 100 billion XRP cannot be increased; fees burn XRP.'),
            'https://xrpl.org/about/xrp'),
    'SOL': (('ソラナ','Solana'),
            ('アプリ・取引・決済の手数料とステーキング','Fees and staking for applications, trading and payments'),
            ('PoS（Proof of Historyで順序付けを補助）','Proof of stake, with Proof of History assisting ordering'),
            ('インフレ報酬と手数料の仕組みにより供給が変動。','Inflationary rewards and fee mechanisms change supply.'),
            'https://solana.com/staking'),
    'ADA': (('カルダノ','Cardano'),
            ('手数料・委任・ガバナンス','Fees, delegation and governance'),
            ('Ouroboros系PoS・拡張UTXO','Ouroboros proof of stake and extended UTXO'),
            ('450億ADAが上限。準備金からの配分と手数料が報酬を構成。','45 billion ADA cap; reserve distributions and fees fund rewards.'),
            'https://cardano.org/what-is-cardano/'),
    'DOGE': (('ドージコイン','Dogecoin'),
            ('送金・少額のチップ','Payments and tipping'),
            ('Scrypt PoW・他チェーンとのマージマイニング','Scrypt proof of work and merged mining'),
            ('現行の補助金は1ブロック1万DOGE。固定総供給上限なし。','Current block subsidy 10,000 DOGE; no fixed total supply cap.'),
            'https://dogecoin.com/dogepedia/articles/what-is-a-miner/'),
}


def operator_counts(registry):
    known = {operator['id'] for operator in registry['operators']}
    counts = {symbol:set() for symbol in CARDS}
    for row in registry.get('venue_notices',[]):
        symbol = row.get('symbol')
        if (symbol in counts and row.get('operator_id') in known and row.get('retail_account_source_url')
                and row.get('state') == 'spot_modes_listed'
                and set(row.get('modes',[])) & {'order_book','dealer','brokered_dealer'}):
            counts[symbol].add(row['operator_id'])
    return {symbol:len(ids) for symbol,ids in counts.items()}


def actual_network(market, symbol, language):
    """Show only source-linked native transaction observations, never a usage ranking."""
    ja = language == 'ja'
    missing = ('同じ定義のネイティブ取引観測は未収録です。利用がないという意味ではありません。'
               if ja else 'No native-transaction observation under this definition has been collected. This does not mean no activity.')
    row = (market or {}).get('network_activities',{}).get(symbol)
    if not row or row.get('scope') != 'native_transactions':
        return '<p>'+escape(missing)+'</p>'
    try:
        newest = row['latest']
        observed = datetime.fromisoformat(newest['time'])
        retrieved = datetime.fromisoformat(row['retrieved_at'])
        cutoff = datetime.fromisoformat(market['built_at'])
        values = (newest['active_addresses'],newest['transactions'])
        urls = row['source_urls']
        if (not observed <= retrieved <= cutoff or not urls
                or any(url not in SOURCES for url in urls)
                or any(type(v) not in (float,int) or not isfinite(v) or v < 0 or int(v) != v for v in values)):
            raise ValueError
    except (ValueError,TypeError,KeyError,OverflowError):
        return '<p>'+escape(missing)+'</p>'
    label = (f'アクティブアドレス {values[0]:,.0f} · 取引件数 {values[1]:,.0f}' if ja else
             f'Active addresses {values[0]:,.0f} · transactions {values[1]:,.0f}')
    refs = ' · '.join(href(SOURCES[url].get('attribution',url),f'{SOURCES[url]["publisher"]} {i}')
                      for i,url in enumerate(urls,1))
    return (f'<p class="core-observation" data-observed="{escape(newest["time"],quote=True)}" '
            f'data-addresses="{int(values[0])}" data-transactions="{int(values[1])}"><strong>{escape(label)}</strong></p>'
            f'<p>{"観測" if ja else "Observed"} {timestamp(newest["time"],language)} · '
            f'{"取得" if ja else "Retrieved"} {timestamp(row["retrieved_at"],language)} · {refs}</p>')


# Short forms of the source-backed CARDS values, not additional market claims.
QUICK = {
    'BTC': (('価値移転・保存','Value transfer / holding'), ('PoW','PoW'), ('約2,100万上限','~21M cap')),
    'ETH': (('アプリ・契約','Apps / contracts'), ('PoS','PoS'), ('固定上限なし','No fixed cap')),
    'XRP': (('送金・価値移転','Payments / transfer'), ('台帳合意','Ledger consensus'), ('初期1,000億・焼却','100B initial / burns')),
    'SOL': (('アプリ・取引','Apps / trading'), ('PoS + PoH','PoS + PoH'), ('報酬・手数料で変動','Rewards / fees')),
    'ADA': (('委任・統治','Delegation / governance'), ('PoS','PoS'), ('450億上限','45B cap')),
    'DOGE': (('送金・チップ','Payments / tips'), ('PoW','PoW'), ('固定上限なし','No fixed cap')),
}

def quick_comparison(symbols, language):
    ja = language == 'ja'
    lang = int(not ja)
    headings = ('銘柄','代表用途','合意','供給ルール') if ja else ('Asset','Typical use','Consensus','Supply rule')
    rows = []
    for symbol in symbols:
        rows.append(f'<tr data-quick-asset="{symbol}"><th scope="row">{href("#compare-"+symbol.lower(),symbol)}</th>'
                    + ''.join(f'<td>{escape(value[lang])}</td>' for value in QUICK[symbol]) + '</tr>')
    caption = f'主要{len(symbols)}銘柄の違いを一目で比較' if ja else f'{len(symbols)} major assets at a glance'
    note = ('同じPoSでも設計は異なります。固定上限は現在の流通量ではありません。銘柄をタップすると公式資料・ネットワーク観測・国内取扱根拠へ移動します。'
            if ja else 'PoS designs differ. Supply caps are not circulating supply. Tap an asset for official sources, network observations and domestic listing evidence.')
    return (f'<div class="core-quick"><table id="core-quick-table"><caption>{escape(caption)}</caption><thead><tr>'
            + ''.join(f'<th scope="col">{escape(heading)}</th>' for heading in headings)
            + '</tr></thead><tbody>' + ''.join(rows) + '</tbody></table>'
            + f'<p class="market-meta">{escape(note)} {href("#all-assets","全銘柄を名前で検索" if ja else "Search all asset names")}</p></div>')


STAKE_REVIEWED='2027-01-03'
STAKE_SOURCES={
    'ETH':'https://ethereum.org/staking/withdrawals/',
    'SOL':'https://solana.com/developers/docs/references/staking/stake-accounts',
    'ADA':'https://docs.cardano.org/learn/delegation/',
    'SBI':'https://www.sbivc.co.jp/services/staking',
}

def staking_release_link(symbols,symbol,language):
    if not {'ETH','SOL','ADA'} <= set(symbols) or symbol not in {'ETH','SOL','ADA'}:
        return ''
    labels={
        'ETH':('ETHの終了待ち行列と他銘柄の解除条件を比較','Compare ETH exit queues with other staking rules'),
        'SOL':('SOLのエポック境界での解除と他銘柄を比較','Compare SOL epoch-boundary deactivation with other staking rules'),
        'ADA':('ADAの通常委任はロックなし：ETH・SOLとの違い','Ordinary ADA delegation is not locked: compare ETH and SOL'),
    }
    url=('/en' if language=='en' else '')+'/assets/#staking-release-comparison'
    return f'<p class="research-answer" id="staking-release-link">{href(url,labels[symbol][language=="en"])}</p>'

def staking_release_comparison(symbols,language):
    if not {'ETH','SOL','ADA'} <= set(symbols):
        return ''
    ja=language=='ja'
    heading='ETH・SOL・ADAのステーキング解除：同じPoSでも違う' if ja else 'ETH, SOL and ADA: different native staking release rules'
    rows=(
        ('ETH','自己運用バリデーターは終了待ち行列を経て全残高を引き出す。混雑で変動。'),
        ('SOL','委任先を無効化してから引き出す。エポック境界で進み、複数エポック必要な場合あり。'),
        ('ADA','通常委任ではADAをロックしないため、委任中も使用できる。'),
    ) if ja else (
        ('ETH','A self-operated validator exits through a queue before its full withdrawal; timing varies with demand.'),
        ('SOL','Deactivate delegated stake before withdrawing. Changes occur at epoch boundaries and can take multiple epochs.'),
        ('ADA','Ordinary delegation does not lock ADA; holders can spend it while delegated.'),
    )
    basis=('自己ウォレットや自前バリデーターの仕組みです。ETHのプール・LST（リキッドステーキングトークン）などでは別の契約が適用され、固定の解除日数を保証する比較ではありません。'
           if ja else 'These are native wallet or independent validator mechanisms. ETH pools and liquid staking tokens have separate arrangements; no fixed exit duration is guaranteed here.')
    venue=('国内取引所は別の仕組みです。SBI VCトレードは口座保有によるサービスで、売却・売却代金の出金が可能と公表。ETH・SOL等では預かり全量をステーキングしない場合があります。'
           '実際の受付、約定、出金制限・審査は別であり、オンチェーンの解除待ち時間と同一視できません。'
           if ja else 'Exchange services are different. SBI VC Trade describes an account-holding service with selling and withdrawal of sale proceeds available; not all custodied ETH or SOL may be staked. Actual order acceptance, execution, withdrawal restrictions and checks remain separate from on-chain exit timing.')
    head=('銘柄','自己運用・通常委任の解除条件','公式資料') if ja else ('Asset','Native exit conditions','Official source')
    ref_label='公式仕様' if ja else 'Official docs'
    trs=''.join(f'<tr><th scope="row">{symbol}</th><td>{escape(note)}</td><td>{href(STAKE_SOURCES[symbol],ref_label)}</td></tr>' for symbol,note in rows)
    return (f'<section id="staking-release-comparison"><h2>{escape(heading)}</h2><table class="search-report-table"><thead><tr>'
            +''.join(f'<th scope="col">{escape(x)}</th>' for x in head)+f'</tr></thead><tbody>{trs}</tbody></table>'
            +f'<p>{escape(basis)}</p><p>{escape(venue)} {href(STAKE_SOURCES["SBI"],"SBI VC公式サービス条件" if ja else "SBI VC official service terms")}</p>'
            +f'<p><time datetime="{STAKE_REVIEWED}">{"2027年1月3日確認" if ja else "Reviewed January 3, 2027 JST"}</time></p></section>')


def comparison(market, registry, records, language):
    if not market:
        return ''
    ja = language == 'ja'
    lang = int(not ja)
    symbols = [symbol for symbol in CARDS if symbol in records]
    if len(symbols) < 2:
        return ''
    counts = operator_counts(registry)
    base='/' if ja else '/en/'
    heading = '仮想通貨の種類と特徴：主要銘柄の用途・技術・供給を比較' if ja else 'Crypto asset types compared: utility, technology and supply'
    intro = ('同じ仮想通貨でも、価値移転、アプリの実行、手数料、ガバナンスなど使い道や新規発行のルールが違います。'
             '次の主要銘柄を、価格の高低ではなくネットワークと通貨の設計で比較します。'
             if ja else 'Crypto assets have different purposes: transferring value, running applications, paying fees or governance. '
             'Compare these major examples by network design and supply rules rather than by price.')
    explain = ('PoWは計算作業、PoSはステークを使って合意する方式です。XRP Ledgerはバリデーター間の台帳合意を使います。'
               'これは代表的な使い道の比較で、用途を排他的に分類したものではありません。供給上限は価格上昇を保証しません。'
               if ja else 'Proof of work uses computational work; proof of stake uses staked assets. The XRP Ledger uses validator consensus. '
               'These are representative uses, not exclusive categories. A supply cap does not guarantee price gains.')
    observation_note = ('観測上のアドレス数は利用者人数ではなく、台帳の取引件数は取引所の売買件数とは異なります。'
                        'チェーン間で計数方法が異なり得るため、利用実績の順位として使いません。取扱件数は個人口座の現物取扱資料を確認できた登録業者数で、現在の取引可否を保証しません。'
                        if ja else 'Address counts are not people; ledger transactions are not exchange trades. Counting methods can differ across chains, so these are not activity rankings. '
                        'Operator counts refer to registered providers with documented spot access for individuals, not guaranteed current order availability.')
    labels=('用途','合意方式','供給') if ja else ('Utility','Consensus','Supply')
    items=[]
    for symbol in symbols:
        name,utility,consensus,supply,extra=CARDS[symbol]
        asset=base+'assets/'+symbol.lower()+'/'
        items.append(f'<article class="core-asset-card" id="compare-{symbol.lower()}" data-compare-asset="{symbol}">'
                     f'<header><img src="/art/{symbol.lower()}.webp" alt="" width="72" height="72" loading="lazy">'
                     f'<h3>{href(asset,name[lang]+" ("+symbol+")")}</h3></header>'
                     '<dl>'+''.join(f'<div><dt>{heading}</dt><dd>{escape(value[lang])}</dd></div>'
                                      for heading,value in zip(labels,(utility,consensus,supply)))+'</dl>'
                     f'<p>{href(records[symbol]["source"],"技術の公式資料" if ja else "Official protocol source")} · '
                     f'{href(extra,"供給の公式資料" if ja else "Official supply source")}</p>'
                     f'<p class="core-asset-access" data-operator-count="{counts[symbol]}">{href(asset+"#spot-access",f"国内現物資料 {counts[symbol]}業者" if ja else f"Japan spot evidence: {counts[symbol]} operators") if counts[symbol] else ("国内個人口座の現物資料未収録" if ja else "No domestic retail spot evidence collected")}</p>'
                     f'<details><summary>{"実際のネットワーク観測" if ja else "Observed network activity"}</summary>'
                     f'{actual_network(market,symbol,language)}</details></article>')
    return (f'<section id="asset-purpose-compare">{quick_comparison(symbols,language)}<h2>{escape(heading)}</h2><p>{escape(intro)}</p>'
            f'<p>{href("#all-assets","全銘柄一覧に移動" if ja else "Jump to all asset guides")}</p>'
            f'<p class="research-answer">{escape(explain)}</p>'
            f'<div class="core-asset-grid">{"".join(items)}</div>'
            f'<p class="market-meta">{escape(observation_note)}</p>' + staking_release_comparison(symbols,language) + '</section>')
