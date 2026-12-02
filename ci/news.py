"""Bilingual factual notes from permitted official sources."""
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from urllib.error import URLError
from urllib.parse import urlsplit
from xml.etree import ElementTree

from ci.market import get
from ci.sources import FSA_NEWS

XRP = {
    'id': 'xrpl-xls-66-review-2026-12-02', 'symbol': 'XRP', 'category': 'protocol',
    'state': 'schedule_unverified', 'published_at': None, 'event_date': None,
    'reviewed_at': '2026-12-02',
    'url': 'https://xrpl.org/resources/known-amendments#lendingprotocol',
    'related': 'https://xls.xrpl.org/xls/XLS-0066-lending-protocol.html',
    'title': ['XRPL融資機能の有効化時期を確認', 'XRPL lending activation review'],
    'change': ['公式仕様ではXLS-66は改正提案。公式一覧では最新安定版の既定投票は反対と記載されている。延期日と現時点の票数は一次情報で確認できていない。',
               'XLS-66 is an amendment proposal. The official amendments reference lists the latest stable release’s default vote as No. A postponement date and a current vote count remain unverified from primary sources.'],
    'why': ['既定票と実際のバリデーター投票は別であり、提案の公開だけではメインネットで利用できることを示さない。',
            'Default votes and actual validator votes are distinct. Publication of a proposal does not establish mainnet availability.'],
    'next': ['公式改正一覧でメインネットの有効化状態を確認する。', 'Check the official amendments reference for mainnet activation.'],
}


def parse(body, retrieved):
    root = ElementTree.fromstring(body)
    channel = root.find('channel')
    if channel is None:
        raise ValueError('Unexpected RSS schema')
    notes = {}
    for item in channel.findall('item'):
        headline = item.findtext('title') or ''
        if not any(term in headline for term in ('暗号資産', '仮想通貨', 'ステーブルコイン')):
            continue
        url = item.findtext('link') or ''
        address = urlsplit(url)
        if address.scheme != 'https' or address.netloc != 'www.fsa.go.jp':
            continue
        raw = (item.findtext('pubDate') or '').replace(' JST', ' +0900')
        try:
            published = parsedate_to_datetime(raw)
        except ValueError:
            continue
        if published.tzinfo is None or published > datetime.fromisoformat(retrieved):
            continue
        warning = '無登録' in headline
        notes[url] = dict(id=url, symbol=None, category='regulation', state='published', url=url,
                          published_at=published.astimezone(timezone.utc).isoformat(), event_date=None,
                          retrieved_at=retrieved,
                          title=['金融庁が無登録交換業者への注意情報を更新', 'FSA updates notice on unregistered exchange operators']
                                if warning else ['金融庁の暗号資産関連情報', 'FSA issues a crypto-related notice'],
                          change=['無登録の交換業者に関する当局の情報が更新された。', 'Japan’s regulator updated its information on unregistered exchange operators.']
                                 if warning else ['金融庁が暗号資産に関連する情報を公表した。', 'Japan’s regulator published a crypto-related notice.'],
                          why=['国内の登録状況を確認するための資料。個別銘柄の上場を示すものではない。', 'The notice provides regulatory context. It does not establish an individual asset listing.'],
                          next=['公式資料で対象、適用日、変更内容を確認する。', 'Check the official notice for scope, effective date and details.'])
    return sorted(notes.values(), key=lambda row: row['published_at'], reverse=True)


def collect():
    try:
        body, retrieved = get(FSA_NEWS, 21600)
        entries = parse(body, retrieved)
    except (ValueError, TypeError, URLError, TimeoutError, ElementTree.ParseError):
        return dict(feed_state='unavailable', items=[XRP])
    return dict(feed_state='observed', retrieved_at=retrieved, items=[*entries, XRP])
