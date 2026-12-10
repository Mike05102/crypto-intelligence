import assert from 'node:assert/strict';
import {mkdir, writeFile} from 'node:fs/promises';
import {readFileSync} from 'node:fs';
import {join} from 'node:path';
import {sprites} from '../web/portrait-motion-sprites.mjs';

const ledger = readFileSync(new URL('../data/character-production.csv', import.meta.url), 'utf8').trim()
  .split('\n').slice(1).map(line => line.split(',')[0]);
const representatives = new Set(['BTC', 'ARB', 'OMG', 'ZPGPT']);
const minimumVisiblePixels = 22;

function artwork(page, symbol) {
  return page.locator('.asset-portrait[data-character="' + symbol + '"]');
}

async function select(page, symbol) {
  await page.locator('#profile-asset').selectOption(symbol);
  const figure = artwork(page, symbol);
  await figure.waitFor();
  await figure.evaluate(element => element.scrollIntoView({block:'center', behavior:'instant'}));
  return figure;
}

async function prepare(figure) {
  return figure.evaluate(async element => {
    const parts = [...element.querySelectorAll('.portrait-sprite')];
    await Promise.all(parts.map(part => {
      const src = getComputedStyle(part).backgroundImage.slice(5, -2);
      const image = new Image();
      image.src = src;
      return image.decode();
    }));
    const frame = element.getBoundingClientRect();
    return parts.map(part => {
      const patch = part.getBoundingClientRect();
      return {x:patch.left - frame.left, y:patch.top - frame.top, w:patch.width, h:patch.height};
    });
  });
}

async function screenPixels(page, frame, reference, patches) {
  return page.evaluate(async ({images, patches}) => {
    async function pixels(png) {
      const data = Uint8Array.from(atob(png), character => character.charCodeAt(0));
      const bitmap = await createImageBitmap(new Blob([data], {type:'image/png'}));
      const canvas = document.createElement('canvas');
      canvas.width = bitmap.width;
      canvas.height = bitmap.height;
      const context = canvas.getContext('2d');
      context.drawImage(bitmap, 0, 0);
      bitmap.close();
      return context.getImageData(0, 0, canvas.width, canvas.height);
    }
    const [before, after] = await Promise.all(images.map(pixels));
    if (before.width !== after.width || before.height !== after.height) return {stable:false, zones:[0,0]};
    const zones = [0, 0];
    let stable = true;
    for (let y = 0; y < before.height; y++) {
      for (let x = 0; x < before.width; x++) {
        const i = (y * before.width + x) * 4;
        const delta = Math.abs(before.data[i] - after.data[i]) + Math.abs(before.data[i + 1] - after.data[i + 1]) +
          Math.abs(before.data[i + 2] - after.data[i + 2]);
        if (delta <= 35) continue;
        let inside = false;
        for (const [index, patch] of patches.entries()) {
          if (x >= patch.x - 1 && x <= patch.x + patch.w + 1 && y >= patch.y - 1 && y <= patch.y + patch.h + 1) {
            inside = true;
            if (x > patch.x + patch.w * .17 && x < patch.x + patch.w * .83 &&
                y > patch.y + patch.h * .17 && y < patch.y + patch.h * .83) zones[index]++;
          }
        }
        if (!inside) stable = false;
      }
    }
    return {stable,zones};
  }, {images:[reference, frame].map(image => image.toString('base64')),patches});
}

export async function verifyPortraits(browser, base, directory, viewport) {
  const page = await browser.newPage({viewport, isMobile:true, hasTouch:true});
  const list = page.locator('#profile-list');
  const sprite = '.portrait-sprite-layer';
  const visual = [];
  await mkdir(directory, {recursive:true});
  try {
    assert.deepEqual(Object.keys(sprites).sort(), ledger.slice().sort());
    await page.goto(base + '#profiles');
    await list.locator('.asset-portrait').first().waitFor();
    assert.equal(await list.locator('.asset-portrait').count(), ledger.length);
    assert.equal(await list.locator(sprite).count(), 0);
    const galleryButton = artwork(page, 'BTC').locator('..').getByRole('button', {name:'アニメーションを再生'});
    await galleryButton.tap();
    await page.waitForURL('**/#profiles/BTC');
    await artwork(page, 'BTC').locator(sprite).waitFor();
    const failures = [];
    for (const symbol of ledger) {
      try {
        const figure = await select(page, symbol);
        const layer = figure.locator(sprite);
        await layer.waitFor({timeout:5000});
        assert.equal(await list.locator(sprite).count(), 1);
        const button = figure.locator('..').locator('button[data-portrait-play]');
        await button.tap();
        await layer.waitFor({state:'detached',timeout:2000});
        const original = figure.locator('img');
        assert(await original.isVisible());
        await button.tap();
        await select(page, symbol);
        await layer.waitFor({timeout:3000});
        const patches = await prepare(figure);
        const first = await figure.screenshot({scale:'css'});
        const zones = [0, 0];
        for (let step = 1; step <= 7; step++) {
          await page.waitForTimeout(125);
          const frame = await figure.screenshot({scale:'css'});
          // Existing blink overlays are outside the two sprites. Check the
          // stationary background from the first three, pre-blink frames.
          const result = await screenPixels(page, frame, first, patches);
          if (step <= 2) assert(result.stable, 'Background moved');
          result.zones.forEach((size, index) => { zones[index] = Math.max(zones[index], size); });
          if (viewport.width === 390 && representatives.has(symbol) && step <= 2) {
            if (step === 1) await writeFile(join(directory, symbol + '-0.png'), first);
            await writeFile(join(directory, symbol + '-' + step + '.png'), frame);
          }
          if (step >= 2 && zones.every(size => size >= minimumVisiblePixels)) break;
        }
        assert(zones.every(size => size >= minimumVisiblePixels), 'Visible pixels in person and companion: ' + zones.join(', '));
        assert(await original.isVisible());
        await page.evaluate(() => {
          Object.defineProperty(document, 'hidden', {configurable:true, value:true});
          document.dispatchEvent(new Event('visibilitychange'));
        });
        assert.equal(await list.locator(sprite).count(), 0);
        await page.evaluate(() => {
          delete document.hidden;
          document.dispatchEvent(new Event('visibilitychange'));
        });
        await layer.waitFor({timeout:3000});
        visual.push({symbol,zones});
      } catch (error) {
        const message = String(error.message).split('\n')[0];
        failures.push({symbol,message});
        console.error(symbol, message);
        await page.evaluate(() => {
          delete document.hidden;
          document.dispatchEvent(new Event('visibilitychange'));
        });
      }
    }
    await page.emulateMedia({reducedMotion:'reduce'});
    for (const symbol of ledger) {
      const figure = await select(page, symbol);
      assert.equal(await list.locator(sprite).count(), 0, symbol + ' ignores reduced motion');
      assert(await figure.locator('..').getByRole('button', {name:'端末設定で動きを軽減中'}).isDisabled());
    }
    await page.emulateMedia({reducedMotion:'no-preference'});
    await page.locator('#navigation a[href="#home"]').click();
    await page.locator('#home').waitFor();
    assert.equal(await list.locator(sprite).count(), 0);
    const report = {viewport, expected:ledger.length, passed:visual.length, failures, frames:visual};
    await writeFile(join(directory,'report.json'), JSON.stringify(report, null, 2) + '\n');
    console.log(JSON.stringify({viewport, passed:visual.length, failures}));
    assert.deepEqual(failures, []);
  } finally {
    await page.close();
  }
}
