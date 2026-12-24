import assert from 'node:assert/strict';
import {mkdir} from 'node:fs/promises';
import {join} from 'node:path';

export async function verifyAssetSignals(browser, base, output, viewport) {
  const page = await browser.newPage({viewport, isMobile:true, hasTouch:true});
  await page.route(url => ['static.cloudflareinsights.com','cloudflareinsights.com'].includes(url.hostname) ||
    url.pathname.startsWith('/cdn-cgi/rum'), route => route.abort());
  const errors = [];
  page.on('pageerror', error => errors.push(error.message));
  const examples = [
    ['BTC','chart','CI-S01'], ['GRAM','chart','CI-S01'], ['BTC','chart','CI-S06'], ['ETH','fundamentals','CI-S03'],
    ['APE','fundamentals','CI-S04'], ['ARB','fundamentals','CI-S05'],
    ['GRAM','fundamentals','CI-S02'], ['GRAM','news','CI-S08'],
  ];
  await mkdir(output, {recursive:true});
  try {
    await page.goto(base + '#signals/BTC/chart');
    const picker = page.locator('#asset-signal-choice');
    await picker.waitFor();
    const {market, coverage} = await page.evaluate(async () => {
      const get = async path => {
        const response = await fetch(path, {cache:'no-store'});
        if (!response.ok) throw Error(path + ' ' + response.status);
        return response.json();
      };
      const market = await get('/market.json');
      return {market, coverage:await get('/' + market.signals.coverage_path)};
    });
    assert.equal(coverage.candidates, market.data_coverage.candidates);
    await page.waitForFunction(expected => document.querySelectorAll('#asset-signal-choice option[value^="CI-"]').length === expected, Object.keys(market.signals.rules).length);
    assert.deepEqual(await picker.locator('option[value^="CI-"]').evaluateAll(options => options.map(option => option.value)),
      Object.keys(market.signals.rules));
    assert.deepEqual(Object.keys(coverage.assets).sort(), Object.keys(market.quote_audit.by_asset).sort());
    for (const [symbol, rules] of Object.entries(coverage.assets)) {
      assert.deepEqual(Object.keys(rules), Object.keys(market.signals.rules));
      for (const [id, row] of Object.entries(rules)) {
        const actual = market.signals.coverage[id][symbol];
        assert.equal(row.checks, actual?.checks ?? 0);
        assert.deepEqual(row.historical, Object.fromEntries((actual?.settled ?? []).map(item => [item.hours,item.count])));
      }
    }
    // A missing licensed BTC history must not erase coverage of the recovery visualization.
    const recovery = Object.entries(market.signals.coverage['CI-S06']).find(([symbol, row]) =>
      symbol !== 'BTC' && row.observations?.filter(point => Number.isFinite(point.values.close) &&
        Number.isFinite(point.values.trigger)).length > 1);
    if (recovery) examples.push([recovery[0], 'chart', 'CI-S06']);
    for (const [symbol, section, id] of examples) {
      await page.locator('#signal-asset').selectOption(symbol);
      await page.waitForFunction(asset => decodeURIComponent(location.hash.split('/')[1]) === asset, symbol);
      if ((await picker.inputValue()) !== id) await picker.selectOption(id);
      await page.waitForURL(url => url.hash === '#signals/' + symbol + '/' + section + '/' + id);
      const card = page.locator('#asset-' + id);
      const source = market.signals.coverage[id][symbol];
      await card.waitFor();
      const chart = card.locator('.signal-evidence-data svg.price-plot').first();
      const history = market.history[market.price_series_aliases?.[symbol]?.symbol ?? symbol];
      const observedPoints = source?.observations ?? (source ? [{values:source.values}] : []);
      const formalChart = source && (id === 'CI-S04' ? observedPoints.length > 1 :
        id === 'CI-S05' ? Boolean(source.values.schedule?.length) :
        id === 'CI-S08' ? Boolean(history?.rows?.length &&
          (source.values.price_window?.length || history.rows.some(point =>
            Math.abs(point.end - (source.values.listing_time ?? Date.parse(source.values.listing_day + 'T00:00:00+09:00') / 1000)) <= 7 * 86400))) :
        true);
      if (formalChart) {
        await chart.waitFor();
        assert.equal(await chart.locator('xpath=ancestor::details[not(@open)]').count(), 0);
        assert.doesNotMatch(await chart.innerHTML(), /NaN|Infinity/);
        assert(await chart.locator('path, rect, circle').count() > 0);
      } else {
        // The absence of priced evidence is legitimate; it must not fabricate a formal chart.
        if (!source || id === 'CI-S04' || id === 'CI-S05' || !history?.rows?.length)
          assert.equal(await chart.count(), 0);
        if (!source) {
          assert.match(await card.locator('.asset-signal-status').innerText(),
            /データ不足|参考値|対象外|更新失敗/);
          assert.equal(await card.locator('.signal-evidence-data').count(), 0);
        }
      }
      if (source) {
        if (id === 'CI-S01') {
          assert.equal(await card.locator('.signal-figures dd:visible').count(), 1);
          assert.doesNotMatch(await card.locator('.asset-signal-status').innerText(), /参考/);
        }
        const format = new Intl.NumberFormat('ja-JP', {maximumSignificantDigits:7});
        const key = {'CI-S06':'close','CI-S03':'active_addresses_count','CI-S04':'multiple',
          'CI-S05':'scheduled','CI-S02':'current_balance','CI-S08':'after_close'}[id];
        if (key && Number.isFinite(source.values[key])) assert((await card.textContent()).includes(format.format(source.values[key])));
        if (id === 'CI-S05' && source.values.release_days?.length) {
          assert((await card.locator('output').first().innerText()).includes(source.values.release_days.at(-1)));
        }
      } else if (id === 'CI-S01') {
        assert.match(await card.innerText(), /データ不足|判定済み・該当なし|参考値のみ|対象外|更新失敗/);
        assert.match(await card.innerText(), /参考/);
      }
      if (id === 'CI-S01' && !source && market.turnover_archive?.by_asset?.[symbol]) {
        const reference = card.locator('.signal-reference svg.price-plot').first();
        await reference.waitFor();
        assert.doesNotMatch(await reference.innerHTML(), /NaN|Infinity/);
        assert.match(await card.innerText(), /参考/);
      }
      if (id === 'CI-S06' && !source && history?.rows?.length) {
        // A primary daily-price reference is valid, but still not a detected rule.
        const reference = card.locator('.signal-reference svg.price-plot').first();
        await reference.waitFor();
        assert.doesNotMatch(await reference.innerHTML(), /NaN|Infinity/);
      }
      assert.doesNotMatch(await card.innerText(), /日不足|必要な入力|観測期間|直近の同時刻帯/);
      assert.equal(await page.locator('.asset-signal-result').count(), 1);
      assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1));
      if (viewport.width > viewport.height && formalChart) await chart.evaluate(el => el.scrollIntoView({block:'start',behavior:'instant'}));
      else await page.evaluate(() => window.scrollTo(0,0));
      await page.screenshot({path:join(output,symbol + '-' + id + '.png')});
      const method = card.locator('.signal-evidence-method > summary').last();
      await method.tap();
      assert(await card.locator('details[open] a[href$="/signal-coverage.json"]').isVisible());
      if (!source) assert.match(await card.innerText(), /必要な入力/);
      else {
        for (const url of source.sources) {
          const entry = market.sources[url];
          if (entry) assert(await card.getByRole('link', {name:entry.publisher + ' · ' + entry.license, exact:true}).first().isVisible());
        }
      }
      if (id === 'CI-S08' && source && !history?.rows?.length)
        assert.match(await card.innerText(), /取扱開始前後の日足は未収録/);
    }
    await picker.selectOption('CI-S07');
    const spread = page.locator('#asset-CI-S07');
    await spread.waitFor();
    assert.match(await spread.innerText(), /板データがありません/);
    assert.equal(await spread.locator('.signal-figures').count(), 0);
    assert.equal(await spread.locator('svg').count(), 0);
    await page.evaluate(() => window.scrollTo(0,0));
    await page.screenshot({path:join(output,'GRAM-CI-S07.png')});
    await page.locator('#language').tap();
    await spread.getByText('Insufficient data', {exact:true}).waitFor();
    await spread.getByText('Licensed synchronized order books are unavailable.', {exact:true}).waitFor();
    assert.equal(await page.locator('#observed:visible').count(), 0);
    assert.deepEqual(errors, []);
  } finally {
    await page.close();
  }
}
