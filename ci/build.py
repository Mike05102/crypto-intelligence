"""Create a local research artifact. External data publication is gated separately."""
import json
import os
import re
import shutil
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path
from PIL import Image

from ci.forward import read as read_forward_ledger, summarize as summarize_forward
from ci import listings
from ci import timed_inputs, chart_archive, coinlore, btc_coinlore_daily
from ci.reference_archive import SLOT
from ci.signal_coverage import coverage as signal_coverage, write_coverage_csv, COVERAGE_CSV
from ci.turnover import ARCHIVE as TURNOVER_ARCHIVE, baseline_progress, merge as merge_turnover, save_daily, saved_rows
from ci.market import collect
from ci.market_table import SLUGS, collect as collect_tickers
from ci.market_search import asset_search_names
from ci.market_periods import period_payload
from ci.home import panels as home_panels
from ci.briefing import spot_symbols
from ci.turnover_followthrough import summarize as turnover_followthrough
from ci.official_news import catalog as news_catalog
from ci.reference_archive import coverage, last_saved, read as read_reference_archive, write as write_reference_archive
from ci.sources import SOL_TURNOVER, SPECTRUM_LIVE, TON_NATIVE_IDENTITY
from ci.registry_log import append as append_registry, notes as registry_notes, read as read_registry
from ci.refresh_receipt import read as read_refresh_receipt
from ci.signals import analyze
from ci.site import metadata,news_saved_projection
from ci.sol_turnover import append as append_sol_turnover, read as read_sol_turnover
from ci.turnover import append as append_turnover, coverage as turnover_coverage, read as read_turnover, write as write_turnover


def serialize(value):
    if isinstance(value, Decimal):
        return str(value)
    raise TypeError(type(value).__name__)


def write_event_archive(output, signals, built_at):
    events = signals['events']
    (output / 'signal-events.json').write_text(json.dumps(dict(built_at=built_at, events=events),
        ensure_ascii=False, allow_nan=False, default=serialize, separators=(',', ':')), encoding='utf-8')
    by_rule = {rule: [] for rule in signals['rules']}
    for event in events:
        by_rule[event['id']].append(event)
    recent_day = max((event['time'] for event in events if event['id'] == 'CI-S06'), default=0) - 7 * 86400
    latest = []
    for rule, entries in by_rule.items():
        indices = set(range(max(0, len(entries) - 12), len(entries)))
        if rule == 'CI-S06':
            indices.update(i for i, event in enumerate(entries) if event['time'] >= recent_day)
        if rule == 'CI-S08':
            # New venue announcements must not crowd out the only event for an older asset.
            indices.update({event['symbol']: i for i, event in enumerate(entries)}.values())
        latest.extend(entries[i] for i in sorted(indices))
    signals.update(events=sorted(latest, key=lambda event: (event['time'], event['symbol'], event['id'])),
                   event_path='signal-events.json', total_events=len(events))


def write_histories(output, history, dirname='history'):
    directory = output / dirname
    directory.mkdir(exist_ok=True)
    files = {}
    for symbol, series in history.items():
        if not re.fullmatch(r'[A-Z0-9]{2,15}', symbol):
            raise ValueError('Invalid market history identifier')
        filename = f'{symbol}.json'
        files[filename] = json.dumps(series, ensure_ascii=False, allow_nan=False, separators=(',', ':'))
        rows = series['rows']
        history[symbol] = {**series, 'row_count': len(rows), 'rows': [dict(end=row['end'], close=row['close'], volume=row['volume']) for row in rows[-90:]],
                           'history_path': f'{dirname}/{filename}'}
    for stale in directory.glob('*.json'):
        if stale.name not in files:
            stale.unlink()
    for filename, content in files.items():
        (directory / filename).write_text(content, encoding='utf-8')


def write_compact_portraits(output, slugs):
    art = output / 'art'
    compact = art / 'compact'
    compact.mkdir(exist_ok=True)
    for slug in slugs:
        original = art / f'{slug}.webp'
        if not original.is_file():
            continue
        with Image.open(original) as image:
            if image.width <= 320:
                continue
            size = (320, round(image.height * 320 / image.width))
            image.resize(size, Image.Resampling.LANCZOS).save(compact / original.name, quality=84, method=4)


