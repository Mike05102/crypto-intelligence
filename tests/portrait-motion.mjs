import assert from 'node:assert/strict';
import {mkdir, writeFile} from 'node:fs/promises';
import {readFileSync} from 'node:fs';
import {join} from 'node:path';
import {regions} from '../web/portrait-motion-regions.mjs';
import {animatedPortraits} from '../web/portrait-motion.mjs';

const ledger = readFileSync(new URL('../data/character-production.csv', import.meta.url), 'utf8').trim()
  .split('\n').slice(1).map(line => line.split(',')[0]);
const representatives = new Set(['BTC', 'ARB', 'OMG', 'ZPGPT']);

async function select(page, symbol) {
  await page.locator('#profile-asset').selectOption(symbol);
  const figure = page.locator('.asset-portrait[data-character="' + symbol + '"]');
  await figure.waitFor();
  await figure.evaluate(async element => {
    element.scrollIntoView({block:'center', behavior:'instant'});
    await element.querySelector('img').decode();
  });
  return figure;
}

async function capture(figure, coordinates) {
  return figure.evaluate(async (element, settings) => {
    const canvas = element.querySelector('canvas');
    const image = element.querySelector('img');
    const layer = canvas.getContext('2d');
    const original = document.createElement('canvas');
    original.width = canvas.width;
    original.height = canvas.height;
    const source = original.getContext('2d');
    source.drawImage(image, 0, 0);
    const box = canvas.getBoundingClientRect();
    const imageBox = image.getBoundingClientRect();
    const footprint = canvas.width === image.naturalWidth && canvas.height === image.naturalHeight &&
      box.x === imageBox.x && box.y === imageBox.y && box.width === imageBox.width &&
      box.height === imageBox.height && getComputedStyle(image).visibility === 'visible';
    const samples = [1,4].map(i => {
      const x = Math.round(canvas.width * settings[i] / 100);
      const y = Math.round(canvas.height * settings[i + 1] / 100);
      return {x:x - 16, y:y - 16, w:32, h:32};
    });
    const stats = samples.map(({x,y,w,h}) =>
      ({input:source.getImageData(x,y,w,h).data, previous:null, moved:0, changes:0}));
    let stable = true;
    for (let step = 0; step < 16; step++) {
      await new Promise(resolve => setTimeout(resolve, 65));
      for (let i = 0; i < samples.length; i++) {
        const {x,y,w,h} = samples[i];
        const current = layer.getImageData(x,y,w,h).data;
        const stat = stats[i];
        let fromOriginal = 0;
        let fromPrevious = 0;
        for (let p = 0; p < current.length; p += 4) {
          if (!current[p + 3]) continue;
          const change = (baseline) => baseline && (Math.abs(current[p] - baseline[p]) +
            Math.abs(current[p + 1] - baseline[p + 1]) + Math.abs(current[p + 2] - baseline[p + 2])) > 8;
          if (change(stat.input)) fromOriginal++;
          if (change(stat.previous)) fromPrevious++;
        }
        stat.moved = Math.max(stat.moved, fromOriginal);
        stat.changes = Math.max(stat.changes, fromPrevious);
        stat.previous = current;
      }
      // Sample the perimeter and every twentieth pixel outside both authored boxes.
      const rgba = layer.getImageData(0, 0, canvas.width, canvas.height).data;
      for (let y = 0; y < canvas.height; y += 20) {
        for (let x = 0; x < canvas.width; x += 20) {
          const outside = [1,4].every(i => Math.abs(x / canvas.width * 100 - settings[i]) > 11 ||
            Math.abs(y / canvas.height * 100 - settings[i + 1]) > 13);
          if (outside && rgba[(y * canvas.width + x) * 4 + 3]) stable = false;
        }
      }
      const edges = [
        layer.getImageData(0,0,canvas.width,1).data, layer.getImageData(0,canvas.height - 1,canvas.width,1).data,
        layer.getImageData(0,0,1,canvas.height).data, layer.getImageData(canvas.width - 1,0,1,canvas.height).data,
      ];
      if (edges.some(edge => edge.some((value, index) => index % 4 === 3 && value))) stable = false;
      if (step >= 2 && stats.every(stat => stat.moved > 24 && stat.changes > 14)) break;
    }
    return {footprint, stable, zones:stats.map(({moved, changes}) => ({moved, changes}))};
  }, coordinates);
}

