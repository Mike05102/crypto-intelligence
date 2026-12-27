"""Expose per-asset source acceptance and missingness in initial HTML."""
from datetime import datetime
from html import escape
from ci.briefing import href,timestamp
from ci.sources import SPECTRUM_ASSETS,SPECTRUM_LIVE,SOURCES

REASONS={
 'identity_unverified':('同一銘柄であることを確認できない','Asset identity not verified'),
 'ticker_collision':('同じ記号の別銘柄を区別できない','Ticker collision prevents verification'),
 'insufficient_markets':('対象市場数が採用基準未満','Too few qualifying markets'),
 'not_listed':('提供元一覧で同一銘柄を確認できない','Asset not found in provider catalog'),
 'not_published':('提供元が対象項目を未公表','Provider did not publish this field'),
 'nonqualifying_method':('採用条件を満たす複数市場観測がない','No qualifying multi-market observation'),
 'stale':('観測が鮮度基準を超過','Observation older than freshness limit'),
 'publisher_stale':('提供元が古い観測と明示','Provider marked observation stale'),
 'transport_error':('提供元への接続に失敗','Provider could not be reached'),
 'rate_limited':('提供元の取得回数制限','Provider rate limit reached'),
 'catalog_unavailable':('同定用一覧を利用できない','Identity catalog unavailable'),
 'invalid_observation':('観測値または出典の検証に失敗','Value or provenance failed validation'),
 'invalid_response':('配信形式の検証に失敗','Feed format failed validation'),
 'invalid_time':('観測時刻の検証に失敗','Timestamp failed validation'),
 'license_unverified':('配信の再利用許諾を確認できない','Reuse permission not verified'),
 'fx_unavailable':('適格な為替参照値を取得できない','Eligible FX reference unavailable'),
 'usd_unavailable':('適格なUSD参考値なし','No eligible indicative USD observation'),
 'observed':('採用条件を満たす観測あり','Qualifying observation collected'),
 'fresh':('鮮度基準を満たす配信を取得','Feed met freshness criteria'),
}

def reason(state,language):
    return REASONS.get(state,('確認済み観測を特定できない','No verified observation identified'))[int(language!='ja')]

def feed_clocks(feed,expected_url,market,language):
    if not isinstance(feed,dict) or feed.get('source_url')!=expected_url:return ''
    try:
        built=datetime.fromisoformat(market['built_at'])
        retrieved=datetime.fromisoformat(feed['retrieved_at'])
        if built.tzinfo is None or retrieved.tzinfo is None or retrieved>built:return ''
    except (TypeError,ValueError,KeyError):return ''
    ja=language=='ja'
    result=[]
    try:
        observed=datetime.fromisoformat(feed['observed_at'])
        if observed.tzinfo is not None and observed<=retrieved:
            result.append(('配信時刻' if ja else 'Feed observed')+' '+timestamp(feed['observed_at'],language))
    except (TypeError,ValueError,KeyError):pass
    result.append(('取得時刻' if ja else 'Retrieved')+' '+timestamp(feed['retrieved_at'],language))
    return ' · '.join(result)


def status(market,symbol,language):
    audit=(market or {}).get('quote_audit',{})
    row=audit.get('by_asset',{}).get(symbol)
    if not isinstance(row,dict):return ''
    # Avoid repetitive notices on fully covered assets. Report limitations only.
    if row.get('price')=='live' and row.get('turnover')=='observed' and row.get('jpy')=='observed':return ''
    ja=language=='ja'
    fields=[]
    labels={
      'live':('複数市場USD速報','Multi-market USD live feed',SPECTRUM_LIVE,'live'),
      'snapshot':('銘柄一覧のUSD保存観測','Catalog USD observation',SPECTRUM_ASSETS,'catalog'),
      'turnover':('複数市場24時間出来高','Multi-market 24h turnover',SPECTRUM_LIVE,'live'),
      'jpy':('CoinSpectrum USDからの参考円換算','Indicative JPY from CoinSpectrum USD',None,None),
    }
    for key in ('live','snapshot','turnover','jpy'):
        state=row.get(key)
        if not isinstance(state,str):continue
        # Include both live/snapshot outcomes when a fallback was needed; keep
        # other rows focused on missing fields rather than full duplication.
        if state=='observed' and not (key in ('live','snapshot') and row.get('price')!='live'):continue
        jp,en,url,feed=labels[key]
        source=href(SOURCES[url]['attribution'],'CoinSpectrum · CC BY 4.0') if url else ''
        clocks=feed_clocks(audit.get('feeds',{}).get(feed),url,market,language) if url else ''
        fields.append(f'<div data-source-field="{key}" data-source-state="{escape(state,quote=True)}"><dt>{jp if ja else en}</dt>'
                      f'<dd>{escape(reason(state,language))}'
                      +(f'<small>{clocks}{" · " if clocks else ""}{source}</small>' if clocks or source else '')+'</dd></div>')
    if not fields:return ''
    label={'live':('速報採用','Live feed accepted'),'snapshot':('銘柄別保存観測を採用','Catalog observation accepted'),
           'unavailable':('適格参考USD価格は未取得','No eligible indicative USD price')}.get(row.get('price'),('採否未確認','Acceptance unverified'))[int(not ja)]
    title='なぜ一部の価格・出来高が表示されない？' if ja else 'Why are some price or turnover fields missing?'
    note=('CoinSpectrumについて、この銘柄で採用条件を満たしたかを示します。未収録は価格0・取引停止・他配信での未観測を意味しません。'
          '別配信の参考価格や過去の保存値は、それぞれの出典と時点で確認してください。'
          if ja else 'These are acceptance results for CoinSpectrum on this asset. Missing data do not mean a zero price, suspended trading or missing observations in other feeds. '
          'See separately dated alternative feeds and saved observations where available.')
    return (f'<section id="asset-data-status" data-spectrum-price="{escape(str(row.get("price","unknown")),quote=True)}"><h2>{title}</h2>'
            f'<p><strong>CoinSpectrum · {label}</strong></p><dl>{"".join(fields)}</dl><p class="market-meta">{escape(note)}</p></section>')
