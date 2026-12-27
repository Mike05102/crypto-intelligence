"""Documented spot coverage of operator pairs, based on distinct asset sets."""
from html import escape
from itertools import combinations

from ci.briefing import href, timestamp


def operator_sets(evidence, mode):
    if mode not in ('book','all'):
        return {}
    return {row['id']: dict(name=row['name'],assets={symbol for symbol,modes in row['assets'].items()
                         if (bool(modes.get('order_book')) if mode=='book' else any(modes.values()))})
            for row in evidence}


def pair_coverage(evidence, first, second, mode):
    sets=operator_sets(evidence,mode)
    if first==second or first not in sets or second not in sets:return None
    a,b=sets[first],sets[second]
    universe=set().union(*(row['assets'] for row in sets.values()))
    x,y=a['assets'],b['assets']
    return dict(mode=mode, first=first, second=second, first_name=a['name'],second_name=b['name'],
                first_count=len(x),second_count=len(y),eligible=len(universe),combined=len(x|y),shared=len(x&y),
                extra=len(y-x),additional=sorted(y-x),common=sorted(x&y))


def coverage_examples(evidence):
    """Maxima are evidence counts, not quality scores; include ties."""
    result={}
    for mode in ('book','all'):
        sets=operator_sets(evidence,mode)
        available=sorted((i for i in sets if sets[i]['assets']),key=lambda i:(-len(sets[i]['assets']),sets[i]['name'],i))
        if len(available)<2:continue
        single=available[0];best_count=-1;best=[]
        for first,second in combinations(available,2):
            combined=len(sets[first]['assets']|sets[second]['assets'])
            if combined>best_count:best_count=combined;best=[]
            if combined==best_count:best.append((first,second))
        first,second=best[0];pair=pair_coverage(evidence,first,second,mode)
        result[mode]=dict(pair,single_id=single,single_name=sets[single]['name'],single_count=len(sets[single]['assets']),
                          single_ties=sum(len(sets[i]['assets'])==len(sets[single]['assets']) for i in available),
                          pair_ties=len(best),operators=len(available))
    return result


def render_pair(pair, language):
    ja=language=='ja';base='/' if ja else '/en/'
    attributes=' '.join(f'data-breadth-{key.replace("_","-")}="{escape(str(pair[key]),quote=True)}"' for key in
                        ('mode','first','second','first_count','second_count','eligible','combined','shared','extra'))
    labels=(('1社目の確認数','First operator',pair['first_count']),('2社目の確認数','Second operator',pair['second_count']),
            ('重複を除く合計','Distinct combined',pair['combined']),('両社共通','Shared',pair['shared']),('2社目のみ','Only at second in evidence',pair['extra']))
    stats=''.join(f'<div><dt>{jp if ja else en}</dt><dd>{n}</dd></div>' for jp,en,n in labels)
    def assets(key,title,rows):
        links=' '.join(f'<a data-breadth-symbol="{escape(symbol,quote=True)}" href="{base}assets/{escape(symbol.lower(),quote=True)}/#spot-access">{escape(symbol)}</a>' for symbol in rows)
        return f'<details data-breadth-assets="{key}"><summary>{title} ({len(rows)})</summary><p>{links or ("該当資料なし" if ja else "No matching evidence")}</p></details>'
    scope=(f'{pair["eligible"]}銘柄の比較対象中' if ja else f'Out of {pair["eligible"]} documented tickers')
    return (f'<div id="listing-breadth-result" {attributes}><p role="status" aria-live="polite">{escape(pair["first_name"])} ＋ {escape(pair["second_name"])} · {scope}</p>'
            f'<dl class="listing-breadth-stats">{stats}</dl>'
            +assets('additional','2社目のみの確認銘柄' if ja else 'Assets documented at the second only',pair['additional'])
            +assets('common','両社に資料がある銘柄' if ja else 'Assets documented at both',pair['common'])+'</div>')


