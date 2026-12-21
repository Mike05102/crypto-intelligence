import assert from 'node:assert/strict';
import {mergeEdition} from '../functions/news.js';

const article = {
  url: 'https://www.justice.gov/opa/pr/example', date: '2026-12-21T03:12:00Z', symbols: ['BTC'],
  title: ['公表資料', '<script>Headline</script>'], change: ['発表', 'Change'],
  why: ['背景', 'Context'], credit: 'https://bitminer.io/ledger/enforcement/',
};
const seed = '<!-- news-edition --><section data-news-date="2026-12-20" data-news-url="https://example.com/old">Fallback</section><!-- /news-edition -->';
const now = Date.parse('2026-12-21T03:30:00Z');
const ja = mergeEdition(seed, [article], 'ja', now);
assert.match(ja, /12:12 JST<\/time> · BTC/);
assert.match(ja, /Bitminer.io/);
assert.match(ja, /Fallback/);
const en = mergeEdition(ja, [article, {...article, url:'javascript:alert(1)'},
  {...article, date:'2026-99-99T03:12:00Z'}, {...article, url:'https://example.com/future', date:'2026-12-22'}], 'en', now);
assert.match(en, /03:12 UTC<\/time> · BTC/);
assert.match(en, /&lt;script&gt;Headline&lt;\/script&gt;/);
assert.equal((en.match(/justice\.gov/g) ?? []).length, 2);
assert.doesNotMatch(en, /javascript:|example.com\/future/);
const dated = mergeEdition(seed, [{...article, date:'2026-12-21'}], 'en', now);
assert.match(dated, /<time datetime="2026-12-21">2026-12-21<\/time>/);
console.log('Bilingual, dated news HTML merge, deduplication and safe source links verified');
