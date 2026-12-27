import {GAINER_PORTRAIT_SIZES, gainerPortraitSrcset, hourlyPostTickers, rankGainers,
  requestDirectTickers} from './market-gainers.mjs';
import {canonicalRedirectPending} from './app-ui.mjs';

export function homeRoute() {
  return !/^#(?:directory|signals|profiles|news|about)(?:\/|$)/.test(location.hash);
}

const configuration = document.getElementById('home-feed-config');
const config = configuration ? JSON.parse(configuration.textContent) : {};
export const openingEligible = new Set(config.eligible);
export const openingNames = new Map(Object.entries(config.names ?? {}));
const portraits = new Set(config.portraits);
const preloaded = new Set();

function preloadPortraits(ranked) {
  if (!homeRoute()) return;
  for (const [symbol] of ranked.slice(0, 2)) {
    if (preloaded.has(symbol) || !portraits.has(symbol)) continue;
    preloaded.add(symbol);
    const image = document.createElement('link');
    image.rel = 'preload';
    image.as = 'image';
    image.fetchPriority = 'high';
    image.imageSizes = GAINER_PORTRAIT_SIZES;
    image.imageSrcset = gainerPortraitSrcset(symbol.toLowerCase() + '.webp');
    document.head.append(image);
  }
}

async function readPosts() {
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), 1700);
  try {
    const response = await fetch(config.feed, {signal:controller.signal, credentials:'same-origin',
      referrerPolicy:'no-referrer'});
    return response.ok ? hourlyPostTickers(await response.json(), openingEligible) : null;
  } catch {
    return null;
  } finally {
    clearTimeout(timeout);
  }
}

async function openFeed() {
  if (canonicalRedirectPending || !homeRoute() || !config.feed) return {tickers:{}, names:openingNames, direct:null};
  const posts = await readPosts();
  const tickers = posts?.tickers ?? {};
  const names = posts?.names ?? openingNames;
  preloadPortraits(Object.entries(tickers));
  if (!homeRoute() || !config.slugs || Object.keys(tickers).length >= 3) return {tickers, names, direct:null};
  const direct = {attemptedAt:Date.now(), rows:null, request:requestDirectTickers(config.slugs)};
  direct.request.then(rows => {
    direct.rows = rows;
    const combined = {...tickers};
    for (const [symbol, quote] of Object.entries(rows)) {
      if (!combined[symbol] || Date.parse(quote.time) >= Date.parse(combined[symbol].time)) combined[symbol] = quote;
    }
    direct.ranked = rankGainers(combined, openingEligible);
    if (!document.getElementById('gainers-list')?.dataset.dashboardReady) preloadPortraits(direct.ranked);
  });
  return {tickers, names, direct};
}

export const openingFeed = openFeed();
