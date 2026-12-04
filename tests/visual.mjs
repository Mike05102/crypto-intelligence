import {createRequire} from 'node:module';
import {mkdir, writeFile} from 'node:fs/promises';
import {join} from 'node:path';
import assert from 'node:assert/strict';

const {chromium, webkit} = createRequire(import.meta.url)('playwright');
const engine = process.env.CI_WEBKIT === '1' ? webkit : chromium;
const output = process.env.CI_VISUAL_DIR;
const base = process.env.CI_TEST_URL;
const browser = await engine.launch(engine === chromium
  ? {executablePath: process.env.CI_CHROMIUM, args: ['--no-sandbox']} : {});
const phone = {width:390, height:844};
const landscape = {width:844, height:390};
const sampleSymbols = ['BTC', 'LINK', 'NEAR', 'NIGHT', 'SHX', 'SUI', 'GRAM', 'ZPGPT'];

async function pageFor(viewport) {
  const page = await browser.newPage({viewport, isMobile:true, hasTouch:true});
  await page.goto(base);
  await page.locator('#summary strong').first().waitFor();
  return page;
}

async function screens(viewport) {
  const directory = join(output, String(viewport.width));
  await mkdir(directory, {recursive:true});
  const page = await pageFor(viewport);
  try {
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
    const volume = page.locator('#rule-list > details').filter({hasText:'CI-S01'});
    await volume.getByRole('heading', {name:/GRAM/}).first().waitFor();
    await volume.locator('svg').first().screenshot({path:join(directory, 'gram-volume.png')});
    await page.locator('.holder-result').first().screenshot({path:join(directory, 'gram-balances.png')});
    for (const symbol of sampleSymbols) {
      const figure = await openPortrait(page, symbol);
      await figure.screenshot({path:join(directory, symbol + '-display.png')});
    }
    await page.getByRole('button', {name:'アニメーションを一時停止'}).click();
    await page.getByRole('button', {name:'アニメーションを再開'}).click();
    await openPortrait(page, 'ZPGPT');
    await page.emulateMedia({reducedMotion:'reduce'});
    await page.getByRole('button', {name:'端末設定で動きを軽減中'}).waitFor();
    assert.equal(await page.locator('.portrait-motion:visible').count(), 0);
    await page.locator('[data-character="ZPGPT"]').screenshot({path:join(directory,'ZPGPT-reduced-motion.png')});
  } finally {
    await page.close();
  }
}

async function openPortrait(page, symbol) {
  await page.evaluate(symbol => { location.hash = 'profiles/' + encodeURIComponent(symbol); }, symbol);
  const figure = page.locator(`.asset-portrait[data-character="${symbol}"]`);
  await figure.waitFor();
  await figure.evaluate(element => element.scrollIntoView({block:'center', behavior:'instant'}));
  await figure.locator('canvas').waitFor();
  return figure;
}

