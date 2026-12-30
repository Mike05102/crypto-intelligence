import assert from 'node:assert/strict';import {compareTransfer} from '../web/transfer-cost.mjs';
assert.deepEqual(compareTransfer('0.001',{fee:'0.0004',minimum:'0.001'}),{meetsMinimum:true,feeRatio:40});
assert.equal(compareTransfer('0.0009',{fee:'0.0004',minimum:'0.001'}).meetsMinimum,false);
assert.deepEqual(compareTransfer('0.000000000000000001',{fee:'0',minimum:'0.000000000000000001'}),{meetsMinimum:true,feeRatio:0});
assert.equal(compareTransfer('0.001',{fee:'0.001',minimum:'0.001'}).feeRatio,100);
for(const q of ['','-1','0','0.0000000000000000001','1e-7','1,000','1000000000001'])assert.equal(compareTransfer(q,{fee:'0',minimum:'0.01'}),null);
console.log('Transfer calculator exact decimal boundaries and ratios passed');
