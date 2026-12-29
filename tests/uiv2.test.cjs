'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const read = file => fs.readFileSync(path.join(__dirname, '..', file), 'utf8');

function deferred() {
  let resolve, reject;
  const promise = new Promise((done, fail) => { resolve = done; reject = fail; });
  return {promise, resolve, reject};
}

function client(store = new Map()) {
  const display = {};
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

test('only a verified historical ledger discrepancy permits degraded MainNet writes', async () => {
  const {v} = client();
  const data = {chain_valid:true, network:'mainnet', status:'degraded', solvency_ok:false};
  v.apiGet = async () => ({data});
  await assert.rejects(v.requireLiveChain(), /Read-only/);
  data.historical_solvency_only = true;
  await v.requireLiveChain();
  data.chain_valid = false;
  await assert.rejects(v.requireLiveChain(), /Read-only/);
  data.chain_valid = true;
  data.network = 'unknown';
  await assert.rejects(v.requireLiveChain(), /Read-only/);
});

test('historical-only badge preserves the version without hiding other failures', () => {
  const {v,sandbox} = client();
  const elements = {};
  sandbox.document.getElementById = id => elements[id] ||= {classList:{toggle(name,on){ this[name]=on; }}};
  sandbox.window.isSecureContext = true;
  v.state.netOnline = true;
  const h = v.state.health = {version:'2.37.0', network:'mainnet', status:'degraded', chain_valid:true,
    historical_solvency_only:true,solvency_ok:false,frontend_verified:true,uiv2_verified:true};
  const check = (label,verified) => {
    v.syncNetworkBadge();
    for (const mode of ['mobile','desktop']) {
      assert.equal(elements['v2-'+mode+'-ver-text'].textContent,label);
      assert.equal(elements['v2-'+mode+'-sec-btn'].classList.verified,verified);
    }
  };
  check('v2.37.0',true);
  assert.match(elements['v2-mobile-sec-btn'].title,/Historical/);
  for (const key of ['frontend_verified','uiv2_verified']) {
    h[key]=false; check('v2.37.0',false); h[key]=true;
  }
  h.chain_valid=false; check('Degraded',false); h.chain_valid=true;
  h.network='other'; check('Degraded',false); h.network='mainnet';
  delete h.historical_solvency_only;
  check('Degraded',false);
  h.status='healthy'; h.solvency_ok=true;
  check('v2.37.0',true);
  v.state.netOnline=false; check('v2.37.0',false);
});

test('activity shows royalty shares and preserves zero and net transfer amounts', () => {
  const {v} = client();
  const row = {tx_type:'space_follow', amount:1, sender:'a', extra_data:{target:'b', creator_cut:0.5}};
  assert.equal(v.activity(row, 'b').value,0.5);
  assert.equal(v.activity({...row,royalty_amount:0},'b').value,0);
  assert.equal(v.activity(row,'a').out,true);
  assert.equal(v.activity({...row,is_author_royalty:true,royalty_amount:0.12},'c').value,0.12);
  const t = {tx_type:'transfer',amount:20,fee:0.2,sender:'a',receiver:'b'};
  assert.equal(v.activity(t,'b').value,19.8);
  assert.equal(v.activity({...t,extra_data:{fee_mode:'sender_pays'}},'b').value,20);
});

test('PIN changes verify encrypted secrets, reject incorrect PINs and survive reload', async () => {
  const {v,sandbox,store} = client();
  Object.assign(sandbox,{TextEncoder,TextDecoder,Uint8Array});
  sandbox.window.crypto = require('node:crypto').webcrypto;
  sandbox.window.ethers = require('../frontend/vendor/ethers.umd.min.js');
  const bytes = sandbox.window.crypto.getRandomValues(new Uint8Array(32));
  const wallet = v.deriveWalletFromPrivateKey(Buffer.from(bytes).toString('hex'));
  const aes = await sandbox.window.crypto.subtle.generateKey({name:'AES-GCM',length:256},false,['encrypt','decrypt']);
  v.getOrCreateDeviceKey = async () => aes;
  v.refreshBalance = async () => null;
  await v.saveWallet(wallet,true);
  const pin = Buffer.from(bytes.slice(0,8)).toString('hex');
  await v.changeProtection(v.state.wallet,'',pin);
  const saved = store.get('locktrace_uiv2_wallets_v1');
  assert.ok(!saved.includes(wallet.private_key) && !saved.includes(pin));
  v.loadWallets();
  assert.equal(v.protectionLabel(v.state.wallet),'PIN vault');
  await assert.rejects(v.changeProtection(v.state.wallet,'incorrect',''));
  assert.ok(store.get('locktrace_uiv2_wallets_v1') === saved);
  await v.changeProtection(v.state.wallet,pin,'');
  v.loadWallets();
  assert.ok((await v.resolvePrivateKey(v.state.wallet)) === wallet.private_key);
});

test('both interfaces use the same held order terms and exclude non-resumable orders', () => {
  const extract = path => read(path).match(/function heldOrderTerms[\s\S]*?\n    }/)[0].replaceAll('\r','');
  assert.match(read('uiv2/js/pages-pro.js'), /V2\.signAction\(canonical, true\);\s*const r = await V2\.apiPost\('\/api\/v1\/bridge\/resume-held'/);
  const source = extract('frontend/index.html');
  assert.equal(source,extract('uiv2/js/pages-pro.js'));
  const terms = vm.runInNewContext('(' + source + ')');
  const order = {status:'HELD',direction:'L1_TO_EVM',bridge_id:'id',tx_hash_l1:'hash',amount_bct:25,
    bct_address:'owner',evm_address:'0x'+'ab'.repeat(20),chain:'base',can_resume:true};
  assert.equal(terms(order,'owner').canonical, 'BRIDGE_ORDER:L1_TO_EVM:owner:' + order.evm_address + ':25.00000000:base');
  for (const change of [{can_resume:false},{status:'LOCKED'},{tx_hash_l1:''},{tx_hash_evm:'sent'},{bct_address:'other'}])
    assert.equal(terms({...order,...change},'owner'),null);
});

test('writes fail closed offline and on invalid chains, even after a healthy check', async () => {
  const {v, sandbox} = client();
  let requests = 0;
  sandbox.window.navigator = {onLine: false};
  sandbox.fetch = async (_, options) => {
    assert.equal(options.method, 'GET');
    requests++;
    return Response.json({data:{status:'healthy', chain_valid:requests === 1, solvency_ok:true}});
  };
  await assert.rejects(v.apiPost('/api/v1/transaction', {}), /Read-only/);
  assert.equal(requests, 0);
  v.state.wallet = {address: 'locked'};
  v.resolvePrivateKey = () => assert.fail('Unexpected key request while offline');
  await assert.rejects(v.signAction(''), /Read-only/);
  sandbox.window.navigator.onLine = true;
  await v.requireLiveChain();
  await assert.rejects(v.apiPost('/api/v1/transaction', {}), /Read-only/);
  assert.equal(requests, 2);
});

function reelFixture(v) {
  const events = {};
  const viewport = {addEventListener: (name, fn) => {events[name] = fn;}};
  const classes = new Set();
  const button = {
    classList: classes, disabled: false, isConnected: true,
    setAttribute() {}, querySelector: () => null
  };
  classes.contains = classes.has;
  const stage = {
    dataset: {reelDbl: 'post-id'}, isConnected: true,
    closest: () => ({querySelector: () => button}), querySelector: () => null
  };
  v.bindReelLikes(viewport);
  const point = (time, x, targetStage = stage) => ({
    pointerId: 1, pointerType: 'touch', button: 0, isPrimary: true,
    timeStamp: time, clientX: x, clientY: 40,
    target: {closest: s => s === '[data-reel-dbl]' ? targetStage : null}
  });
  const tap = (time, x = 20, target = stage) => {
    events.pointerdown(point(time,x,target));
    return events.pointerup(point(time+40,x,target));
  };
  return {events, tap, point, button, stage};
}

test('double tap defaults on, persists off and does not disable the heart', async () => {
  const {v, store} = client();
  assert.equal(v.doubleTapLike, true);
  assert.equal(v.setDoubleTapLike(false), true);
  const next = client(store).v;
  assert.equal(next.doubleTapLike, false);
  const {tap, button} = reelFixture(next);
  let likes = 0;
  next.likePost = async () => { ++likes; };
  await tap(0); await tap(160);
  assert.equal(likes, 0);
  next.setDoubleTapLike(true);
  assert.equal(client(store).v.doubleTapLike, true);
  await tap(400); await tap(560);
  assert.equal(likes, 1);
  assert.equal(button.disabled, false);
});

test('swipes, scrolls, multi-touch and unrelated taps never submit likes', async () => {
  const {v} = client();
  const {events, tap, point, stage} = reelFixture(v);
  v.likePost = async () => assert.fail('Unexpected like');
  await tap(0); await tap(400); await tap(525, 140);
  events.scroll(); await tap(600);
  events.pointerdown(point(670,20)); events.pointermove(point(690,90));
  await events.pointerup(point(705,20));
  await tap(800); events.pointercancel(); await tap(900);
  await tap(1000,20,{...stage});
  events.pointerdown({...point(1100,20), isPrimary:false});
  await events.pointerup(point(1140,20));
});

test('manual and gesture likes share one pending request and isolate wallet state', async () => {
  const {v} = client();
  const {tap, button, stage} = reelFixture(v);
  const [a,b] = Object.values(v.CANONICAL_BRIDGE);
  v.state.wallet = {address:a};
  let sent = 0, refreshed = 0;
  const pending = deferred();
  v.toast = () => {};
  v.signAction = async () => ({});
  v.apiPost = async () => {sent++; return pending.promise;};
  v.refreshBalance = () => {refreshed++;};
  await tap(0);
  const like = tap(150);
  const pid = stage.dataset.reelDbl;
  assert.equal(await v.likePost(button, pid), false);
  pending.resolve({data:{post_id:pid,status:'mempool_batched'}});
  await like;
  assert.equal(sent,1);
  assert.equal(refreshed,1);
  assert.ok(v.state.likedIds.has('post:' + pid));
  v.state.wallet = {address:b};
  assert.ok(!v.state.likedIds.has('post:' + pid));
  v.state.wallet = {address:a};
  assert.equal(await v.likePost(button, pid), false);
  assert.equal(sent,1);
});

test('disabled gesture leaves manual likes usable and failed likes retryable', async () => {
  const {v} = client();
  v.setDoubleTapLike(false);
  v.state.wallet = {address:v.CANONICAL_BRIDGE.BRIDGE_VAULT};
  const {button, stage} = reelFixture(v);
  const pid = stage.dataset.reelDbl;
  v.toast = () => {};
  v.refreshBalance = () => {};
  v.signAction = async () => {throw new Error('Cancelled');};
  assert.equal(await v.likePost(button, pid), false);
  assert.equal(button.disabled,false);
  assert.equal(v.state.likedIds.size,0);
  v.signAction = async () => ({});
  v.apiPost = async () => ({data:{post_id:pid,status:'confirmed'}});
  assert.equal(await v.likePost(button, pid), true);
});

test('profile uses recent posts, total count and the primary handle from the API', () => {
  const {v} = client();
  const recent = [{id:'first'}];
  const profile = v.profileFields({recent_posts:recent, social_stats:{total_posts:21}, primary_handle:'handle'});
  assert.equal(profile.posts, recent);
  assert.equal(profile.totalPosts, 21);
  assert.equal(profile.primary_bns, 'handle');
  assert.equal(v.profileFields({posts:recent}).totalPosts, 1);
});

test('transfer lists show both directions for the active address and distinguish errors', () => {
  const {v} = client();
  const [a,b] = Object.values(v.CANONICAL_BRIDGE);
  const incoming = {to_address:a, from_address:b};
  const outgoing = {from_address:a, to_address:b};
  const data = {address:a, incoming:[incoming], outgoing:[outgoing]};
  const rows = v.pendingTransfers({data}, a);
  assert.equal(rows.length, 2);
  assert.equal(rows[0], incoming);
  assert.equal(rows[1], outgoing);
  assert.equal(v.pendingTransfers({data},b), null);
  assert.equal(v.pendingTransfers(null,a), null);
  assert.equal(v.pendingTransfers({address:a,incoming:[],outgoing:[]},a).length,0);
});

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

test('daily observations remain separate from spendable funds and other accounts', async () => {
  const {v,store} = client();
  const address = v.CANONICAL_BRIDGE.BRIDGE_VAULT;
  v.state.wallet = {address};
  v.apiGet = async () => ({data:{address,balance:0,balance_units:'0'}});
  await v.refreshBalance(true);
  await v.refreshBalance(true);
  assert.equal(v.balanceSamples(address).length,1);
  v.apiGet = async () => { throw new Error('Offline'); };
  await v.refreshBalance(true);
  assert.equal(v.state.balanceUnits,null);
  assert.equal(v.formatSample(v.balanceSamples(address)[0].units),'0 BCT');
  assert.equal(v.balanceSamples(v.CANONICAL_BRIDGE.WBCT_CONTRACT).length,0);
  v.getApiBase = () => 'custom';
  assert.equal(v.balanceSamples(address).length,0);
  v.getApiBase = () => '';
  v.removeWallet(address);
  assert.equal(store.has('v2.samples.' + address),false);
});

test('mentions respect full handles and exclude email and prefix matches', () => {
  const {v} = client();
  const names = ['locktrace.bct'];
  assert.equal(v.matchesMention('(@LockTrace.bct).',names),true);
  assert.equal(v.matchesMention('mail@locktrace.bct @locktrace.bct.extra',names),false);
  assert.equal(v.matchesMention('@locktrace.bct2',names),false);
});

test('link previews only link to explicit HTTPS destinations without credentials', () => {
  const {v} = client();
  assert.match(v.postPreview('https://locktrace.space/uiv2/'),/noopener noreferrer/);
  assert.equal(v.postPreview('https://user@locktrace.space/'),'');
  assert.equal(v.postPreview('javascript:alert(1)'),'');
  assert.equal(v.postPreview('http://locktrace.space/'),'');
});

test('Base recovery filters by contract, sender, event, exact units and recipient', () => {
  const {v} = client();
  const address = v.CANONICAL_BRIDGE.WBCT_CONTRACT;
  const destination = v.CANONICAL_BRIDGE.BRIDGE_VAULT;
  const log = {address,topics:['event','sender'],transactionHash:'0x'+'ab'.repeat(32)};
  const find = (logs,units=1n,to=destination) => v.findBurnHashes(logs,'sender','event',1n,destination,{decode:()=>[units,to]});
  assert.equal(find([log,log]).length,1);
  assert.equal(find([log],2n).length,0);
  assert.equal(find([log],1n,address).length,0);
  assert.equal(find([{...log,removed:true},{...log,address:''},{...log,topics:['event','other']}]).length,0);
  assert.equal(find([log,{...log,transactionHash:'0x'+'cd'.repeat(32)}]).length,2);
  const digest = require('node:crypto').createHash('sha384').update(fs.readFileSync(path.join(__dirname,'../frontend/vendor/metamask-sdk.js'))).digest('base64');
  assert.ok(read('uiv2/js/pages-pro.js').includes('sha384-'+digest));
});

test('silent push and vibration choices are honored independently', async () => {
  const listeners = {};
  let options;
  for (const prefs of [{quiet:true,vibrate:true},{quiet:false,vibrate:false},{}]) {
    const self = {addEventListener:(key,fn)=>{listeners[key]=fn;},registration:{showNotification:(_,opts)=>{options=opts;}}};
    vm.runInNewContext(read('uiv2/sw.js'),{self,caches:{open:async()=>({match:async()=>({json:async()=>prefs})})}});
    await new Promise((resolve,reject)=>listeners.push({waitUntil:p=>p.then(resolve,reject)}));
    assert.equal(options.silent,prefs.quiet || undefined);
    assert.equal(options.vibrate?.length,prefs.vibrate === false ? 0 : undefined);
  }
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
  assert.match(html, /viewport-fit=cover, interactive-widget=overlays-content/);
  assert.doesNotMatch(html, /user-scalable=no/);
});

test('net movement uses signed ledger units including partial room rebates', () => {
  const {v} = client();
  const reply = {tx_type:'room_reply', balance_delta_units:'-4000000'};
  assert.equal(v.activityUnits(reply, {}), -4000000);
  assert.equal(v.activityUnits({tx_type:'room_reply'}, {}), null);
  assert.equal(v.activityUnits({tx_type:'transfer',extra_data:{fee_mode:'sender_pays'}},
    {out:true, value:3, fee:0.03}), -303000000);
});

function mobileRouter() {
  const {v, sandbox} = client();
  sandbox.document.body = {classList:{contains:()=>false, toggle:()=>false, add(){}, remove(){}}};
  sandbox.window.location = {hash:''};
  sandbox.window.history = {replaceState(_state, _title, hash) { sandbox.window.location.hash = hash; }};
  return {v, location:sandbox.window.location};
}

test('Room and topic routes preserve parent history and clear it at root', async () => {
  const {v, location} = mobileRouter();
  await v.navigate('rooms');
  await v.navigate('rooms', {roomId:'RM-44E8F6CC'});
  await v.navigate('rooms', {roomId:'RM-44E8F6CC', topicId:'top_68eb6159a1a4'});
  assert.equal(location.hash, '#rooms/RM-44E8F6CC/top_68eb6159a1a4');
  assert.equal(v.state.navHistory.length, 2);
  assert.equal(v.state.navHistory[0].opts.roomState, v.state.navHistory[1].opts.roomState);
  v.goBack();
  assert.equal(location.hash, '#rooms/RM-44E8F6CC');
  v.goBack();
  assert.equal(location.hash, '#rooms');
  await v.navigate('wallet');
  assert.equal(v.state.navHistory.length, 0);
});

test('Post details retain distinct back entries without duplicating a repeated link', async () => {
  const {v, location} = mobileRouter();
  await v.navigate('space');
  await v.navigate('post', {postId:'a'});
  await v.navigate('post', {postId:'b'});
  await v.navigate('post', {postId:'b'});
  assert.equal(v.state.navHistory.length, 2);
  v.goBack();
  assert.equal(location.hash, '#post/a');
  v.goBack();
  assert.equal(location.hash, '#space');
});

test('Payment QR only populates an explicit positive finite amount', () => {
  const {v} = client();
  const address = 'ltqa1474.bct';
  for (const raw of [address, 'locktrace:' + address, 'locktrace:' + address + '?amount=-1',
    'locktrace:' + address + '?amount=Infinity']) {
    assert.equal(v.readPaymentQr(raw).address, address);
    assert.equal(v.readPaymentQr(raw).amount, '');
  }
  assert.equal(v.readPaymentQr('locktrace:' + address + '?amount=3.01').amount, '3.01');
});

test('Activity filters use signed movement, UTC boundaries and search together', () => {
  const {v} = client();
  const day = Date.UTC(2026, 11, 17);
  const a = {tx_type:'space_royalty_transfer', balance_delta_units:'-50000000', timestamp:day/1000};
  const b = {tx_type:'room_topic', balance_delta_units:'7500000', timestamp:day/1000+86399};
  const rows = [a,b,{...b,timestamp:b.timestamp+1}];
  assert.deepEqual(v.filterActivity(rows,'','space','',day,day),[a,b]);
  assert.deepEqual(v.filterActivity(rows,'','in','',day,day),[b]);
  assert.deepEqual(v.filterActivity(rows,'','out',' Rights ',day,day),[a]);
  assert.deepEqual(v.filterActivity(rows,'','all','',day+86400000,day),[]);
});

test('Analytics splits sender fees once and includes confirmed non-transfer changes', () => {
  const {v} = client();
  const address = 'BCT9cd50f71714243788fdfc8ad016ad73bed4a5860';
  const base = {status:'confirmed',sender:address,timestamp:Date.UTC(2026,11,17)/1000};
  const rows = [
    {...base,tx_type:'room_create',balance_delta_units:'-1000000000'},
    {...base,tx_type:'transfer',fee:0.03,fee_mode:'sender_pays',balance_delta_units:'-303000000'},
    {...base,tx_type:'room_upvote',status:'pending',balance_delta_units:'-1000000'}
  ];
  const result = v.summarizeActivity(rows,address);
  assert.equal(result.confirmed,2);
  assert.equal(result.totals.get('Sender fees'),-3000000);
  assert.equal(result.totals.get('Transfers out'),-300000000);
  assert.equal(result.totals.get('Rooms out'),-1000000000);
  assert.equal([...result.totals.values()].reduce((a,b)=>a+b), result.netByDay.get('2026-12-17'));
  assert.equal(v.summarizeActivity([{...base,tx_type:'room_create'}],address).incomplete,true);
});

test('Compact wallet filters keep an accessible name even when only their icon is visible', () => {
  const {v} = client();
  const choices = v.activityChoices();
  assert.equal(choices.match(/aria-pressed="true"/g).length, 1);
  for (const label of ['All', 'Received', 'Sent', 'Space']) {
    assert.ok(choices.includes('aria-label="' + label + '"'));
    assert.ok(choices.includes('class="v2-ip-lbl">' + label + '</span>'));
  }
});

test('Explorer accepts early tab changes and ignores late failures from previous tabs', async () => {
  const {v, sandbox} = client();
  const blocks = deferred(), transactions = deferred(), network = deferred();
  v.refreshNetwork = () => network.promise;
  v.apiGet = path => path.includes('/blocks/') ? blocks.promise : transactions.promise;
  const nodes = new Map();
  const element = () => ({
    addEventListener(type, handler) { this[type] = handler; },
    after() {}, replaceChildren() {}, classList:{toggle() {}},
    setAttribute(name, value) { this[name] = value; }
  });
  const button = {...element(), getAttribute: () => 'txs'};
  button.parentElement = {querySelectorAll: () => [button]};
  sandbox.document.createElement = element;
  const view = {
    isConnected: true, querySelectorAll: () => [button],
    querySelector(key) {
      if (!nodes.has(key)) nodes.set(key, element());
      return nodes.get(key);
    }
  };
  const rendered = v.pages.explorer(view);
  button.click();
  assert.equal(button['aria-pressed'], 'true');
  assert.equal(view.querySelector('#v2-ex-list-title').textContent, 'Latest Transactions');
  transactions.reject(new Error('Offline'));
  await Promise.resolve();
  blocks.reject(new Error('Offline'));
  network.resolve();
  await rendered;
  assert.match(view.querySelector('#v2-ex-list').innerHTML, /Unable to load transactions/);
});

test('Compact balances round atomic units without changing the amount or revealing hidden balances', () => {
  const {v} = client();
  assert.equal(v.compactBalance('300000000'), '3.00 BCT');
  assert.equal(v.compactBalance('2388773847'), '23.89 BCT');
  assert.equal(v.compactBalance('999500000'), '10.00 BCT');
  assert.equal(v.compactBalance('1'), '<0.01 BCT');
  assert.equal(v.compactBalance('0'), '0.00 BCT');
  assert.equal(v.compactBalance(null, null), '— BCT');
  assert.equal(v.compactBalance('90071992547499499999'), '900,719,925,474.99 BCT');
  Object.assign(v.state,{balanceUnits:'2388773847',balance:23.88773847,hideBalance:false});
  assert.match(v.balanceDisplay(), /23\.89 BCT/);
  assert.equal(v.balanceText(), '23.88773847 BCT');
  v.state.hideBalance = true;
  assert.doesNotMatch(v.balanceDisplay(), /23\.8/);
  assert.match(v.balanceDisplay(), /•••••• BCT/);
});

test('UTC filters include the selected final minute, even across a day boundary', () => {
  const {v} = client();
  const {from,until,invalid} = v.utcRange('2026-12-16','2026-12-17','23:59','00:00');
  assert.equal(invalid,false);
  assert.equal(from,Date.UTC(2026,11,16,23,59));
  assert.equal(until,Date.UTC(2026,11,17,0,1));
  const rows = [from - 1,from,until - 1,until].map(ms => ({timestamp:ms/1000}));
  assert.deepEqual(v.filterActivity(rows,'','all','',from,undefined,until),rows.slice(1,3));
  assert.equal(v.utcRange('2026-12-17','2026-12-17','09:01','09:00').invalid,true);
  assert.equal(v.utcRange('2026-12-17','2026-12-17','09:00','09:00').invalid,false);
  assert.equal(v.utcRange('','2026-12-17').until,Date.UTC(2026,11,18));
  assert.equal(v.utcRange('','').invalid,false);
});

test('Post history separates author and holder, orders events and preserves anonymity', () => {
  const {v} = client();
  const post = {original_author:'BCT9cd50f71714243788fdfc8ad016ad73bed4a5860',
    author:'BCT2d95e757de76d7583061bf781f31662d190995c4', author_bns:'ltqa1474.bct',
    timestamp:1, comments:[{timestamp:3, is_anonymous:true, commenter:'redacted'}]};
  post.royalty_transfers = [{timestamp:2,from_address:post.original_author,to_address:post.author}];
  const html = v.postTimeline(post);
  assert.ok(html.indexOf('Comment') < html.indexOf('Rights transferred'));
  assert.ok(html.indexOf('Rights transferred') < html.indexOf('Published'));
  assert.ok(html.split('Published')[1].includes(post.original_author));
  assert.ok(!html.split('Published')[1].includes(post.author_bns));
  assert.ok(!html.includes('redacted'));
  assert.ok(!v.postTimeline({...post,is_anonymous:true}).includes(post.original_author));
});

test('Release history keeps dated, ordered milestones and both current shell builds', () => {
  const source = read('frontend/vendor/locktrace-notes.js');
  const rows = source.split(/\r?\n/).filter(line => line.startsWith('    ["20')).map(line => JSON.parse(line.trim().slice(0,-1)));
  assert.ok(rows.length >= 194);
  assert.equal(rows.at(-1)[2], '1.0.0');
  for (const [i,[date,revision,release,classic,ui,...changes]] of rows.entries()) {
    assert.equal(new Date(date).toISOString().slice(0,10),date);
    if (i) assert.ok(date <= rows[i-1][0]);
    assert.ok(release || classic || ui);
    assert.ok(changes.length && changes.every(line => /^(New|Update|Fix|Security) .+/.test(line)));
    if (revision) assert.match(revision,/^[0-9a-f]{7,40}$/);
  }
  for (const field of [2,3,4]) {
    const versions = rows.map(r => r[field]).filter(Boolean);
    assert.equal(new Set(versions).size,versions.length);
  }
  assert.equal(rows.find(r => r[2])[2],read('config.py').match(/PROTOCOL_VERSION = "([\d.]+)"/)[1]);
  assert.equal(rows.find(r => r[3])[3],read('frontend/sw.js').match(/locktrace-pwa-v(\d+)/)[1]);
  assert.equal(rows.find(r => r[4])[4],read('uiv2/sw.js').match(/locktrace-uiv2-shell-v(\d+)/)[1]);
});

test('Classic and UI v2 pin and cache the same release history without inline handlers', () => {
  for (const app of ['frontend','templates','uiv2']) {
    const page = read(app+'/index.html');
    assert.match(page,/data-release-notes aria-haspopup="dialog"/);
    for (const ext of ['css','js']) {
      const file = 'vendor/locktrace-notes.' + ext;
      const hash = require('node:crypto').createHash('sha256').update(read('frontend/'+file)).digest('base64');
      const url = page.match(new RegExp('/vendor/locktrace-notes[.]'+ext+'[?]v=[0-9]+'))[0];
      assert.ok(page.includes(url+'" integrity="sha256-'+hash+'"'));
      assert.ok(read(app+'/sw.js').includes("'"+url+"'"));
      assert.ok(read('core/uiv2_integrity.py').includes('frontend/'+file));
    }
  }
  assert.doesNotMatch(read('frontend/vendor/locktrace-notes.js'),/\bon(?:click|load|error|submit)\s*=/i);
});

test('handle listing signs the consensus payload with the exact submitted price', async () => {
  const {v,sandbox} = client();
  const owner = 'BCT' + 'a'.repeat(40);
  for (const [typed,price] of [['25',25],['0',0],['12.34567',12.3457]]) {
    const elements = {'v2-list-price':{value:typed}, 'v2-list-submit':{}};
    let submit, signed, sent;
    elements['v2-bns-list-form'] = {addEventListener:(name,fn) => { submit = fn; }};
    sandbox.document.getElementById = id => elements[id] || null;
    v.state.wallet = {address:owner};
    v.openModal = v.closeModal = v.toast = () => {};
    v.signAction = async payload => { signed = payload; return {signed_payload:payload}; };
    v.apiPost = async (url,body) => { sent = {url,...body}; return {success:true}; };
    const source = read('uiv2/js/pages-pro.js');
    const start = source.indexOf('const openListModal = (name) => {');
    const end = source.indexOf('const openTransferModal', start);
    assert.ok(start > 0 && end > start);
    const open = vm.runInContext('(V2,loadMine) => {' + source.slice(start,end) + 'return openListModal; }',sandbox)(v,() => {});
    open('alice');
    await submit({preventDefault() {}});
    assert.equal(signed,`BNS_SET_PRICE:alice.bct:${owner}:${price}`);
    assert.equal(sent.url,'/api/v1/bns/market/list');
    assert.equal(sent.price,price);
    assert.equal(sent.signed_payload,signed);
  }
});

test('the browser verifies every file of the signed release, blocks cross-origin scripts and checks version', async () => {
  const source = read('uiv2/js/pages-pro.js').replaceAll('\r','').match(/let checkedFiles = 0[\s\S]*?\n    }\n/)[0];
  const origin = 'https://locktrace.space';
  const tags = [...read('uiv2/index.html').matchAll(/<(script|link rel="stylesheet")[^>]*?(?:src|href)="(\/[^"]+)"/g)]
    .map(m => ({tagName: m[1].startsWith('script') ? 'SCRIPT' : 'LINK', src: origin + m[2], href: origin + m[2]}));
  assert.ok(tags.length >= 11);
  const manifestObj = JSON.parse(read('uiv2/integrity.json'));
  const signed = Object.keys(manifestObj.files).length;
  const run = async ({change, scripts = [], styles = []} = {}) => {
    const allScripts = [...tags.filter(t => t.tagName === 'SCRIPT'), ...scripts];
    const allAssets = [...tags, ...scripts, ...styles];
    const sandbox = vm.createContext({
      URL, AbortSignal, location: {origin, href: origin + '/uiv2/'},
      document: {
        querySelectorAll: sel => sel === 'script[src]' ? allScripts : allAssets
      },
      fetch: async href => {
        const name = new URL(href, origin).pathname.slice(1);
        const text = read(name.startsWith('vendor/') ? 'frontend/' + name : name);
        return {ok: true, json: async () => JSON.parse(text), text: async () => name === change ? text + ' ' : text};
      },
      global: {ethers: require('../frontend/vendor/ethers.umd.min.js')},
      V2: {ensureEthers: async () => require('../frontend/vendor/ethers.umd.min.js')}
    });
    return vm.runInContext(source + '; computeClientDigest().then(digest => ({digest, checkedFiles, manifestVersion}))', sandbox);
  };
  const good = await run({styles: [{tagName: 'LINK', href: 'https://fonts.googleapis.com/css2?family=Geist'}]});
  assert.match(good.digest, /^[0-9a-f]{64}$/);
  assert.equal(good.checkedFiles, signed);
  assert.equal(good.manifestVersion, manifestObj.version);
  assert.equal((await run({change: 'uiv2/js/photos.js'})).digest, '');
  assert.equal((await run({scripts: [{tagName: 'SCRIPT', src: origin + '/uiv2/js/unsigned.js'}]})).digest, '');
  assert.equal((await run({scripts: [{tagName: 'SCRIPT', src: 'https://evil.example/inject.js'}]})).digest, '');
  assert.match(read('uiv2/js/pages-pro.js'), /manifestVersion === String\(h\.version\)\.replace\(\/\^v\/i, ''\)/);
});

