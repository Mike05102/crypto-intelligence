import {newQaPage,analyticsGuardTotals} from './analytics-guard.mjs';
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
  const page = await newQaPage(browser,{viewport, isMobile:viewport.width < 1000, hasTouch:viewport.width < 1000},base);
  try {
    await page.goto(base + '#home');
    await page.locator('#market-table table tbody tr').first().waitFor();
    await page.screenshot({path:join(directory, 'homepage.png'), fullPage:true});
    if (homeOnly) return;
    await page.goto(base + '#signals/XRP/chart');
    await page.getByRole('heading', {name:'MACD (12, 26, 9)'}).waitFor();
    await page.screenshot({path:join(directory, 'asset-chart.png')});
    await page.locator('#analysis-sections button').nth(1).tap();
    await page.locator('#asset-analysis-panel .fundamental-figures').first().waitFor();
    await page.locator('#asset-analysis-panel').getByRole('heading',{name:'何に使う？'}).waitFor();
    if(await page.locator('#asset-analysis-panel .topic-comparison').count())throw Error('Quantum comparison remains in fundamentals');
    await page.screenshot({path:join(directory, 'asset-fundamentals.png')});
    await page.locator('#analysis-sections button').nth(2).tap();
    await page.getByRole('heading', {name:/2027年の優先事項/}).waitFor();
    await page.getByRole('heading', {name:/2027年の優先事項/}).locator('..')
      .screenshot({path:join(directory, 'asset-news.png')});
    await page.locator('#analysis-views a[href="#signals/market"]').tap();
    const picker = page.locator('#market-signal-choice');
    await picker.waitFor();
    await page.locator('#signal-lead').screenshot({path:join(directory, 'signals.png')});
    await page.locator('#rule-list > article').last().waitFor();
    await page.locator('#rule-list').screenshot({path:join(directory, 'eight-signal-results.png')});
    const chart = page.locator('.signal-rule-selected');
    for (const id of ['CI-S02', 'CI-S03', 'CI-S04', 'CI-S05', 'CI-S06', 'CI-S07', 'CI-S08']) {
      await picker.selectOption(id);
      await chart.screenshot({path:join(directory, id + '.png')});
    }
    await page.locator('#language').tap();
    await page.getByRole('heading', {name:'Market analysis',exact:true}).waitFor();
    await picker.waitFor();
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
  console.log('Visual QA RUM isolation totals:',JSON.stringify(analyticsGuardTotals()));
}
