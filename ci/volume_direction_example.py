"""Retrospective same-close examples from the existing licensed TON DEX pool."""
from datetime import datetime, timezone
from html import escape
from math import isfinite
from ci.briefing import href
from ci.network_signals import timestamp
from ci.signals import DAY, pool_volume
from ci.sources import TON_DEX, TON_DEX_POOL, TON_DEX_TERMS


def sample(market):
    if not market:
        return None
    try:
        panel = market['dex_activity']
        if (panel['symbol'], panel['price_symbol'], panel['chain'], panel['pair'], panel['venue'],
            panel['pool'], panel['source_url'], panel['license_url']) != (
            'GRAM','TON','TON','GRAM/USDT','STON.fi v2',TON_DEX_POOL,TON_DEX,TON_DEX_TERMS):
            return None
        built = timestamp(market['built_at'])
        rows = panel['rows']
        ends=set()
        for row in rows:
            end=row['end']
            if (type(end) is not int or end % DAY or row['start'] != end-DAY or end in ends
                or not end <= timestamp(row['published_at']) <= timestamp(row['retrieved_at']) <= built
                or any(type(row[k]) not in (int,float) or not isfinite(row[k]) or row[k]<=0 for k in ('close','volume'))):
                return None
            ends.add(end)
        if list(sorted(ends)) != [row['end'] for row in rows]:
            return None
        records=[]
        def record(rule,symbol,end,values,matched,sources,available,retrieved):
            # At each confirmed close the volume ratio and close move are both
            # observed; this is never a forecast or simulated entry.
            records.append(dict(end=end,ratio=values['volume_ratio'],change=values['close_change'],matched=matched))
        count,_ = pool_volume(panel,market['built_at'],record)
        if count!=len(records) or not count:
            return None
        high=[r for r in records if r['ratio']>=2]
        groups=lambda data: [sum(r['change']>.03 for r in data),sum(abs(r['change'])<=.03 for r in data),sum(r['change']<-.03 for r in data)]
        return dict(saved=len(rows),count=count,first=records[0]['end'],last=records[-1]['end'],
                    positive=sum(r['change']>0 for r in high),negative=sum(r['change']<0 for r in high),
                    high=high,low_count=count-len(high),high_groups=groups(high),
                    low_groups=groups([r for r in records if r['ratio']<2]))
    except (KeyError,TypeError,ValueError,OverflowError):
        return None


