import assert from 'node:assert/strict';
import {mkdir, writeFile} from 'node:fs/promises';
import {readFileSync} from 'node:fs';
import {join} from 'node:path';
import {portraitLayers} from '../web/portrait-motion-layers.mjs';

const symbols = readFileSync(new URL('../data/character-production.csv', import.meta.url), 'utf8').trim()
  .split('\n').slice(1).map(line => line.split(',')[0]);
const representatives = new Set(['BTC','ARB','OMG','ZPGPT','SHIB','PEPE']);
const replacements = new Set(['SHIB','PEPE']);
const jump = '.portrait-jump-frame';
const activeJump = '.portrait-jump-frame, [data-swap-motion]';
const blink = '.portrait-blink';

async function select(page, symbol) {
  await page.locator('#profile-asset').selectOption(symbol);
  const figure = page.locator('#profile-list .asset-portrait[data-character="' + symbol + '"]');
  await figure.waitFor();
  await figure.evaluate(element => element.scrollIntoView({block:'center',behavior:'instant'}));
  return figure;
}

async function inspect(figure) {
  return figure.evaluate(async element => {
    const swapped = element.querySelector('.portrait-swap-frame');
    const ground = element.querySelector(swapped ? '.portrait-swap-ground' : '.portrait-jump-ground');
    const companion = element.querySelector(swapped ? '.portrait-swap-animal' : '.portrait-jump-companion');
    const eyes = element.querySelector('.portrait-blink-closed');
    const image = element.querySelector('img');
    const sprite = new Image();
    sprite.src = getComputedStyle(companion).backgroundImage.slice(5,-2);
    await sprite.decode();
    const timeline = {blink:false,jump:false,rest:false};
    const deadline = performance.now() + 5600;
    let correct = true;
    do {
      const sheet = getComputedStyle(companion);
      const on = sheet.visibility === 'visible';
      const state = new DOMMatrixReadOnly(sheet.transform === 'none' ? undefined : sheet.transform);
      const still = state.a === 1 && state.b === 0 && state.c === 0 && state.d === 1 && state.e === 0;
      correct &&= still && getComputedStyle(image).transform === 'none' &&
        getComputedStyle(ground).transform === 'none' &&
        getComputedStyle(ground).visibility === sheet.visibility;
      timeline.jump ||= on && Math.abs(state.f) >= 1.5;
      timeline.rest ||= (swapped || !on) && Math.abs(state.f) < .05;
      timeline.blink ||= getComputedStyle(eyes).visibility === 'visible';
      if (!Object.values(timeline).every(Boolean)) await new Promise(resolve => setTimeout(resolve,35));
    } while (!Object.values(timeline).every(Boolean) && performance.now() < deadline);
    return {correct, ...timeline, sprite:sprite.naturalWidth > 0, art:image.naturalWidth > 0};
  });
}

async function record(figure, directory, symbol) {
  const frames = [await figure.screenshot({scale:'css',path:join(directory, symbol + '-0.png')})];
  await figure.evaluate(async element => {
    const part = element.querySelector('.portrait-jump-companion, .portrait-swap-animal');
    const deadline = performance.now() + 5400;
    while (!(getComputedStyle(part).visibility === 'visible' && getComputedStyle(part).transform !== 'none') &&
           performance.now() < deadline) {
      await new Promise(resolve => setTimeout(resolve,25));
    }
  });
  for (let index = 1; index < 7; index++) {
    frames.push(await figure.screenshot({scale:'css',path:join(directory, symbol + '-' + index + '.png')}));
    await new Promise(resolve => setTimeout(resolve,160));
  }
  assert(frames.some(frame => !frame.equals(frames[0])), symbol + ' rendered static frames');
}

export async function verifyPortraits(browser, base, directory, viewport) {
  const page = await browser.newPage({viewport, isMobile:true, hasTouch:true});
  await page.route(url => ['static.cloudflareinsights.com','cloudflareinsights.com'].includes(url.hostname) ||
    url.pathname.startsWith('/cdn-cgi/rum'), route => route.abort());
  const list = page.locator('#profile-list');
  const failures = [];
  const verified = [];
  await mkdir(directory,{recursive:true});
  try {
    assert.deepEqual(Object.keys(portraitLayers).sort(), symbols.slice().sort());
    await page.goto(base + '#profiles');
    await list.locator('.asset-portrait').first().waitFor();
    // The official registry and supplemental listings can change without an artwork update.
    // Verify exactly the canonical live asset set, while retaining the full artwork manifest check.
    const sitemap = await page.request.get(new URL('/sitemap.txt', base).href);
    assert(sitemap.ok(), 'canonical sitemap is unavailable');
    const routes = (await sitemap.text()).trim().split(/\r?\n/).map(url => new URL(url).pathname);
    const active = routes.filter(path => /^\/assets\/[^/]+\/$/.test(path))
      .map(path => decodeURIComponent(path.split('/')[2]).toUpperCase());
    assert(active.length > 0 && new Set(active).size === active.length, 'asset sitemap must be nonempty and unique');
    const activeSymbols = symbols.filter(symbol => active.includes(symbol));
    assert.deepEqual(activeSymbols.slice().sort(), active.slice().sort(), 'missing artwork for canonical assets');
    const displayed = await list.locator('.asset-portrait').evaluateAll(nodes => nodes.map(node => node.dataset.character));
    assert.deepEqual(displayed.sort(), activeSymbols.slice().sort(), 'portrait catalogue differs from canonical active assets');
    assert.equal(await list.locator('button').count(),0);
    const first = list.locator('.asset-portrait').first();
    await first.scrollIntoViewIfNeeded();
    await first.locator(jump).waitFor();
    for (const symbol of activeSymbols) {
      try {
        const figure = await select(page,symbol);
        if (replacements.has(symbol)) await figure.locator(blink).waitFor({timeout:4500});
        else await figure.locator(jump).waitFor({timeout:4500});
        assert.equal(await list.locator(activeJump).count(),1);
        const result = await inspect(figure);
        assert(Object.values(result).every(Boolean),JSON.stringify(result));
        if (viewport.width === 390 && representatives.has(symbol)) await record(figure,directory,symbol);
        verified.push(symbol);
      } catch (error) {
        const message = String(error.message).split('\n')[0];
        failures.push({symbol,message});
        console.error(symbol,message);
      }
    }
    await page.emulateMedia({reducedMotion:'reduce'});
    await list.locator(activeJump).waitFor({state:'detached'});
    assert.equal(await list.locator(blink).count(),0);
    for (const symbol of activeSymbols) {
      const figure = await select(page,symbol);
      assert.equal(await figure.locator(jump).count(),0,symbol + ' ignores reduced motion');
      assert(await figure.locator('img').isVisible());
    }
    await page.emulateMedia({reducedMotion:'no-preference'});
    await page.locator('#navigation a[href="#home"]').click();
    await page.locator('#home').waitFor();
    assert.equal(await list.locator(activeJump).count(),0);
    const report = {viewport, expected:activeSymbols.length, passed:verified.length, failures};
    await writeFile(join(directory,'report.json'),JSON.stringify(report,null,2) + '\n');
    console.log(JSON.stringify(report));
    assert.deepEqual(failures,[]);
  } finally {
    await page.close();
  }
}
