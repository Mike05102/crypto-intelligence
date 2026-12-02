import assert from 'node:assert/strict';
import {createRequire} from 'node:module';
const {chromium, webkit} = createRequire(import.meta.url)('playwright');
const engine = process.env.CI_WEBKIT === '1' ? webkit : chromium;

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
    const operator = await page.locator('#operator option').nth(1).getAttribute('value');
    await page.locator('#operator').selectOption(operator);
    await page.locator('#operator').selectOption('');
    await page.locator('#market-sort').selectOption('venues');
    await page.locator('#quotes input[type="checkbox"]').first().check();
    await page.waitForSelector('#comparison tbody tr');
    await page.waitForSelector('#comparison-chart svg path');
    assert(await page.locator('#map button').count() >= 20);
    await page.locator('#navigation a[href="#news"]').click();
    await page.locator('#news-asset').selectOption('XRP');
    await page.locator('#news-list article').filter({hasText:'XLS-66'}).waitFor();
    await page.locator('#news-asset').selectOption('SNPT');
    await page.locator('#news-category').selectOption('listing');
    await page.locator('#news-list article').filter({hasText:'Zaif'}).waitFor();
    await page.locator('#navigation a[href="#signals"]').click();
    assert.equal(await page.locator('#rule-list details').count(), 8);
    await page.locator('#rule-list summary').first().click();
    await page.waitForSelector('#rule-list details[open] p');
    const prospective = page.locator('#rule-list details[open]');
    assert.equal(await prospective.getByRole('heading', {name: '前向き検証'}).count(), 1);
    const outcomes = prospective.locator('table').last();
    assert.equal(await outcomes.locator('tbody tr').count(), 6);
    assert.equal(await outcomes.locator('tbody tr').first().locator('td').nth(1).textContent(), '0');
    await page.locator('#language').click();
    await page.waitForSelector('#rule-list details');
    assert.equal(await page.locator('html').getAttribute('lang'), 'en');
    assert.equal(new URL(page.url()).hash, '#signals');
    await page.locator('#navigation a[href="#profiles"]').click();
    await page.waitForSelector('#onchain table');
    const registry = await page.evaluate(async () => {
      const response = await fetch('/market.json');
      if (!response.ok) throw new Error('Unable to read FSA candidate scope');
      const {operators} = (await response.json()).registry;
      return [...new Set(operators.flatMap(operator => Object.keys(operator.assets)))].sort();
    });
    const profiles = await page.locator('#profiles article.asset-guide').evaluateAll(items =>
      items.map(item => item.dataset.symbol).sort());
    assert(registry.length >= 118);
    assert.deepEqual(registry.filter(symbol => !profiles.includes(symbol)), []);
    await page.locator('#navigation a[href="#signals"]').click();
    const listing = page.locator('#rule-list details').filter({hasText: 'CI-S08'});
    await listing.locator('summary').click();
    await listing.getByRole('row').filter({hasText: 'SNPT'}).getByRole('link', {name: 'Official announcement'}).waitFor();
    await listing.getByRole('row').filter({hasText: 'SUI'}).getByRole('link', {name: 'Price-index source'}).waitFor();
    assert((await listing.textContent()).includes('SNPT'));
    await page.locator('#navigation a[href="#profiles"]').click();
    const portraits = page.locator('#profiles .asset-portrait img');
    assert.equal(await portraits.count(), 35);
    for (const symbol of ['POL', 'RENDER', 'SKY', 'KAIA', 'ATOM', 'DOT', 'SUI', 'XTZ', 'ALGO', 'NEAR', 'HBAR', 'FIL',
                         'APT', 'ARB', 'OP', 'XLM', 'TRX', 'BNB', 'ETC', 'TON', 'BCH', 'ASTR', 'BERA', 'GRT', 'IMX', 'ZIL']) {
      const portrait = page.locator(`.asset-portrait-single[data-character="${symbol}"]`);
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
    assert.equal(moving.length, 140);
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
    for (const portrait of await page.locator('.asset-portrait-single').all()) {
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
    assert.deepEqual(errors, []);
    await page.close();
    console.log('Passed', viewport);
  }
} finally {
  await browser.close();
}