export async function verifyPortraits(browser, base, directory, viewport) {
  const page = await browser.newPage({viewport, isMobile:true, hasTouch:true});
  const list = page.locator('#profile-list');
  const toggle = list.locator('button').first();
  const visual = [];
  await mkdir(directory, {recursive:true});
  try {
    assert.deepEqual(Object.keys(regions).sort(), ledger.slice().sort());
    await page.goto(base + '#profiles');
    await list.locator('.asset-portrait').first().waitFor();
    assert.equal(await list.locator('.asset-portrait').count(), ledger.length);
    assert.equal(await list.locator('canvas').count(), 0);
    const failures = [];
    for (const symbol of ledger) {
      try {
        const figure = await select(page, symbol);
        const layer = figure.locator('canvas.portrait-regional-layer');
        await layer.waitFor({timeout:5000});
        assert.equal(await list.locator('canvas').count(), 1);
        const result = await capture(figure, regions[symbol]);
        assert(result.footprint && result.stable, symbol + ' ' + JSON.stringify(result));
        assert(result.zones.every(zone => zone.moved > 24 && zone.changes > 14), JSON.stringify(result.zones));
        assert(await figure.locator('img').isVisible());
        if (animatedPortraits.includes(symbol)) {
          const poses = await figure.locator('svg.portrait-motion g[data-part]').evaluateAll(groups => groups.map(group => {
            const animation = group.getAnimations()[0];
            if (!animation) return false;
            const duration = animation.effect.getTiming().duration;
            const companion = group.dataset.part === 'companion';
            try {
              animation.currentTime = duration * (companion ? .525 : .285);
              return getComputedStyle(group).visibility === 'visible';
            } finally {
              animation.currentTime = 0;
            }
          }));
          assert.deepEqual(poses, [true,true]);
        }
        if (viewport.width === 390 && representatives.has(symbol)) {
          const frames = [];
          for (let frame = 0; frame < 3; frame++) {
            frames.push(await figure.screenshot({path:join(directory, symbol + '-' + frame + '.png')}));
            await page.waitForTimeout(330);
          }
          assert(frames.some(frame => !frame.equals(frames[0])), symbol + ' rendered identical frames');
        }
        await toggle.evaluate(button => button.click());
        await layer.waitFor({state:'detached',timeout:2000});
        assert(await figure.locator('img').isVisible());
        await toggle.evaluate(button => button.click());
        await layer.waitFor({timeout:3000});
        await page.evaluate(() => {
          Object.defineProperty(document, 'hidden', {configurable:true, value:true});
          document.dispatchEvent(new Event('visibilitychange'));
        });
        assert.equal(await list.locator('canvas').count(), 0);
        await page.evaluate(() => {
          delete document.hidden;
          document.dispatchEvent(new Event('visibilitychange'));
        });
        await layer.waitFor({timeout:3000});
        visual.push({symbol,...result});
      } catch (error) {
        const message = String(error.message).split('\n')[0];
        failures.push({symbol,message});
        console.error(symbol, message);
        await page.evaluate(() => {
          delete document.hidden;
          document.dispatchEvent(new Event('visibilitychange'));
          const root = document.getElementById('profile-list');
          if (root.classList.contains('portrait-paused')) root.querySelector('button').click();
        });
      }
    }
    await page.emulateMedia({reducedMotion:'reduce'});
    for (const symbol of ledger) {
      await select(page, symbol);
      assert.equal(await list.locator('canvas').count(), 0, symbol + ' ignores reduced motion');
    }
    await page.emulateMedia({reducedMotion:'no-preference'});
    await page.locator('#navigation a[href="#home"]').click();
    await page.locator('#home').waitFor();
    assert.equal(await list.locator('canvas').count(), 0);
    const report = {viewport, expected:ledger.length, passed:visual.length, failures, frames:visual};
    await writeFile(join(directory,'report.json'), JSON.stringify(report, null, 2) + '\n');
    console.log(JSON.stringify({viewport, passed:visual.length, failures}));
    assert.deepEqual(failures, []);
  } finally {
    await page.close();
  }
}
