import {createRequire} from 'node:module';
import {mkdir} from 'node:fs/promises';
import {join} from 'node:path';
import {verifyPortraits} from './portrait-motion.mjs';
import {verifyAssetSignals} from './asset-signal-visual.mjs';

const {chromium, webkit} = createRequire(import.meta.url)('playwright');
const engine = process.env.CI_WEBKIT === '1' ? webkit : chromium;
const browser = await engine.launch(engine === chromium
  ? {executablePath:process.env.CI_CHROMIUM, args:['--no-sandbox']} : {});
const output = process.env.CI_VISUAL_DIR;
const base = process.env.CI_TEST_URL;
const phone = {width:390, height:844};
const landscape = {width:844, height:390};

async function screens(viewport, homeOnly = false) {
  const directory = join(output, String(viewport.width));
  await mkdir(directory, {recursive:true});
  const page = await browser.newPage({viewport, isMobile:viewport.width < 1000, hasTouch:viewport.width < 1000});
  try {
    await page.goto(base + '#home');
    await page.locator('#home-quote-grid article').first().waitFor();
    await page.screenshot({path:join(directory, 'homepage.png'), fullPage:true});
    if (homeOnly) return;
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

try {
  await Promise.all([screens(phone), screens(landscape), screens({width:1440,height:900}, true)]);
  await Promise.all([phone, landscape].map(viewport =>
    verifyAssetSignals(browser, base, join(output, 'asset-signals-' + viewport.width), viewport)));
  for (const viewport of [phone, landscape]) {
    await verifyPortraits(browser, base, join(output, 'portraits-' + viewport.width), viewport);
  }
} finally {
  await browser.close();
}
