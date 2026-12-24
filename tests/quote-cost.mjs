import assert from 'node:assert/strict';
import { roundTripCost, quoteComparison } from '../web/quote-cost.mjs';
assert.equal(roundTripCost(100000, 99000, 0, 0), 1000);
assert.equal(roundTripCost(100000, 99000, 0.05, 0.05), 1099.5);
assert.equal(roundTripCost(100000, 99000, 0.15, 0.15), 1298.5);
assert.equal(roundTripCost(100000, 99700, 0.15, 0.15), 599.55);
const comparison = quoteComparison([100000, 99000, 0, 0], [100000, 99700, 0.15, 0.15]);
assert.equal(comparison.a, 1000);
assert.equal(comparison.b, 599.55);
assert.ok(Math.abs(comparison.difference - 400.45) < 1e-8);
assert.equal(roundTripCost(10000, 10000, -0.01, -0.01), -2);
assert.equal(roundTripCost(10000, 10100, 0, 0), -100);
assert.equal(roundTripCost(100, 100, 0, 0), 0);
for (const args of [[0, 100, 0, 0], [1, -1, 0, 0], [1, 1, 0, 101],
                    [Infinity, 1, 0, 0], [NaN, 1, 0, 0], [1, 1, -100, 0],
                    [1e13, 1, 0, 0], ['1', 1, 0, 0]]) {
  assert.equal(roundTripCost(...args), null);
}
assert.equal(quoteComparison([1, 1, 0, 0], [0, 1, 0, 0]), null);
console.log('quote-cost calculations passed');