test('safeColor blocks CSS injection and removeWallet prunes all legacy storage slots', () => {
  const store = new Map();
  const addr1 = 'BCT' + '1'.repeat(40);
  const addr2 = 'BCT' + '2'.repeat(40);
  store.set('locktrace_active_wallet_v2', JSON.stringify({address: addr1, label: 'One'}));
  store.set('locktrace_wallet_v1', JSON.stringify({address: addr1}));
  store.set('bct_wallet', JSON.stringify({address: addr1}));
  store.set('locktrace_saved_wallets_v1', JSON.stringify([{address: addr1}, {address: addr2}]));
  store.set('locktrace_wallets_vault_v1', JSON.stringify([{address: addr1}, {address: addr2}]));
  store.set('locktrace_uiv2_wallets_v1', JSON.stringify([{address: addr1}, {address: addr2}]));
  store.set('locktrace_uiv2_active_v1', addr1);

  const {v} = client(store);
  v.refreshBalance = async () => null;
  assert.equal(v.safeColor('#10B981'), '#10B981');
  assert.equal(v.safeColor(' #abc '), '#abc');
  assert.equal(v.safeColor('#10b981ff'), '#10b981ff');
  assert.equal(v.safeColor('#123456;background-image:url(https://evil.example)'), 'var(--v2-surface-high)');
  assert.equal(v.safeColor('rgb(0,0,0)', '#2a2a2c'), '#2a2a2c');
  assert.equal(v.safeColor(null, '#2a2a2c'), '#2a2a2c');

  v.loadWallets();
  assert.equal(v.state.wallets.length, 2);
  v.removeWallet(addr1);
  assert.equal(store.has('locktrace_active_wallet_v2'), false);
  assert.equal(store.has('locktrace_wallet_v1'), false);
  assert.equal(store.has('bct_wallet'), false);
  assert.deepEqual(JSON.parse(store.get('locktrace_saved_wallets_v1')), [{address: addr2}]);
  assert.deepEqual(JSON.parse(store.get('locktrace_wallets_vault_v1')), [{address: addr2}]);
  v.loadWallets();
  assert.deepEqual([...v.state.wallets.map(w => w.address)], [addr2]);
});

