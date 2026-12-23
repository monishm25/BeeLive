import test from 'node:test';
import assert from 'node:assert/strict';
import {parseDemoWeight, nextDemoWeight, selectWeightDisplay} from '../src/utils/demoWeight.js';
test('input validation accepts zero/decimal and rejects invalid weights', () => {
  assert.equal(parseDemoWeight('0'), 0);
  assert.equal(parseDemoWeight('1000.25'), 1000.25);
  for(const input of ['', ' ', 'abc', '-1', 'Infinity', '25001'])
    assert.throws(() => parseDemoWeight(input));
});
test('noise stays within ±3 grams and never goes negative', () => {
  assert.equal(nextDemoWeight(1000, () => 0),997);
  assert.equal(nextDemoWeight(1000, () => 1),1003);
  assert.equal(nextDemoWeight(0, () => 0),0);
  for(let i=0;i<10000;i++) {
    const value=nextDemoWeight(1000);
    assert.ok(value>=997 && value<=1003);
  }
});
test('override leaves hardware objects, calibration and other sensors untouched', () => {
  const live=Object.freeze({benchWeightGrams:908.7, weight:null, weightCalibrated:false, innerTemperature:27.3});
  const history=Object.freeze([Object.freeze({...live,timestamp:'hardware'})]);
  const demo={current:1001.56, history:[{benchWeightGrams:1001.56,timestamp:'demo',weightSource:'demo'}]};
  const shown=selectWeightDisplay(live,history,demo);
  assert.equal(shown.sensorData.benchWeightGrams,1001.56);
  assert.equal(shown.sensorData.innerTemperature,27.3);
  assert.equal(shown.sensorData.weight,null);
  assert.equal(shown.sensorData.weightCalibrated,false);
  assert.equal(live.benchWeightGrams,908.7);
  assert.equal(history[0].benchWeightGrams,908.7);
  assert.equal(shown.sensorHistory[0].weightSource,'demo');
  const cancelled=selectWeightDisplay(live,history,null);
  assert.equal(cancelled.sensorData,live);
  assert.equal(cancelled.sensorHistory,history);
  const newer={...live,benchWeightGrams:1200};
  assert.equal(selectWeightDisplay(newer,history,null).sensorData.benchWeightGrams,1200);
});
