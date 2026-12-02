import assert from 'node:assert/strict';
import {createRequire} from 'node:module';
const {chromium} = createRequire(import.meta.url)('playwright');

const browser = await chromium.launch({
  executablePath: process.env.CI_CHROMIUM ?? undefined,
  args: ['--no-sandbox'],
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
    await page.locator('#navigation a[href="#signals"]').click();
    assert.equal(await page.locator('#rule-list details').count(), 8);
    await page.locator('#rule-list summary').first().click();
    await page.waitForSelector('#rule-list details[open] p');
    assert.equal(await page.locator('#rule-list details[open] table').count(), 0);
    await page.locator('#language').click();
    await page.waitForSelector('#rule-list details');
    assert.equal(await page.locator('html').getAttribute('lang'), 'en');
    assert.equal(new URL(page.url()).hash, '#signals');
    await page.locator('#navigation a[href="#profiles"]').click();
    await page.waitForSelector('#onchain table');
    const portraits = page.locator('#profiles .asset-portrait img');
    assert.equal(await portraits.count(), 6);
    const pause = page.getByRole('button', {name: 'Pause animation'});
    await pause.click();
    assert.equal(await portraits.first().evaluate(element => getComputedStyle(element).animationPlayState), 'paused');
    await page.locator('#profiles .asset-portrait').first().scrollIntoViewIfNeeded();
    await page.waitForFunction(() => document.querySelector('.asset-portrait img').naturalWidth > 0);
    await page.locator('#navigation a[href="#home"]').click();
    await page.waitForSelector('#home', {state: 'visible'});
    assert.equal(await page.locator('.asset-portrait:visible').count(), 0);
    assert.deepEqual(errors, []);
    await page.close();
    console.log('Passed', viewport);
  }
} finally {
  await browser.close();
}