async function sequence(figure) {
  return figure.evaluate(async element => {
    const canvas = element.querySelector('canvas');
    const image = element.querySelector('img');
    const width = Math.min(140, canvas.width);
    const height = Math.round(canvas.height * width / canvas.width);
    const count = 24;
    const captureCount = 90;
    const columns = 6;
    const sheet = document.createElement('canvas');
    sheet.width = width * columns;
    sheet.height = height * Math.ceil(captureCount / columns);
    const context = sheet.getContext('2d', {willReadFrequently:true});
    await new Promise(resolve => requestAnimationFrame(resolve));
    const start = performance.now();
    const timestamps = [];
    for (let index = 0; index < captureCount; index++) {
      if (index) await new Promise(resolve => setTimeout(() => requestAnimationFrame(resolve), 120));
      if (!canvas.isConnected || !image.naturalWidth) throw new Error('Portrait stopped while recording');
      timestamps.push(Math.round(performance.now() - start));
      context.drawImage(canvas, width * (index % columns), height * Math.floor(index / columns), width, height);
    }
    // Compare temporal changes inside the authored regions. The strip is also
    // retained for inspection of the actual displayed artwork and the joints.
    const css = getComputedStyle(element);
    function bounds(name) {
      const definition = css.getPropertyValue(name).trim();
      const coords = [...definition.matchAll(/([\d.]+)%/g)].map(match => Number(match[1]) / 100);
      if (definition.startsWith('inset(')) return [coords[3], coords[0], 1 - coords[1], 1 - coords[2]];
      const xs = coords.filter((value, index) => index % 2 === 0);
      const ys = coords.filter((value, index) => index % 2 === 1);
      return [Math.min(...xs), Math.min(...ys), Math.max(...xs), Math.max(...ys)];
    }
    const parts = ['--hair-mask', '--body-mask', '--companion-mask'].map(bounds);
    const xEye = parseFloat(css.getPropertyValue('--eye-left')) / 100;
    const yEye = parseFloat(css.getPropertyValue('--eye-top')) / 100;
    const wEye = parseFloat(css.getPropertyValue('--eye-width')) / 100;
    parts.push([xEye, yEye - .02, xEye + wEye, yEye + .028]);
    const vectors = parts.map(([left, top, right, bottom]) => {
      const x = Math.floor(left * width);
      const y = Math.floor(top * height);
      const w = Math.max(1, Math.floor(right * width) - x);
      const h = Math.max(1, Math.floor(bottom * height) - y);
      const frames = timestamps.map((_, index) => context.getImageData(width * (index % columns) + x,
        height * Math.floor(index / columns) + y, w, h).data);
      return frames.slice(1).map((frame, index) => {
        let change = 0;
        for (let byte = 0; byte < frame.length; byte += 4) change += Math.abs(frame[byte] - frames[index][byte]);
        return Math.round(change * 100 / (w * h)) / 100;
      });
    });
    // Retain a continuous window that includes the strongest sampled eye motion.
    const eyeChanges = vectors[3];
    const peak = eyeChanges.indexOf(Math.max(...eyeChanges));
    const first = Math.max(0, Math.min(captureCount - count, peak - 10));
    const strip = document.createElement('canvas');
    strip.width = width * columns;
    strip.height = height * Math.ceil(count / columns);
    const pixels = strip.getContext('2d');
    for (let index = 0; index < count; index++) {
      const frame = first + index;
      pixels.drawImage(sheet, width * (frame % columns), height * Math.floor(frame / columns), width, height,
        width * (index % columns), height * Math.floor(index / columns), width, height);
    }
    const pinned = timestamps.every((_, index) => {
      const corner = context.getImageData(width * (index % columns), height * Math.floor(index / columns), 2, 2).data;
      const firstCorner = context.getImageData(0, 0, 2, 2).data;
      return corner.every((value, byte) => value === firstCorner[byte]);
    });
    const retained = timestamps.slice(first, first + count).map(time => time - timestamps[first]);
    return {strip:strip.toDataURL('image/jpeg', .94).split(',')[1], width, height, count, columns,
      timestamps:retained, playbackMs:timestamps.at(-1), pinned, vectors};
  });
}

try {
  const index = await pageFor(phone);
  await index.locator('#navigation a[href="#profiles"]').click();
  await index.locator('.asset-portrait').first().waitFor();
  const symbols = await index.locator('.asset-portrait').evaluateAll(figures => figures.map(figure => figure.dataset.character));
  await index.close();
  assert.equal(symbols.length, Number(process.env.CI_PORTRAIT_COUNT ?? 119));
  const selected = process.env.CI_PORTRAIT_SAMPLE ? process.env.CI_PORTRAIT_SAMPLE.split(',') : symbols;
  const directory = join(output, 'sequences');
  await mkdir(directory, {recursive:true});
  const evidence = {};
  await Promise.all([screens(phone), screens(landscape), ...Array.from({length:5}, (_, worker) => (async () => {
    const page = await pageFor(phone);
    try {
      for (const symbol of selected.filter((_, index) => index % 5 === worker)) {
        const figure = await openPortrait(page, symbol);
        const {strip, ...measurements} = await sequence(figure);
        const {vectors, timestamps} = measurements;
        assert(timestamps.at(-1) - timestamps[0] >= 1750, `${symbol} continuous playback duration`);
        assert(measurements.playbackMs >= 10000, `${symbol} complete observed gesture cycle`);
        assert(measurements.pinned, `${symbol} fixed artwork corner`);
        assert(vectors.every(values => Math.max(...values) > 0.08), `${symbol} motion in all four artwork regions ${vectors.map(v => Math.max(...v))}`);
        assert(vectors[2].some((value, index) => Math.abs(value - vectors[0][index]) > 0.15), `${symbol} companion motion timing`);
        assert(!evidence[symbol], `Duplicate portrait ${symbol}`);
        evidence[symbol] = measurements;
        await writeFile(join(directory, symbol + '.jpg'), Buffer.from(strip, 'base64'));
      }
    } finally {
      await page.close();
    }
  })())]);
  assert.equal(Object.keys(evidence).length, selected.length);
  await writeFile(join(directory, 'capture.json'), JSON.stringify(evidence));
  console.log(`Recorded ${selected.length} portraits at natural speed through complete gesture cycles`);
} finally {
  await browser.close();
}
