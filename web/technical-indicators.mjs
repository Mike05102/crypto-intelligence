import {DAY} from './price-chart.mjs';

const PERIODS = [20, 50, 200];

function average(values) {
  return values.reduce((sum, value) => sum + value, 0) / values.length;
}

function nextEMA(state, value, period) {
  if (state.value == null) {
    state.seed.push(value);
    if (state.seed.length === period) state.value = average(state.seed);
  } else state.value += (value - state.value) * 2 / (period + 1);
  return state.value;
}

export function indicators(rows) {
  const result = {sma:Object.fromEntries(PERIODS.map(period => [period, []])), rsi:[], macd:[], signal:[]};
  let close = [];
  let gains = [];
  let losses = [];
  let gain, loss, fast, slow, signal;
  let previous;
  for (const row of rows) {
    if (!previous || row.end - previous.end !== DAY) {
      close = [];
      gains = [];
      losses = [];
      gain = loss = null;
      fast = {seed:[]};
      slow = {seed:[]};
      signal = {seed:[]};
      previous = null;
    }
    close.push(row.close);
    if (close.length > 200) close.shift();
    const point = value => ({end:row.end, value});
    for (const period of PERIODS) if (close.length >= period) result.sma[period].push(point(average(close.slice(-period))));
    if (previous) {
      const change = row.close - previous.close;
      const up = Math.max(change, 0);
      const down = Math.max(-change, 0);
      if (gain == null) {
        gains.push(up);
        losses.push(down);
        if (gains.length === 14) {
          gain = average(gains);
          loss = average(losses);
        }
      } else {
        gain = (gain * 13 + up) / 14;
        loss = (loss * 13 + down) / 14;
      }
      if (gain != null) result.rsi.push(point(!gain && !loss ? 50 : !loss ? 100 : 100 - 100 / (1 + gain / loss)));
    }
    const ema12 = nextEMA(fast, row.close, 12);
    const ema26 = nextEMA(slow, row.close, 26);
    if (ema26 != null) {
      const difference = ema12 - ema26;
      result.macd.push(point(difference));
      const signalValue = nextEMA(signal, difference, 9);
      if (signalValue != null) result.signal.push(point(signalValue));
    }
    previous = row;
  }
  return result;
}

// Returns use exact uninterrupted daily closes; never bridge missing sessions.
export function trailingReturns(rows, periods = [1, 7, 30, 90]) {
  const end = rows.at(-1);
  return Object.fromEntries(periods.map(days => {
    const window = rows.slice(-(days + 1));
    const valid = end && window.length === days + 1 && window.every((row, i) =>
      Number.isFinite(row.close) && row.close > 0 && (!i || row.end - window[i - 1].end === DAY));
    return [days, valid ? end.close / window[0].close - 1 : null];
  }));
}