def render(evidence, language, reviewed_at=''):
    ja=language=='ja';examples=coverage_examples(evidence)
    if not examples:return ''
    rows=[]
    for mode,row in examples.items():
        label=('現物板取引' if ja else 'Spot order book') if mode=='book' else ('現物全方式' if ja else 'Any spot mode')
        label_detail=(f'{row["eligible"]}銘柄記号・{row["operators"]}業者で公式資料を確認' if ja else f'{row["eligible"]} documented tickers at {row["operators"]} operators')
        first=(f'1社最大 {row["single_count"]}' if ja else f'Largest single {row["single_count"]}')
        combined=(f'2社最大 {row["combined"]}' if ja else f'Largest pair {row["combined"]}')
        names=escape(row['first_name'])+' ＋ '+escape(row['second_name'])
        tie=(f'（最大の組合せ{row["pair_ties"]}組）' if ja else f' ({row["pair_ties"]} tied best pairs)') if row['pair_ties']>1 else ''
        detail=(f'組合せ例：{names}{tie}。共通{row["shared"]}銘柄、2社目のみ{row["extra"]}銘柄。' if ja else f'Example: {names}{tie}. {row["shared"]} shared; {row["extra"]} documented only at the second operator.')
        rows.append(f'<article data-coverage-mode="{mode}" data-coverage-universe="{row["eligible"]}" data-single="{row["single_count"]}" data-pair="{row["combined"]}" data-ties="{row["pair_ties"]}">'
                    f'<h3>{label}</h3><p class="market-meta">{label_detail}</p><p class="breadth-maxima"><strong>{first}</strong> · <strong>{combined}</strong></p>'
                    f'<p>{escape(row["single_name"])} {"（1社の例）" if ja else "(single example)"}</p><p>{detail}</p></article>')
    example=examples.get('book',next(iter(examples.values())))
    def operator_options(selected):
        return ''.join(f'<option value="{escape(row["id"],quote=True)}"{" selected" if row["id"]==selected else ""}>{escape(row["name"])}</option>' for row in evidence)
    mode_options=''.join(f'<option value="{mode}"{" selected" if mode==example["mode"] else ""}>{("現物板取引" if ja else "Spot order book") if mode=="book" else ("現物全方式" if ja else "Any spot mode")}</option>' for mode in ('book','all'))
    heading='取扱銘柄数は1社と2社でどれくらい違う？' if ja else 'How much documented asset coverage does a second exchange add?'
    note=('個人口座・現物方式の公式資料を照合し、同じ銘柄記号の業者間重複を除いた件数です。旧名称・移行前後など異なる記号は同一資産として統合していません。最多の例は購入推奨や安全性・手数料の順位ではありません。未収録は取引不可を意味しません。' if ja else 'Distinct documented ticker symbols across operators, not deduplicated underlying identities across aliases or migrations. Largest-coverage examples are not buying recommendations or safety/fee rankings. Missing documentation is not proof of unavailability.')
    asof=('業者資料の最終確認 ' if ja else 'Latest operator evidence check ')+timestamp(reviewed_at,language) if reviewed_at else ''
    return (f'<section id="listing-breadth"><h2>{heading}</h2><p class="market-meta" id="listing-breadth-reviewed">{asof}</p><div class="listing-breadth-grid">{"".join(rows)}</div><p>{note}</p>'
            f'<p class="market-meta">{href("#registered-operators","業者別資料・登録" if ja else "Operator evidence and register")} · {href("#listing-data","元データCSV" if ja else "Evidence CSV")}</p>'
            f'<details id="listing-breadth-personal"><summary>{"自分の利用予定の2社で比較" if ja else "Compare two operators you choose"}</summary>'
            f'<div id="listing-breadth-controls" hidden><label for="listing-breadth-first">{"1社目" if ja else "First operator"}</label><select id="listing-breadth-first">{operator_options(example["first"])}</select>'
            f'<label for="listing-breadth-second">{"2社目" if ja else "Second operator"}</label><select id="listing-breadth-second">{operator_options(example["second"])}</select>'
            f'<label for="listing-breadth-mode">{"取扱方式" if ja else "Spot mode"}</label><select id="listing-breadth-mode">{mode_options}</select></div>'
            f'{render_pair(example,language)}<p class="market-meta">{"銘柄リンクの公式資料で方式・停止予定等を確認できます。" if ja else "Asset links provide official evidence and notices about spot modes or scheduled suspensions."}</p></details></section>')
