import {createRequire} from 'node:module';
import {mkdir, writeFile} from 'node:fs/promises';
import assert from 'node:assert/strict';
const {webkit} = createRequire(import.meta.url)('playwright');
const browser = await webkit.launch();
const base = process.env.CI_TEST_URL;
const output = process.env.CI_VISUAL_DIR;
const symbols = process.env.CI_PORTRAIT_SAMPLE?.split(',') ?? ['BTC', 'XRP', 'LINK'];
try {
  for (const symbol of symbols) {
    const page = await browser.newPage({viewport:{width:390,height:844}, isMobile:true, hasTouch:true});
    await page.goto(base + '#profiles/' + symbol);
    const figure = page.locator(`.asset-portrait[data-character="${symbol}"]`);
    await figure.scrollIntoViewIfNeeded();
    const recording = await figure.locator('canvas').evaluate(async canvas => {
      const frames = [];
      const beginning = performance.now();
      let now;
      do {
        now = await new Promise(resolve => requestAnimationFrame(resolve));
        const elapsed = now - beginning;
        if (!frames.length || elapsed - frames.at(-1).time >= 41) {
          frames.push({time:elapsed, jpg:canvas.toDataURL('image/jpeg', .92).split(',')[1]});
        }
      } while (now - beginning < 11000);
      return frames;
    });
    assert(recording.at(-1).time >= 10000);
    const directory = output + '/' + symbol;
    await mkdir(directory, {recursive:true});
    for (const [index, {jpg}] of recording.entries()) {
      await writeFile(directory + '/' + String(index).padStart(4,'0') + '.jpg', Buffer.from(jpg, 'base64'));
    }
    const timing = recording.map(row => row.time);
    const list = recording.map((_, i) => ['file ' + String(i).padStart(4,'0') + '.jpg',
      'duration ' + (i + 1 < timing.length ? (timing[i + 1] - timing[i]) / 1000 : .05)].join('\n')).join('\n');
    await writeFile(directory + '/frames.txt', list + '\nfile ' + String(timing.length - 1).padStart(4,'0') + '.jpg\n');
    console.log(symbol, recording.length, (timing.at(-1) - timing[0]) / 1000);
    await page.close();
  }
} finally {
  await browser.close();
}
