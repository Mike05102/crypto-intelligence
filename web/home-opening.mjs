import {hourlyPostTickers, rankGainers, renderGainers, requestDirectTickers} from './market-gainers.mjs';
import {portraitRenderer} from './portraits.mjs';
import {$, t, node, link, date} from './app-ui.mjs';

function homeRoute() {
  const id = location.hash.slice(1).split('/')[0];
  return id === 'home' || !Array.from($('navigation').querySelectorAll('a')).some(anchor => anchor.hash === '#' + id);
}

const onHome = homeRoute();

export const makePortrait = portraitRenderer(node, t);
let gainerMotion;
let stopGainerMotion;
export function showGainers(ranked, loading, names) {
  if (!renderGainers(ranked, loading, {node, $, t, link, date, names, makePortrait})) return;
  stopGainerMotion?.();
  stopGainerMotion = null;
  if (!ranked.length) return;
  gainerMotion ??= import('./portrait-motion.mjs').catch(() => null);
  gainerMotion.then(motion => {
    const list = $('gainers-list');
    if (motion && !stopGainerMotion && list.querySelector('.asset-portrait')) {
      stopGainerMotion = motion.mountPortraitMotion(list);
    }
  });
}

async function firstGainers() {
  const host = $('gainers-list');
  if (!onHome || !host.dataset.feed || !host.dataset.eligible) return {};
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), 1700);
  try {
    const reply = await fetch(host.dataset.feed, {signal:controller.signal, credentials:'same-origin',
      referrerPolicy:'no-referrer'});
    if (!reply.ok) return {};
    const eligible = new Set(host.dataset.eligible.split(' '));
    const {tickers, names} = hourlyPostTickers(await reply.json(), eligible);
    if (homeRoute() && Object.keys(tickers).length) {
      showGainers(rankGainers(tickers, eligible), false, names);
    }
    return tickers;
  } catch {
    return {};
  } finally {
    clearTimeout(timeout);
  }
}


if (onHome) showGainers([], true);
const opening = firstGainers().then(async tickers => {
  const host = $('gainers-list');
  if (!homeRoute() || !host.dataset.slugs || Object.keys(tickers).length >= 3) return {tickers, direct:null};
  const attemptedAt = Date.now();
  const request = requestDirectTickers(JSON.parse(host.dataset.slugs));
  const direct = {request, attemptedAt, rows:null};
  request.then(rows => {
    direct.rows = rows;
    if (!homeRoute() || host.dataset.dashboardReady) return;
    const eligible = new Set(host.dataset.eligible.split(' '));
    const combined = {...tickers};
    for (const [symbol, quote] of Object.entries(rows)) {
      if (!combined[symbol] || Date.parse(quote.time) >= Date.parse(combined[symbol].time)) combined[symbol] = quote;
    }
    const ranked = rankGainers(combined, eligible);
    showGainers(ranked, !ranked.length, new Map(Object.entries(JSON.parse(host.dataset.names))));
  });
  // Give the already-started small request a head start without blocking the dashboard on it.
  await Promise.race([request, new Promise(resolve => setTimeout(resolve, 650))]);
  return {tickers, direct};
});

export const initialMarket = opening.then(async ({tickers, direct}) => {
  const response = await fetch(new URL('market.json', import.meta.url), {priority:homeRoute() ? 'low' : 'auto'});
  if (!response.ok) throw Error(response.status);
  return {market:await response.json(), tickers, direct};
});
// The main module owns visible error handling even if its import is still loading.
initialMarket.catch(() => {});

opening.then(() => import('./app.mjs')).catch(() => {
  $('load').classList.add('load-error');
  $('load').textContent = t('市場画面を読み込めませんでした。', 'The market dashboard could not be loaded.');
});
