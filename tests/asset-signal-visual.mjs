import assert from 'node:assert/strict';
import {mkdir} from 'node:fs/promises';
import {join} from 'node:path';

export async function verifyAssetSignals(browser, base, output, viewport) {
  const page = await browser.newPage({viewport, isMobile:true, hasTouch:true});
  const errors = [];
  page.on('pageerror', error => errors.push(error.message));
  const examples = [
    ['BTC','chart','CI-S01'], ['BTC','chart','CI-S06'], ['ETH','fundamentals','CI-S03'],
    ['APE','fundamentals','CI-S04'], ['ARB','fundamentals','CI-S05'],
    ['GRAM','fundamentals','CI-S02'], ['GRAM','news','CI-S08'],
  ];
  await mkdir(output, {recursive:true});
  try {
    await page.goto(base + '#signals/BTC/chart');
    const index = page.locator('.asset-signal-overview');
    await index.getByRole('link').last().waitFor();
    assert.equal(await index.getByRole('link').count(), 8);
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
      await index.locator(`a[href="#signals/${symbol}/${section}/${id}"]`).tap();
      await page.waitForURL(url => url.hash === '#signals/' + symbol + '/' + section + '/' + id);
      const card = page.locator('#asset-' + id);
      const chart = card.locator('svg.price-plot').first();
      await chart.waitFor();
      assert.equal(await chart.locator('xpath=ancestor::details[not(@open)]').count(), 0);
      const graph = await chart.innerHTML();
      assert.doesNotMatch(graph, /NaN|Infinity/);
      const source = market.signals.coverage[id][symbol];
      if (source) {
        const format = new Intl.NumberFormat('ja-JP', {maximumSignificantDigits:7});
        const key = {'CI-S06':'close','CI-S03':'active_addresses_count','CI-S04':'multiple',
          'CI-S05':'scheduled','CI-S02':'current_balance','CI-S08':'after_close'}[id];
        if (key && Number.isFinite(source.values[key])) assert((await card.innerText()).includes(format.format(source.values[key])));
        if (id === 'CI-S05' && source.values.release_days?.length) {
          assert((await card.locator('output').first().innerText()).includes(source.values.release_days.at(-1)));
        }
      } else if (id === 'CI-S01') {
        assert.match(await card.innerText(), /データ不足|判定済み・該当なし|参考値のみ|対象外|更新失敗/);
        await card.getByText('参考24時間出来高', {exact:true}).waitFor();
        assert.match(await card.innerText(), /提供元の30日中央値|日不足/);
      }
      assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1));
      const capture = viewport.width > viewport.height ? chart : card.locator('h3').first();
      await capture.evaluate(el => el.scrollIntoView({block:'start',behavior:'instant'}));
      await page.screenshot({path:join(output,symbol + '-' + id + '.png')});
    }
    await index.locator('a[data-rule="CI-S07"]').tap();
    const spread = page.locator('#asset-CI-S07');
    await spread.waitFor();
    assert.match(await spread.innerText(), /同期板は未収録/);
    assert.equal(await spread.locator('.signal-figures').count(), 0);
    assert.equal(await spread.locator('svg').count(), 0);
    await page.locator('#language').tap();
    await spread.getByText('Insufficient data', {exact:true}).waitFor();
    await spread.getByText('Price impact unverified', {exact:true}).waitFor();
    assert.equal(await page.locator('#observed:visible').count(), 0);
    assert.deepEqual(errors, []);
  } finally {
    await page.close();
  }
}
