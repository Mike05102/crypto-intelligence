import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {createRequire} from 'node:module';
const {chromium, webkit} = createRequire(import.meta.url)('playwright');
const engine = process.env.CI_WEBKIT === '1' ? webkit : chromium;
const production = readFileSync(new URL('../data/character-production.csv', import.meta.url), 'utf8')
  .split('\n').map(row => row.split(',')).filter(([, , state]) => state === 'art_and_masks_present')
  .map(([symbol]) => symbol);

const browser = await engine.launch({
  ...(engine === chromium ? {executablePath: process.env.CI_CHROMIUM ?? undefined, args: ['--no-sandbox']} : {}),
  ...(process.env.CI_BROWSER_PROXY ? {proxy: {server: process.env.CI_BROWSER_PROXY}} : {}),
});
try {
  for (const viewport of [{width: 390, height: 844}, {width: 844, height: 390}, {width: 1440, height: 900}]) {
    const page = await browser.newPage({viewport, isMobile: viewport.width < 1000, hasTouch: viewport.width < 1000});
    const errors = [];
    page.on('pageerror', error => errors.push(error.message));
    await page.goto(process.env.CI_TEST_URL ?? 'http://127.0.0.1:3000/');
    await page.waitForSelector('#summary strong');
    assert.equal(await page.locator('html').getAttribute('lang'), 'ja');
    assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
    await page.locator('#navigation a[href="#directory"]').click();
    assert(await page.locator('#quotes tbody tr').count() > 20);
    await page.locator('#search').fill('BTC');
    assert(await page.locator('#quotes tbody tr').count() > 0);
    assert((await page.locator('#quotes tbody tr').allTextContents()).every(text => text.includes('BTC')));
    const btcVenues = page.locator('#quotes tbody tr').filter({has: page.getByText('BTC', {exact: true})});
    await btcVenues.getByRole('link', {name: /VCTRADE.*現物板取引/}).waitFor();
    await btcVenues.getByRole('link', {name: /楽天ウォレット.*販売所/}).waitFor();
    await btcVenues.getByRole('link', {name: /Zaif.*現物板取引/}).waitFor();
    const operator = await page.locator('#operator option').nth(1).getAttribute('value');
    await page.locator('#operator').selectOption(operator);
    await page.locator('#operator').selectOption('');
    await page.locator('#market-sort').selectOption('venues');
    await page.locator('#quotes input[type="checkbox"]').first().check();
    await page.waitForSelector('#comparison tbody tr');
    await page.waitForSelector('#comparison-chart svg path');
    await page.locator('#navigation a[href="#home"]').click();
    assert.equal(await page.locator('#heat').count(), 0);
    assert(await page.locator('#map button').count() > 0);
    const btc = page.locator('#map button[data-symbol="BTC"]');
    if (await btc.count()) {
      assert((await btc.textContent()).includes('推計'));
      assert.equal(await page.locator('#map button').first().getAttribute('data-symbol'), 'BTC');
      await btc.click();
      assert(await page.locator('#map-selection').getByRole('link', {name:'発行量の出典'}).isVisible());
      await page.locator('#map-selection').getByRole('button', {name:'価格履歴を表示'}).click();
      assert.equal(await page.locator('#asset').inputValue(), 'BTC');
    } else assert((await page.locator('#map-major-status').textContent()).includes('BTC'));
    const small = page.locator('#map button');
    assert((await small.allTextContents()).every(label => label.trim().length > 0));
    await page.locator('#asset').selectOption('XRP');
    const price = page.locator('#series .primary-price-plot');
    await price.locator('svg path').waitFor();
    assert.equal(await price.locator('.price-tick').count(), 9);
    assert.equal(await price.locator('rect').count(), 0);
    await price.scrollIntoViewIfNeeded();
    const initial = await price.locator('output').textContent();
    const bounds = await price.locator('svg').boundingBox();
    if (viewport.width < 1000) await page.touchscreen.tap(bounds.x + bounds.width * .2, bounds.y + bounds.height * .4);
    else await page.mouse.click(bounds.x + bounds.width * .2, bounds.y + bounds.height * .4);
    assert.notEqual(await price.locator('output').textContent(), initial);
    await page.locator('#price-period').getByRole('button', {name:'1年', exact:true}).click();
    await price.locator('svg path').waitFor();
    assert.equal(await page.locator('#price-period [aria-pressed="true"]').textContent(), '1年');
    const market = await page.request.get(new URL('/market.json', page.url()).href).then(response => response.json());
    const referenceOnly = Object.keys(market.indicative_jpy ?? {}).find(symbol => !market.history[symbol]);
    if (referenceOnly) {
      await page.locator('#asset').selectOption(referenceOnly);
      await page.locator('#series').getByRole('link', {name: /^ECB為替 /}).waitFor();
      assert.match(await page.locator('#series').innerText(), /参考円換算.*¥/);
      assert.equal(await price.count(), 0);
      assert.equal(await page.locator('#price-period button').count(), 0);
      await page.locator('#asset').selectOption('XRP');
      await price.locator('svg path').waitFor();
    }
    await page.locator('#map-mode').selectOption('recovery');
    await page.locator('#map-mode').selectOption('all');
    await page.locator('#navigation a[href="#news"]').click();
    await page.locator('#news-asset').selectOption('XRP');
    await page.locator('#news-list article').filter({hasText:'XLS-66'}).waitFor();
    await page.locator('#news-asset').selectOption('SNPT');
    await page.locator('#news-category').selectOption('listing');
    await page.locator('#news-list article').filter({hasText:'Zaif'}).waitFor();
    await page.locator('#news-asset').selectOption('SAND');
    await page.locator('#news-list article').getByRole('link', {name:'公式資料・出典（外部）'}).first().waitFor();
    assert.equal(await page.locator('#news-list article').count(), 2);
    assert((await page.locator('#news-list article').allTextContents()).every(text => text.includes('12月10日')));
    await page.locator('#navigation a[href="#signals"]').click();
    assert.equal(await page.locator('#rule-list details').count(), 8);
    const dexRule = page.locator('#rule-list details').filter({hasText: 'CI-S01'});
    if (await dexRule.getAttribute('open') === null) await dexRule.locator('summary').click();
    await dexRule.getByRole('heading', {name: /GRAM\/USDT/}).waitFor();
    assert(await dexRule.locator('svg rect').count() >= 21);
    const holderRule = page.locator('#rule-list details').filter({hasText: 'CI-S02'});
    await holderRule.locator('.holder-result').first().waitFor();
    assert(await holderRule.locator('.holder-result').first().evaluate(element =>
      element.clientWidth >= element.scrollWidth));
    const emptyRule = page.locator('#rule-list details').filter({hasText: 'CI-S07'});
    assert.equal(await emptyRule.locator('table').count(), 0);
    await page.locator('#language').click();
    await page.waitForSelector('#rule-list details');
    assert.equal(await page.locator('html').getAttribute('lang'), 'en');
    assert.equal(new URL(page.url()).hash, '#signals');
    await page.locator('#navigation a[href="#profiles"]').click();
    await page.waitForSelector('#onchain table');
    const registry = await page.evaluate(async () => {
      const response = await fetch('/market.json');
      if (!response.ok) throw new Error('Unable to read FSA candidate scope');
      const {operators, supplemental_assets} = (await response.json()).registry;
      return [...new Set([...operators.flatMap(operator => Object.keys(operator.assets)),
        ...Object.keys(supplemental_assets ?? {})])].sort();
    });
    const profiles = await page.locator('#profiles article.asset-guide').evaluateAll(items =>
      items.map(item => item.dataset.symbol).sort());
    assert(registry.length >= 118);
    assert.deepEqual(registry.filter(symbol => !profiles.includes(symbol)), []);
    await page.locator('#navigation a[href="#signals"]').click();
    const listing = page.locator('#rule-list details').filter({hasText: 'CI-S08'});
    if (!(await listing.getAttribute('open') !== null)) await listing.locator('summary').click();
    await listing.getByRole('row').filter({hasText: 'SNPT'}).getByRole('link', {name: 'Official announcement'}).waitFor();
    await listing.getByRole('row').filter({hasText: 'SUI'}).getByRole('link', {name: 'Price-index source'}).waitFor();
    assert((await listing.textContent()).includes('SNPT'));
    const recovery = page.locator('#rule-list details').filter({hasText: 'CI-S06'});
    if (await recovery.getAttribute('open') === null) await recovery.locator('summary').click();
    await recovery.getByRole('heading', {name:'Recovery outcomes by prior BTC trend'}).waitFor();
    await recovery.locator('.recovery-group').filter({hasText: 'BTC flat or down'}).first().waitFor();
    const unlock = page.locator('#rule-list details').filter({hasText: 'CI-S05'});
    if (await unlock.getAttribute('open') === null) await unlock.locator('summary').click();
    await unlock.getByRole('row').filter({hasText: 'ARB'}).getByRole('link', {name: 'Dated primary source'}).waitFor();

    await page.locator('#navigation a[href="#profiles"]').click();
    const portraits = page.locator('#profiles .asset-portrait');
    const expectedArt = production.filter(symbol => registry.includes(symbol)).sort();
    assert.deepEqual(await portraits.evaluateAll(items => items.map(item => item.dataset.character).sort()), expectedArt);
    for (const symbol of expectedArt) {
      const portrait = page.locator(`.asset-portrait[data-character="${symbol}"]`);
      assert.equal(await portrait.locator('.portrait-layer').count(), 4);
    }
    const pause = page.getByRole('button', {name: 'Pause animation'});
    await pause.click();
    const layer = page.locator('#profiles .portrait-hair').first();
    assert.equal(await layer.evaluate(element => getComputedStyle(element).animationPlayState), 'paused');
    await page.locator('#profiles .asset-portrait').first().scrollIntoViewIfNeeded();
    await page.waitForFunction(() => document.querySelector('.asset-portrait img').naturalWidth > 0);
    const figure = page.locator('#profiles .asset-portrait').first();
    const moving = await page.locator('#profiles .portrait-layer').evaluateAll(layers => layers.map(element => {
      const animation = element.getAnimations()[0];
      if (!animation || animation.playState !== 'paused') return false;
      const duration = animation.effect.getTiming().duration;
      const signature = () => {
        const css = getComputedStyle(element);
        return css.transform + ':' + css.opacity;
      };
      animation.currentTime = 0;
      const initial = signature();
      animation.currentTime = duration * (element.classList.contains('portrait-blink') ? .93 : .5);
      const changed = signature() !== initial;
      animation.currentTime = 0;
      return changed;
    }));
    assert.equal(moving.length, expectedArt.length * 4);
    assert(moving.every(Boolean));
    const transforms = await layer.evaluate(element => {
      const animation = element.getAnimations()[0];
      animation.currentTime = 0;
      const start = getComputedStyle(element).transform;
      animation.currentTime = 1900;
      return [start, getComputedStyle(element).transform];
    });
    assert.notEqual(transforms[0], transforms[1]);
    const first = await figure.screenshot({animations: 'allow'});
    await layer.evaluate(element => { element.getAnimations()[0].currentTime = 0; });
    const second = await figure.screenshot({animations: 'allow'});
    assert(!first.equals(second), 'Independent hair layer changes the rendered frame');
    // Verify actual companion pixels at the primary phone width. The visual suite
    // captures all portraits in both orientations without repeating this loop.
    const individualPortraits = viewport.width === 390 ? await page.locator('.asset-portrait-single').all() : [];
    for (const portrait of individualPortraits) {
      await portrait.scrollIntoViewIfNeeded();
      await portrait.evaluate(async element => {
        await element.querySelector('img').decode();
      });
      const before = await portrait.screenshot({animations: 'allow'});
      const companion = portrait.locator('.portrait-companion');
      await companion.evaluate(element => { element.getAnimations()[0].currentTime = 2800; });
      const after = await portrait.screenshot({animations: 'allow'});
      assert(!before.equals(after), 'Independent companion layer changes the rendered frame');
    }
    await page.locator('#navigation a[href="#home"]').click();
    await page.waitForSelector('#home', {state: 'visible'});
    assert.equal(await page.locator('.asset-portrait:visible').count(), 0);
    await page.locator('#privacy-page').click();
    await page.waitForURL('**/en/privacy/');
    assert(await page.getByRole('heading', {level:1, name:'Privacy policy'}).isVisible());
    await page.locator('a[lang="ja"]').click();
    await page.waitForURL(url => url.pathname === '/privacy/');
    assert.equal(await page.locator('html').getAttribute('lang'), 'ja');
    await page.goto(new URL('/assets/btc/', process.env.CI_TEST_URL ?? 'http://127.0.0.1:3000/').href);
    await page.getByRole('heading', {name:'ビットコイン (BTC)', exact:true}).waitFor();
    await page.locator('a[lang="en"]').click();
    await page.waitForURL('**/en/assets/btc/');
    await page.getByText(/A 2008 paper/).waitFor();
    assert.equal(await page.locator('link[rel="canonical"]').getAttribute('href'),
      'https://crypto-intelligence.pages.dev/en/assets/btc/');
    assert.deepEqual(errors, []);
    await page.close();
    console.log('Passed', viewport);
  }
} finally {
  await browser.close();
}
