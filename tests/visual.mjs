import {createRequire} from 'node:module';
import {mkdir, writeFile} from 'node:fs/promises';
import {join} from 'node:path';
import assert from 'node:assert/strict';
import {animatedPortraits} from '../web/portrait-motion.mjs';

const {chromium, webkit} = createRequire(import.meta.url)('playwright');
const engine = process.env.CI_WEBKIT === '1' ? webkit : chromium;
const browser = await engine.launch(engine === chromium
  ? {executablePath:process.env.CI_CHROMIUM, args:['--no-sandbox']} : {});
const output = process.env.CI_VISUAL_DIR;
const base = process.env.CI_TEST_URL;
const phone = {width:390, height:844};
const landscape = {width:844, height:390};

async function screens(viewport) {
  const directory = join(output, String(viewport.width));
  await mkdir(directory, {recursive:true});
  const page = await browser.newPage({viewport, isMobile:true, hasTouch:true});
  try {
    await page.goto(base + '#signals/XRP/chart');
    await page.getByRole('heading', {name:'MACD (12, 26, 9)'}).waitFor();
    await page.locator('#asset-analysis-panel').screenshot({path:join(directory, 'asset-chart.png')});
    await page.locator('#analysis-sections button').nth(1).tap();
    await page.getByRole('heading', {name:'量子耐性への移行'}).waitFor();
    await page.locator('#asset-analysis-panel').screenshot({path:join(directory, 'asset-fundamentals.png')});
    await page.locator('#analysis-sections button').nth(2).tap();
    await page.getByRole('heading', {name:/2027年の優先事項/}).waitFor();
    await page.getByRole('heading', {name:/2027年の優先事項/}).locator('..')
      .screenshot({path:join(directory, 'asset-news.png')});
    await page.locator('#analysis-market > summary').tap();
    await page.locator('.signal-rule-button').first().waitFor();
    await page.locator('#signal-lead').screenshot({path:join(directory, 'signals.png')});
    const chart = page.locator('.signal-rule-selected');
    for (const id of ['CI-S02', 'CI-S03', 'CI-S04', 'CI-S05', 'CI-S06', 'CI-S07', 'CI-S08']) {
      await page.locator('.signal-rule-button[data-rule="' + id + '"]').tap();
      await chart.screenshot({path:join(directory, id + '.png')});
    }
    await page.locator('#language').tap();
    await page.getByRole('heading', {name:/makes XRPL quantum readiness a 2027 priority/}).waitFor();
    const market = page.locator('#analysis-market');
    const summary = market.getByText('Market rankings and historical outcomes', {exact:true});
    await summary.waitFor();
    if (!(await market.evaluate(details => details.open))) await summary.tap();
    await page.locator('.signal-rule-button').first().waitFor();
    await page.locator('#signal-lead').screenshot({path:join(directory, 'signals-en.png')});
  } finally {
    await page.close();
  }
}

async function record(symbol) {
  const page = await browser.newPage({viewport:phone, isMobile:true, hasTouch:true});
  try {
    await page.goto(base + '#profiles/' + symbol);
    const figure = page.locator('.asset-portrait[data-character="' + symbol + '"]');
    const overlay = figure.locator('svg.portrait-motion');
    await figure.scrollIntoViewIfNeeded();
    await overlay.waitFor({state:'attached'});
    await figure.evaluate(element => element.scrollIntoView({block:'center', behavior:'instant'}));
    const directory = join(output,'sequences',symbol);
    await mkdir(directory, {recursive:true});
    const clip = await figure.boundingBox();
    const start = performance.now();
    const states = [];
    const poses = new Set();
    while (performance.now() - start < 10700) {
      const elapsed = performance.now() - start;
      const parts = await overlay.locator('g').evaluateAll(elements => elements
        .filter(part => getComputedStyle(part).visibility === 'visible').map(part => part.getAttribute('class')));
      parts.forEach(part => poses.add(part));
      const index = String(states.length).padStart(3,'0');
      const filename = index + '.jpg';
      states.push({filename, time:elapsed, parts});
      await page.screenshot({path:join(directory, filename), clip, type:'jpeg', quality:90});
      await new Promise(resolve => setTimeout(resolve, 27));
    }
    assert(poses.has('portrait-blink-frame'), symbol + ' character blink');
    assert(poses.has('portrait-companion-frame'), symbol + ' companion pose');
    assert(states.at(-1).time >= 10000, symbol + ' observed playback exceeds 10 seconds');
    assert(await figure.locator('img').isVisible());
    const timing = states.map((frame,i) => 'file ' + frame.filename + '\nduration ' +
      (i + 1 < states.length ? (states[i + 1].time - frame.time) / 1000 : .05)).join('\n');
    await writeFile(join(directory,'frames.txt'), timing + '\nfile ' + states.at(-1).filename + '\n');
    await writeFile(join(directory,'frames.json'), JSON.stringify(states));
    console.log(symbol, states.length, Math.round(states.at(-1).time), [...poses]);
  } finally {
    await page.close();
  }
}

try {
  await Promise.all([screens(phone), screens(landscape)]);
  for (const symbol of animatedPortraits) await record(symbol);
  const page = await browser.newPage({viewport:phone, isMobile:true, hasTouch:true});
  await page.goto(base + '#profiles');
  const figures = page.locator('.asset-portrait');
  await figures.first().waitFor();
  assert.equal(await figures.count(), 119);
  assert.equal(await page.locator('#profiles canvas').count(), 0);
  assert((await page.locator('svg.portrait-motion').count()) <= animatedPortraits.length);
  await page.close();
} finally {
  await browser.close();
}
