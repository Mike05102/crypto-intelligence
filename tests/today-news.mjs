import assert from 'node:assert/strict';
import {jstDay, nextJstMidnight, todayHeadlines} from '../web/today-news.mjs';

const rows = [
  {id:'yesterday', published_at:'2026-12-10T14:59:59Z'},
  {id:'midnight', published_at:'2026-12-11T00:00:00+09:00'},
  {id:'exact', published_at:'2026-12-10T15:12:01Z'},
  {id:'future', published_at:'2026-12-10T15:14:00Z'},
  {id:'date-only', published_at:'2026-12-11'},
  {id:'observed', published_at:'2026-12-10T15:00:00Z', date_kind:'observed'},
];
const before = Date.parse('2026-12-10T14:59:59Z');
const now = Date.parse('2026-12-10T15:12:30Z');
assert.deepEqual(todayHeadlines(rows, before).map(row => row.id), ['yesterday']);
assert.deepEqual(todayHeadlines(rows, now).map(row => row.id), ['exact','midnight']);
assert.equal(jstDay(now),'2026-12-11');
assert.equal(nextJstMidnight(before),Date.parse('2026-12-10T15:00:00Z'));
