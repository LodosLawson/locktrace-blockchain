'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const read = file => fs.readFileSync(path.join(__dirname, '..', file), 'utf8');

function deferred() {
  let resolve;
  const promise = new Promise(done => { resolve = done; });
  return {promise, resolve};
}

function client() {
  const display = {};
  const store = new Map();
  const sandbox = vm.createContext({
    window: {}, AbortController, setTimeout, clearTimeout, URL, URLSearchParams,
    document: {
      readyState: 'loading', addEventListener() {}, getElementById: () => null,
      querySelectorAll: selector => selector === '[data-active-balance]' ? [display] : []
    },
    localStorage: {
      getItem: key => store.get(key), setItem: (key, value) => store.set(key, value),
      removeItem: key => store.delete(key)
    }
  });
  for (const name of ['api', 'pages-core', 'pages-profile', 'pages-pro', 'app']) {
    vm.runInContext(read('uiv2/js/' + name + '.js'), sandbox, { filename: name + '.js' });
  }
  return { v: sandbox.window.LTv2, display, sandbox, store };
}

test('balance distinguishes zero, unavailable, hidden and full atomic precision', async () => {
  const {v, display} = client();
  const address = v.CANONICAL_BRIDGE.BRIDGE_VAULT;
  v.state.wallet = { address };
  for (const [balance, balance_units, expected] of [
    [0, '0', '0 BCT'], [1e-8, '1', '0.00000001 BCT'],
    [1e12, '100000000000000000001', '1,000,000,000,000.00000001 BCT'],
    [null, null, '— BCT']
  ]) {
    v.apiGet = async () => ({data: {address, balance, balance_units}});
    await v.refreshBalance(true);
    assert.equal(display.textContent, expected);
  }
  v.state.hideBalance = true;
  v.syncBalance();
  assert.equal(display.textContent, '•••••• BCT');
});

test('switching wallet ignores late replies and removal clears the balance', async () => {
  const {v, display} = client();
  const [a,b] = Object.values(v.CANONICAL_BRIDGE);
  v.state.wallets = [{address:a}, {address:b}];
  const pending = deferred();
  v.apiGet = async url => url.endsWith(a) ? pending.promise : {data:{address:b, balance:0}};
  const first = v.setActiveWallet(a);
  await v.setActiveWallet(b);
  pending.resolve({data:{address:a, balance:1, is_burned:true}});
  await first;
  assert.equal(display.textContent, '0 BCT');
  assert.equal(v.state.wallet.is_burned, false);
  v.removeWallet(a);
  v.removeWallet(b);
  assert.equal(display.textContent, '— BCT');
});

test('sender fee, maximum and vault exemption agree in atomic units', () => {
  const {v} = client();
  assert.equal(v.transferQuote(100, '').total, 101);
  for (const balance of [3.03, 10, 100, 9999.12345678, 1234567.89]) {
    const max = v.transferMax(balance, '');
    assert.ok(v.transferQuote(max, '').total <= balance);
    assert.ok(v.transferQuote(max + 1e-8, '').total > balance);
  }
  assert.equal(v.transferMax(100000000, ''), 10000000);
  assert.equal(v.transferMax(50, v.CANONICAL_BRIDGE.BRIDGE_VAULT), 50);
});

test('failed and malformed responses cannot masquerade as success or poison cache', async () => {
  const {v, sandbox} = client();
  let count = 0;
  sandbox.fetch = async () => {
    count++;
    return Response.json({success:false, message:'Unavailable'}, {status:503});
  };
  for (let i=0; i<2; ++i) await assert.rejects(v.apiGet('/api/v1/health'), /Unavailable/);
  assert.equal(count, 2);
  sandbox.fetch = async () => new Response('');
  await assert.rejects(v.apiPost('/api/v1/transaction', {}), /Invalid server response/);
});

test('a late forced fetch cannot replace a newer response', async () => {
  const {v, sandbox} = client();
  const pending = deferred();
  let count = 0;
  sandbox.fetch = async () => ++count === 1 ? pending.promise : Response.json({success:true, data:2});
  const url = '/api/v1/stats';
  const old = v.apiGet(url);
  await v.apiGet(url, {force:true});
  pending.resolve(Response.json({success:true, data:1}));
  await old;
  assert.equal((await v.apiGet(url)).data, 2);
  assert.equal(count, 2);
});

test('encryption and storage failures do not activate a wallet', async () => {
  const {v, sandbox, store} = client();
  const address = v.CANONICAL_BRIDGE.BRIDGE_VAULT;
  v.encryptDeviceEnvelopeV4 = async () => '';
  await assert.rejects(v.saveWallet({address, mnemonic:'test'}), /encryption failed/);
  assert.equal(store.size, 0);
  sandbox.localStorage.setItem = () => { throw new Error('Storage unavailable'); };
  await assert.rejects(v.saveWallet({address}), /storage/);
  assert.equal(v.state.wallet, null);
});

test('UI v2 precaches versioned scripts and styles and preserves the Classic cache', async () => {
  const listeners = {}, deleted = [];
  const active = read('uiv2/sw.js').match(/locktrace-uiv2-shell-v\d+/)[0];
  const classic = read('frontend/sw.js').match(/locktrace-pwa-v\d+/)[0];
  let assets;
  const sandbox = {
    self: { addEventListener: (key,fn) => {listeners[key]=fn;}, skipWaiting(){}, clients:{claim(){}} },
    caches: {
      keys: async () => [classic, 'locktrace-uiv2-shell-v1', active],
      delete: async key => deleted.push(key), open:async () => ({addAll: urls => {assets=urls;}})
    }
  };
  vm.runInNewContext(read('uiv2/sw.js'), sandbox);
  for (const type of ['install','activate']) {
    await new Promise((resolve,reject) => listeners[type]({waitUntil: promise => promise.then(resolve,reject)}));
  }
  assert.deepEqual(deleted, ['locktrace-uiv2-shell-v1']);
  const html = read('uiv2/index.html');
  for (const [,url] of html.matchAll(/(?:src|href)="(\/uiv2\/(?:js|css)\/[^"]+)"/g)) assert.ok(assets.includes(url), url);
  assert.match(html, /maximum-scale=1.0, user-scalable=no/);
});
