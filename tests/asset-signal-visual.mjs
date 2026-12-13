import assert from 'node:assert/strict';
import {mkdir} from 'node:fs/promises';
import {join} from 'node:path';

export async function verifyAssetSignals(browser, base, output, viewport) {
  const page = await browser.newPage({viewport, isMobile:true, hasTouch:true});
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
    for (const [symbol, section, id] of examples) {
      await page.locator('#signal-asset').selectOption(symbol);
      await page.waitForFunction(asset => decodeURIComponent(location.hash.split('/')[1]) === asset, symbol);
      if ((await picker.inputValue()) !== id) await picker.selectOption(id);
      await page.waitForURL(url => url.hash === '#signals/' + symbol + '/' + section + '/' + id);
      const card = page.locator('#asset-' + id);
      const chart = card.locator('svg.price-plot').first();
      await chart.waitFor();
      assert.equal(await chart.locator('xpath=ancestor::details[not(@open)]').count(), 0);
      const graph = await chart.innerHTML();
      assert.doesNotMatch(graph, /NaN|Infinity/);
      const source = market.signals.coverage[id][symbol];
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
      assert.doesNotMatch(await card.innerText(), /日不足|必要な入力|観測期間|直近の同時刻帯/);
      assert.equal(await page.locator('.asset-signal-result').count(), 1);
      assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1));
      if (viewport.width > viewport.height) await chart.evaluate(el => el.scrollIntoView({block:'start',behavior:'instant'}));
      else await page.evaluate(() => window.scrollTo(0,0));
      await page.screenshot({path:join(output,symbol + '-' + id + '.png')});
      const method = card.locator('.signal-evidence-method > summary').last();
      await method.tap();
      assert(await card.locator('details[open] a[href$="/signal-coverage.json"]').isVisible());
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
