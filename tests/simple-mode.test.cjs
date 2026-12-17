'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const path = require('node:path');
const src = fs.readFileSync(path.join(__dirname, '../frontend/simple-mode/simple-mode.js'), 'utf8');
const sandbox = vm.createContext({navigator: {onLine: true}, window: {}});
function load(name, next) {
  const start = src.indexOf('  function ' + name + '(');
  const end = src.indexOf('  function ' + next + '(', start);
  assert.ok(start >= 0 && end > start);
  vm.runInContext(src.slice(start, end), sandbox);
}
load('simpleBct', 'simpleBalanceLabel');
load('simpleActivity', 'renderScreenWalletHome');
load('simpleTransferQuote', 'updateSimpleSendPreview');
const account = {address: 'BCT9cd50f71714243788fdfc8ad016ad73bed4a5860', balance: 79.381};
const to = 'BCT2d95e757de76d7583061bf781f31662d190995c4';

test('Simple transfer preserves the amount and shows the sender fee separately', () => {
  const q = sandbox.simpleTransferQuote('3,00', to, account);
  assert.equal(q.ready, true);
  assert.equal(q.amount, 3);
  assert.equal(q.total, 3.03);
  assert.equal(q.fee, 0.03);
  assert.equal(sandbox.simpleBct(0.00000001), '0.00000001');
});

test('Simple transfer never strips a minus sign or silently truncates precision', () => {
  for (const raw of ['-3', '3a', '3..5', '3.000000009', '2.99', '79.381', '']) {
    assert.equal(sandbox.simpleTransferQuote(raw, to, account).ready, false);
  }
  assert.equal(sandbox.simpleTransferQuote('3', account.address, account).ready, false);
  assert.equal(sandbox.simpleTransferQuote('3', '', account).ready, false);
  sandbox.navigator.onLine = false;
  try { assert.equal(sandbox.simpleTransferQuote('3', to, account).ready, false); }
  finally { sandbox.navigator.onLine = true; }
});

test('Simple history uses net ledger amounts including room rebates', () => {
  const row = sandbox.simpleActivity({sender: account.address, tx_type:'room_reply',
    amount:0.05, balance_delta_units:'-4000000'}, account.address);
  assert.equal(row.amount, 0.04);
  assert.equal(row.incoming, false);
  assert.equal(sandbox.simpleActivity({sender: to, tx_type:'room_topic',
    balance_delta_units:'7500000'}, account.address).amount, 0.075);
});
