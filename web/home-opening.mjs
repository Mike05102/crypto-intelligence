import {rankGainers, renderGainers} from './market-gainers.mjs';
import {homeRoute, openingEligible, openingFeed, openingNames} from './home-feed.mjs';
import {portraitRenderer} from './portraits.mjs';
import {$, t, node, link, date, canonicalRedirectPending} from './app-ui.mjs';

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

if (!canonicalRedirectPending && homeRoute()) showGainers([], true);
const opening = openingFeed.then(async ({tickers, names, direct}) => {
  if (!canonicalRedirectPending && homeRoute() && Object.keys(tickers).length) {
    showGainers(rankGainers(tickers, openingEligible), false, names);
  }
  if (direct) {
    direct.request.then(() => {
      if (!homeRoute() || $('gainers-list').dataset.dashboardReady) return;
      const {ranked} = direct;
      showGainers(ranked, !ranked.length, openingNames);
    });
    // The head script starts the request ahead of the portrait and dashboard modules.
    await Promise.race([direct.request, new Promise(resolve => setTimeout(resolve,
      Math.max(0, direct.attemptedAt + 650 - Date.now())))]);
  }
  return {tickers, direct};
});

export const initialMarket = canonicalRedirectPending ? Promise.resolve(null) : opening.then(async ({tickers, direct}) => {
  const response = await fetch(new URL('market.json', import.meta.url), {priority:homeRoute() ? 'low' : 'auto'});
  if (!response.ok) throw Error(response.status);
  return {market:await response.json(), tickers, direct};
});
// The main module owns visible error handling even if its import is still loading.
initialMarket.catch(() => {});

const dashboardReady = document.readyState === 'loading'
  ? new Promise(resolve => document.addEventListener('DOMContentLoaded', resolve, {once:true}))
  : Promise.resolve();
if (!canonicalRedirectPending) Promise.all([opening, dashboardReady]).then(() => import('./app.mjs')).catch(() => {
  $('load').classList.add('load-error');
  $('load').textContent = t('市場画面を読み込めませんでした。', 'The market dashboard could not be loaded.');
});
