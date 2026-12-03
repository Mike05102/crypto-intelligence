import {createRequire} from 'node:module';
import {mkdir} from 'node:fs/promises';
import {join} from 'node:path';
import assert from 'node:assert/strict';

const {chromium, webkit} = createRequire(import.meta.url)('playwright');
const engine = process.env.CI_WEBKIT === '1' ? webkit : chromium;
const output = process.env.CI_VISUAL_DIR;
const browser = await engine.launch(engine === chromium
  ? {executablePath: process.env.CI_CHROMIUM, args: ['--no-sandbox']} : {});
try {
  const orientations = [{width:390, height:844}, {width:844, height:390}];
  await Promise.all(orientations.map(async viewport => {
    const directory = join(output, String(viewport.width));
    await mkdir(directory, {recursive:true});
    const page = await browser.newPage({viewport, isMobile:true, hasTouch:true});
    await page.goto(process.env.CI_TEST_URL);
    await page.locator('#summary strong').first().waitFor();
    await page.screenshot({path:join(directory, 'home.png')});
    await page.locator('#asset').selectOption('XRP');
    const plot = page.locator('#series .primary-price-plot svg');
    await plot.scrollIntoViewIfNeeded();
    const bounds = await plot.boundingBox();
    await page.touchscreen.tap(bounds.x + bounds.width * .38, bounds.y + bounds.height * .46);
    await page.locator('#chart').screenshot({path:join(directory,'xrp-chart.png')});
    await page.locator('#language').click();
    await page.locator('#series .primary-price-plot svg').waitFor();
    await page.locator('#asset').selectOption('XRP');
    await page.locator('#price-period').getByRole('button', {name:'1Y', exact:true}).click();
    await page.locator('#series .primary-price-plot svg').waitFor();
    await page.locator('#chart').screenshot({path:join(directory,'xrp-chart-en.png')});
    await page.locator('#language').click();
    await page.locator('#summary strong').first().waitFor();
    await page.locator('#navigation a[href="#signals"]').click();
    const volume = page.locator('#rule-list details').filter({hasText:'CI-S01'});
    await volume.getByRole('heading', {name:/GRAM/}).first().waitFor();
    await volume.locator('svg').first().screenshot({path:join(directory, 'gram-volume.png')});
    const holders = page.locator('.holder-result').first();
    await holders.screenshot({path:join(directory, 'gram-balances.png')});
    await page.locator('#navigation a[href="#profiles"]').click();
    await page.locator('#profiles .asset-portrait').first().waitFor();
    const portraits = await page.locator('#profiles .asset-portrait').all();
    assert(portraits.length >= 65);
    for (const portrait of portraits) {
      const symbol = await portrait.getAttribute('data-character');
      await portrait.scrollIntoViewIfNeeded();
      await portrait.evaluate(async element => {
        await element.querySelector('img').decode();
        for (const animation of element.getAnimations({subtree:true})) {
          animation.pause();
          animation.currentTime = 0;
        }
      });
      const imageSize = await portrait.locator('img').evaluate(image => {
        const frame = image.parentElement.getBoundingClientRect();
        const bounds = image.getBoundingClientRect();
        return {image: image.naturalWidth, delta: Math.abs(frame.left - bounds.left)};
      });
      assert(imageSize.image > 0 && imageSize.delta < 3, symbol + ' has a complete base image in the visible frame');
      await portrait.screenshot({path:join(directory, symbol + '-0.png')});
      for (const phase of [.5, .93]) {
        await portrait.evaluate((element, progress) => {
          for (const animation of element.getAnimations({subtree:true})) {
            animation.currentTime = animation.effect.getTiming().duration * progress;
          }
        }, phase);
        await portrait.screenshot({path:join(directory, symbol + '-' + phase + '.png')});
      }
    }
    await page.locator('.asset-portrait').evaluateAll(elements => {
      for (const element of elements) for (const animation of element.getAnimations({subtree:true})) animation.play();
    });
    await page.getByRole('button', {name:'アニメーションを一時停止'}).click();
    assert.equal(await page.locator('[data-character="LINK"] .portrait-hair').evaluate(
      element => getComputedStyle(element).animationPlayState), 'paused');
    await page.getByRole('button', {name:'アニメーションを再開'}).click();
    assert.equal(await page.locator('[data-character="LINK"] .portrait-hair').evaluate(
      element => getComputedStyle(element).animationPlayState), 'running');
    await page.locator('[data-character="LINK"]').scrollIntoViewIfNeeded();
    await page.locator('[data-character="LINK"]').screenshot({path:join(directory,'LINK-resumed.png')});
    await page.emulateMedia({reducedMotion:'reduce'});
    const link = page.locator('[data-character="LINK"]');
    assert.equal(await link.evaluate(element => element.getAnimations({subtree:true}).length), 0);
    await link.screenshot({path:join(directory,'LINK-reduced-motion.png')});
    await page.close();
  }));
} finally {
  await browser.close();
}
