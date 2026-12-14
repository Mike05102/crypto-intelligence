import assert from 'node:assert/strict';
import {jstDay, recentHeadlines} from '../web/today-news.mjs';

const rows = [
  {id:'yesterday', published_at:'2026-12-10T14:59:59Z'},
  {id:'midnight', published_at:'2026-12-11T00:00:00+09:00'},
  {id:'exact', published_at:'2026-12-10T15:12:01Z'},
  {id:'future', published_at:'2026-12-10T15:14:00Z'},
  {id:'synthetic-midnight', published_at:'2026-12-11T00:00:00+09:00', date_kind:'date'},
  {id:'too-old', published_at:'2026-12-09T14:59:58Z'},
  {id:'date-only', published_at:'2026-12-11'},
  {id:'observed', published_at:'2026-12-10T15:00:00Z', date_kind:'observed'},
];
const before = Date.parse('2026-12-10T14:59:59Z');
const now = Date.parse('2026-12-10T15:12:30Z');
assert.deepEqual(recentHeadlines(rows, before).map(row => row.id), ['yesterday']);
assert.deepEqual(recentHeadlines(rows, now).map(row => row.id), ['exact','midnight','yesterday']);
assert.equal(jstDay(now),'2026-12-11');
assert.deepEqual(recentHeadlines(rows, Date.parse('2026-12-12T15:12:30Z')), []);