def main():
    persist = os.getenv('CI_ARCHIVE_UPDATE') == '1'
    if persist and (listing_inbox := os.getenv('CI_LISTING_INBOX')):
        listings.save(listings.ARCHIVE, listings.read(Path(listing_inbox)))
    market = collect()
    rates = market.pop('ecb_rates')
    ticker_cutoff = datetime.fromisoformat(market['built_at']) - timedelta(hours=1)
    market['latest_tickers'] = collect_tickers({}, rates, ticker_cutoff.isoformat())
    market['coinlore'] = coinlore.collect()
    market['built_at'] = datetime.now(timezone.utc).isoformat()
    market['btc_coinlore_daily'] = btc_coinlore_daily.read(now=datetime.fromisoformat(market['built_at']))
    market['news']['official_feeds'] = news_catalog()
    market['refresh'] = read_refresh_receipt()
    registry = append_registry(read_registry(), market['registry'])
    market['news']['items'].extend(registry_notes(registry))
    market['news']['items'].sort(key=lambda item: item['published_at'] or '', reverse=True)
    market['registry']['observed_editions'] = len(registry)
    reference_observations = read_reference_archive()
    symbols = set(market['quote_audit']['by_asset'])
    market['ticker_slugs'] = {symbol: SLUGS[symbol] for symbol in sorted(symbols & SLUGS.keys())}
    previous = last_saved(reference_observations, market['indicative_usd'], symbols, market['built_at'])
    market['reference_archive'] = dict(coverage(reference_observations), path='reference-observations.json', previous=previous)
    # GRAM is the same TON-native instrument under the project’s newer name.
    # Reference its licensed legacy series without duplicating the backtest universe.
    market['price_series_aliases'] = ({'GRAM': dict(symbol='TON', identity_source=TON_NATIVE_IDENTITY)}
                                      if 'GRAM' in symbols and market['history'].get('TON')
                                      and 'GRAM' not in market['history'] else {})
    retail = {row['symbol'] for row in market['registry']['venue_notices'] if row.get('retail_account_source_url')}
    counts = {
        'usd': set(market['indicative_usd']), 'jpy_reference': set(market['indicative_jpy']),
        'turnover': set(market['rolling_turnover']), 'capitalization': set(market['market_caps']),
        'daily': {symbol for symbol, series in market['history'].items() if series and series['rows']},
        'previous': set(previous),
        'identity_linked_daily': set(market['price_series_aliases']),
    }
    market['data_coverage'] = dict(candidates=len(symbols), retail=len(retail), observations={
        name: dict(candidates=len(available & symbols), retail=len(available & retail)) for name, available in counts.items()})
    turnover = read_turnover()
    if inbox := os.getenv('CI_TURNOVER_INBOX'):
        turnover = merge_turnover(turnover, read_turnover(Path(inbox)), market['built_at'])
    turnover = append_turnover(turnover, market['rolling_turnover'], market['built_at'],
        ranking_symbols=spot_symbols(market['registry'].get('venue_notices',[])))
    if persist:
        write_turnover(turnover, TURNOVER_ARCHIVE)
        save_daily(turnover)
    sol_turnover = append_sol_turnover(read_sol_turnover(), market['sol_turnover'], market['built_at'])
    sol_reference = {row['observed']: row for row in sol_turnover}
    if current_sol := market['sol_turnover']:
        sol_reference[current_sol['observed']] = current_sol
    market['sol_turnover_reference'] = dict(source_url=SOL_TURNOVER,
        rows=[sol_reference[observed] for observed in sorted(sol_reference)])
    market['home_market'] = home_panels(market, turnover, rates, sol_turnover)
    previous_turnover = {}
    for row in turnover:
        for symbol, (_, amount, venues) in row['values'].items():
            if symbol not in market['rolling_turnover'] and symbol in market['quote_audit']['by_asset']:
                previous_turnover[symbol] = dict(volume_usd_24h=amount, time=row['observed'], retrieved=row['retrieved'],
                                                 venues=venues, source_url=SPECTRUM_LIVE)
    market['turnover_archive'] = dict(turnover_coverage(turnover), previous=previous_turnover,
                                      path='turnover-observations.json', baselines=baseline_progress(turnover),
                                      followthrough=turnover_followthrough(turnover,market['built_at']))
    durable = {row['observed'] // SLOT: row for row in turnover}
    durable.update({row['observed'] // SLOT: row for row in saved_rows()})
    market['signal_inputs'] = timed_inputs.merge(market['signal_inputs'], persist=persist)
    market['signals'] = analyze(market, [durable[key] for key in sorted(durable)])
    for series in market.get('supplies', {}).values():
        series.pop('study_days', None)
    market['signals']['forward'] = summarize_forward(read_forward_ledger(), market['history'],
        int(datetime.fromisoformat(market['built_at']).timestamp()))
    for history in market['history'].values():
        history.pop('outcome_rows', None)
    market.pop('signal_inputs', None)
    output = Path('dist')
    output.mkdir(exist_ok=True)
    market['signals']['coverage_path'] = 'signal-coverage.json'
    coverage_report = signal_coverage(market, symbols)
    write_coverage_csv(output / COVERAGE_CSV, coverage_report)
    market['signals']['reference_assets'] = coverage_report['unjudged_with_input']
    market['signals']['current_window_days'] = coverage_report['current_window_days']
    market['signals']['coverage_totals'] = coverage_report['totals']
    (output / market['signals']['coverage_path']).write_text(json.dumps(coverage_report,
        separators=(',', ':'), allow_nan=False), encoding='utf-8')
    (output / 'spike-research.json').write_text(json.dumps(market['signals']['spike_research'],
        separators=(',', ':'), allow_nan=False), encoding='utf-8')
    write_reference_archive(reference_observations, output / market['reference_archive']['path'])
    write_turnover(turnover, output / market['turnover_archive']['path'])
    # Preserve only licensed, final daily observations. Use the retained copy
    # only after every research, price and signal calculation has completed.
    archive_now = datetime.fromisoformat(market['built_at'])
    retained = chart_archive.merge(chart_archive.read(), market['history'], archive_now)
    if persist:
        chart_archive.write(retained)
    write_histories(output, market['history'])
    # A separately labeled chart-only fallback never enters research histories,
    # market cap, home market, signal coverage, or forward outcomes.
    from ci.history import collect_btc_chart_fallback
    market['chart_history'] = chart_archive.fallback(retained, market['history'], symbols, archive_now)
    if 'BTC' in symbols and not market['history'].get('BTC'):
        market['chart_history'].update(collect_btc_chart_fallback(datetime.now(timezone.utc)))
    write_histories(output, market['chart_history'], 'chart-history')
    write_event_archive(output, market['signals'], market['built_at'])
    (output / 'reference-fx.json').write_text(json.dumps(market['reference_jpy'], allow_nan=False,
        separators=(',', ':')), encoding='utf-8')
    market['reference_fx_path'] = 'reference-fx.json'
    for series in market['reference_jpy'].values():
        series['rows'] = [{key: row[key] for key in ('day', 'fx_day', 'end', 'close')} for row in series['rows']]
    market['asset_search_names'] = asset_search_names(market['registry'])
    market['aligned_return_periods'] = period_payload(market)
    shutil.copytree('web', output, dirs_exist_ok=True)
    guide_slugs = metadata(output, market['registry'], market=market)
    # Reuse the exact already-fetched saved news file; no second source query.
    # Attach only the presentation fallback after all market/research work.
    saved_path=output/'news-index-saved.json'
    market['saved_news_receipt']=news_saved_projection(json.loads(saved_path.read_text(encoding='utf-8')) if saved_path.is_file() else {})
    payload = json.dumps(market, ensure_ascii=False, allow_nan=False, default=serialize, separators=(',', ':'))
    if len(payload.encode()) > 8 * 1024 * 1024:
        raise SystemExit('Market snapshot exceeds the configured artifact budget')
    write_compact_portraits(output, guide_slugs)
    revision = os.getenv('CF_PAGES_COMMIT_SHA') or os.getenv('GITHUB_SHA', '')
    if revision and not re.fullmatch(r'[0-9a-f]{40}', revision):
        raise ValueError('Invalid Git revision')
    (output / 'snapshot.json').write_text(json.dumps(dict(revision=revision or None,
        built_at=market['built_at'], sources=list(market['sources']), guide_slugs=guide_slugs,
        refresh=market['refresh'])) + '\n', encoding='utf-8')
    temporary = output / 'market.tmp'
    temporary.write_text(payload, encoding='utf-8')
    temporary.replace(output / 'market.json')
    print(f"{len(market['registry']['operators'])} FSA operators; "
          f"{len({row['symbol'] for row in market['quotes']})} quoted symbols; "
          f"{sum(history is not None for history in market['history'].values())} daily series; "
          f"{market['signals']['total_events']} observed rule events")


if __name__ == '__main__':
    main()