test('modal onClose callback, SPV escaping, Reels pagination map, report ownership gate and 80% royalty copy', () => {
  const {v, sandbox} = client();
  const els = {
    'v2-modal-backdrop': {hidden: true, querySelector: () => ({scrollTop: 0})},
    'v2-modal-title': {textContent: ''},
    'v2-modal-body': {innerHTML: ''},
    'v2-modal-close': {focus() {}}
  };
  sandbox.document.getElementById = id => els[id] || null;
  sandbox.document.documentElement = {classList: {add() {}, remove() {}}};
  sandbox.document.body = {classList: {add() {}, remove() {}}};

  let cleaned = 0;
  v.openModal('New post', '<div>composer</div>', () => { cleaned += 1; });
  assert.equal(cleaned, 0);
  v.closeModal();
  assert.equal(cleaned, 1);
  v.openModal('First', '<div>1</div>', {onClose: () => { cleaned += 10; }});
  v.openModal('Second', '<div>2</div>');
  assert.equal(cleaned, 11);

  assert.match(read('uiv2/js/app.js'), /V2\.esc\(String\(md\.block_index \?\? ''\)\)/);
  assert.match(read('uiv2/js/pages-core.js'), /morePosts\.forEach\(\(p\) => \{\s*const k = String\(p\.id \|\| p\.post_id \|\| ''\);\s*if \(k\) reelItemsById\.set\(k, p\);/);
  assert.match(read('uiv2/js/pages-core.js'), /\$\{item\.media && !isRoyaltyOwner \? V2\.photos\.reportButton\(pid, 'v2-btn v2-btn-ghost sm'\) : ''\}/);
  assert.match(read('uiv2/js/photos.js'), /if \(locked \|\| !input\.disabled \|\| checking\) return;/);
  assert.match(read('uiv2/js/photos.js'), /await loadConfig\(true\);\s*if \(!host\.isConnected\) return;/);
  assert.doesNotMatch(read('uiv2/js/pages-profile.js'), /20% creator royalties/);
  assert.doesNotMatch(read('uiv2/js/pages-pro.js'), /\+0\.002 BCT|\+0\.004 BCT|Each like costs 0\.01 BCT/);
});