def report(market, language):
    s=sample(market)
    if not s:
        return ''
    ja=language=='ja'
    day=lambda value:datetime.fromtimestamp(value,timezone.utc).strftime('%Y-%m-%d')
    high=s['high'];n=len(high)
    title='出来高が2倍でも価格は上昇するとは限らない：GRAM/USDTの実例' if ja else 'A 2× turnover day is not always a price rise: observed GRAM/USDT examples'
    lead=(f'TONネットワーク内のSTON.fi v2の単一GRAM/USDTプール（旧ティッカーTON）。保存確定日足{s["saved"]}日のうち連続20日比較が可能な{s["count"]}日、UTC終値日付{day(s["first"])}～{day(s["last"])}。残り{s["saved"]-s["count"]}日は直前20日の連続比較条件を満たさず未集計。'
          f'この標本で出来高中央値比2倍以上は{n}日、その日の終値上昇{s["positive"]}日、下落{s["negative"]}日。' if ja else
          f'One GRAM/USDT pool on STON.fi v2 on TON (former ticker TON). {s["count"]} of {s["saved"]} saved daily observations have a comparable contiguous 20-day baseline, UTC close dates {day(s["first"])} to {day(s["last"])}. The other {s["saved"]-s["count"]} days lack an eligible contiguous baseline and are not counted. '
          f'Of {n} days at or above 2× turnover, {s["positive"]} closed higher and {s["negative"]} lower.')
    def table(head,rows,caption):
        return ('<table class="search-report-table"><caption>'+escape(caption)+'</caption><thead><tr>'
                +''.join('<th scope="col">'+escape(x)+'</th>' for x in head)+'</tr></thead><tbody>'
                +''.join('<tr><th scope="row">'+escape(str(r[0]))+'</th>'+''.join('<td>'+escape(str(x))+'</td>' for x in r[1:])+'</tr>' for r in rows)
                +'</tbody></table>')
    counts=table(('出来高比' if ja else 'Turnover ratio','> +3%','±3%','< −3%'),[
        ('≥ 2×',*s['high_groups']),('< 2×',*s['low_groups'])],
        '同じ日の終値変化と出来高比（全比較可能日）' if ja else 'Same-day close change and turnover ratio (all comparable days)')
    events=table(('UTC終値日' if ja else 'UTC close date','倍率' if ja else 'Ratio','終値変化' if ja else 'Close move','CI-S01'),
        [(day(r['end']),f'{r["ratio"]:.2f}×',f'{r["change"]:+.2%}',('条件一致' if ja else 'Matches') if r['matched'] else ('非該当' if ja else 'No match')) for r in high],
        '2倍以上となった全日（判定時点の条件）' if ja else 'All days at or above 2× (same-close criteria)')
    note=('出来高比＝当日USDT建て取引額÷直前20暦日の中央値、価格変化＝当日終値÷前日終値−1。日付は日足区間の終了UTC日。'
          '正式CI-S01はさらに終値変動が±3%以内の場合に限る。条件判定には公表済み確定足を使い、当日の結果と翌日以降の予測を混同しません。'
          'この表は同一プールの少数の過去観測であり、全暗号資産の前兆・将来騰落率・買い圧力を推定したものではありません。7日後の検証は別の区間・価格系列で、欠測を0%の成績と扱いません。' if ja else
          'Turnover ratio = daily USDT turnover ÷ median of the preceding 20 calendar days; close change = current close ÷ prior close − 1. Dates identify UTC interval ends. '
          'Formal CI-S01 additionally requires the close change within ±3%. It uses published completed observations; a same-day observation is not a forward forecast. '
          'This small sample from one pool does not generalize to all crypto, future returns or buy pressure. The separate seven-day study uses different outcome windows and price series; missing outcomes are not zero-percent performance.')
    source=('元データ・再現方法' if ja else 'Source and reproducibility')
    return (f'<section id="volume-direction-case"><h2>{title}</h2><p class="research-answer">{lead}</p>{counts}{events}<p>{note}</p>'
            f'<p>{source}: {href(TON_DEX,"TON analytics")} · {href(TON_DEX_TERMS,"AWS public blockchain data · MIT")} · '
            f'{href("/market.json","保存集計（dex_activity）" if ja else "Saved aggregates (dex_activity)")} · '
            f'{href("https://github.com/Mike05102/crypto-intelligence/blob/main/ci/volume_direction_example.py","判定コード" if ja else "Calculation code")}</p></section>')


def guide_reference(market, language):
    s=sample(market)
    if not s:
        return ''
    ja=language=='ja'
    text=(f'実例：TON内のSTON.fi v2のGRAM/USDT単一プールでは、比較可能{s["count"]}日中出来高2倍以上は{len(s["high"])}日。終値上昇{s["positive"]}日、下落{s["negative"]}日でした。'
          '同日の事後観測であり、前兆の予測精度ではありません。' if ja else
          f'Observed example: one STON.fi v2 GRAM/USDT pool on TON had {len(s["high"])} days at or above 2× turnover among {s["count"]} comparable days. '
          f'{s["positive"]} closed higher and {s["negative"]} lower. This is same-close description, not predictive accuracy.')
    target=('/' if ja else '/en/')+'price-move-research/#volume-direction-case'
    return f'<p id="volume-direction-example-link">{escape(text)} {href(target,"観測日別の実数・計算方法を見る" if ja else "See dated examples and calculation")}</p>'
