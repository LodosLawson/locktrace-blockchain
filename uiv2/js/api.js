/* ==========================================================================
   LockTrace UI v2 — Live Network Client, Non-Custodial Security & Signing
   Supports: IndexedDB AES-256-GCM (v4), legacy v3/v2 envelopes,
   PBKDF2-600k PIN Vaults, and interactive key unlock fallback.
   ========================================================================== */

(function (global) {
  'use strict';

  const V2 = (global.LTv2 = global.LTv2 || {});

  V2.state = {
    page: 'wallet',
    stats: null,
    priceUsd: null,
    netOnline: false,
    netHeight: null,
    wallet: null,
    wallets: [],
    balance: null,
    balanceUnits: null,
    hideBalance: false,
    deferredInstallPrompt: null
  };

  /* ── In-Memory SWR Cache & Deduplication ── */
  const _cache = new Map();
  const _inflight = new Map();

  V2.clearCache = function clearCache(prefix = '') {
    if (!prefix) { _cache.clear(); _inflight.clear(); return; }
    for (const k of _cache.keys()) {
      if (k.startsWith(prefix)) _cache.delete(k);
    }
  };

  V2.getApiBase = function getApiBase() {
    try {
      const raw = localStorage.getItem('locktrace_rpc_settings_v1');
      if (raw) {
        const parsed = JSON.parse(raw);
        if (parsed && parsed.customEnabled && parsed.url && /^https?:\/\//i.test(parsed.url)) {
          return String(parsed.url).replace(/\/+$/, '');
        }
      }
    } catch (_e) { /* ignore */ }
    return '';
  };

  V2.normalizeAddr = function normalizeAddr(addr) {
    const s = String(addr || '').trim();
    if (/^bct[0-9a-f]{40}$/i.test(s)) return 'BCT' + s.slice(3).toLowerCase();
    return s;
  };

  V2.esc = function esc(val) {
    return String(val == null ? '' : val)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#39;');
  };

  V2.unwrapList = function unwrapList(res, key) {
    if (!res) return [];
    if (Array.isArray(res)) return res;
    if (res.data) {
      if (Array.isArray(res.data)) return res.data;
      if (key && Array.isArray(res.data[key])) return res.data[key];
    }
    if (key && Array.isArray(res[key])) return res[key];
    return [];
  };

  // Protocol vaults are shown by name: "BCT_HAZI…000000" is unreadable for people.
  const SYSTEM_ADDRESS_LABELS = [
    ['BCT_HAZINE_', 'Treasury'],
    ['BCT_TREASURY_', 'Treasury'],
    ['BCT_BRIDGE_VAULT_', 'Bridge Vault'],
    ['BCT_STAKE_VAULT_', 'Stake Vault'],
    ['BCT_BNS_ESCROW_', 'BNS Escrow'],
  ];
  V2.systemAddrLabel = function systemAddrLabel(addr) {
    const up = String(addr || '').trim().toUpperCase();
    const hit = SYSTEM_ADDRESS_LABELS.find(([prefix]) => up.startsWith(prefix));
    return hit ? hit[1] : '';
  };

  V2.shortAddr = function shortAddr(addr, left = 8, right = 6) {
    const s = String(addr || '').trim();
    if (!s) return '—';
    const sysLabel = V2.systemAddrLabel(s);
    if (sysLabel) return sysLabel;
    if (s.length <= left + right + 3) return s;
    return s.slice(0, left) + '…' + s.slice(-right);
  };

  V2.fmtNum = function fmtNum(n, maxFrac = 4) {
    const num = Number(n);
    if (!Number.isFinite(num)) return '0';
    return num.toLocaleString('en-US', { maximumFractionDigits: maxFrac });
  };

  V2.fmtBct = function fmtBct(n) {
    return n == null || !Number.isFinite(Number(n)) ? '— BCT' : V2.fmtNum(n, 8) + ' BCT';
  };

  V2.transferQuote = function transferQuote(amount, recipient) {
    const vault = String(recipient).trim().toUpperCase() === V2.CANONICAL_BRIDGE?.BRIDGE_VAULT;
    const fee = vault ? 0 : Math.max(0.001, Number((amount * 0.01).toFixed(8)));
    return { fee, total: Number((amount + fee).toFixed(8)), limit: vault ? 50 : 10000000 };
  };

  V2.transferMax = function transferMax(balance, recipient) {
    if (!Number.isFinite(balance) || balance <= 0) return 0;
    // Search in atomic units using the exact same rounding as the preview.
    let low = 0;
    let high = V2.transferQuote(0, recipient).limit * 1e8;
    while (low < high) {
      const mid = Math.ceil((low + high) / 2);
      if (V2.transferQuote(mid / 1e8, recipient).total <= balance) low = mid;
      else high = mid - 1;
    }
    return low / 1e8;
  };

  // Observations are for display only. Never substitute them for spendable funds.
  V2.mountArchive = function mountArchive(anchor, wallet, kind) {
    if (!wallet || !anchor) return;
    const balances = kind === 'balances';
    const panel = document.createElement('details');
    panel.className = 'v2-details';
    if (balances) panel.id = 'wallet-archive';
    panel.hidden = balances && V2.state.hideBalance;
    const heading = document.createElement('summary');
    heading.textContent = balances ? 'Confirmed balance by block' : 'Confirmed unlocks on LockTrace';
    const body = document.createElement('div');
    body.className = 'v2-details-body v2-stack';
    body.style.overflowWrap = 'anywhere';
    panel.append(heading,body);
    anchor.before(panel);
    let request = 0;
    async function load(page = 1,tip = '') {
      const current = ++request;
      const base = V2.getApiBase();
      const valid = () => current === request && panel.isConnected && panel.open &&
        wallet === V2.state.wallet && V2.getApiBase() === base;
      body.textContent = 'Reading confirmed blocks…';
      try {
        const query = new URLSearchParams({kind,page,tip});
        const r = await V2.apiGet('/api/v1/archive/' + encodeURIComponent(wallet.address) + '?' + query,{force:true,ttl:0});
        if (!valid()) return;
        const d = r.data;
        if (d?.address !== wallet.address || d.kind !== kind || !Array.isArray(d.rows) ||
            !d.tip || (tip && d.tip !== tip) || d.page !== page) throw new Error();
        body.textContent = balances ? d.total + ' balance changes through block #' + d.height + '.' :
          'L1 credits only. These can include older burns without an order record. ' +
          d.total + ' records through block #' + d.height + '. Newest first.';
        const controls = document.createElement('div');
        controls.className = 'v2-row wrap';
        for (const [label,target] of [['Newer',page-1],['Refresh',1],['Older',page+1]]) {
          if (!target || (target > page && !d.has_more)) continue;
          const button = document.createElement('button');
          button.type = 'button';
          button.className = 'v2-btn v2-btn-secondary xs';
          button.textContent = label;
          button.addEventListener('click',() => load(target,label === 'Refresh' ? '' : d.tip));
          controls.append(button);
        }
        body.append(controls);

        for (const row of d.rows) {
          const item = document.createElement('div');
          item.className = 'v2-stack';
          item.textContent = '#' + row.height + ' · ' + new Date(row.time * 1000).toLocaleString();
          if (balances) {
            if (!/^-?\d{1,24}$/.test(row.units)) throw new Error();
            const value = (row.units.startsWith('-') ? '−' : '') + V2.formatSample(row.units.replace(/^-/,''));
            item.className = 'v2-block-balance';
            const height = document.createElement('span');
            height.textContent = 'Block #' + row.height;
            const amount = document.createElement('strong');
            amount.textContent = value;
            const stamp = document.createElement('small');
            stamp.textContent = new Date(row.time * 1000).toLocaleString();
            item.replaceChildren(height, amount, stamp);
          } else {
            const tx = document.createElement('button');
            tx.type = 'button';
            tx.className = 'v2-btn v2-btn-soft xs';
            tx.textContent = 'View L1 credit · ' + row.amount + ' BCT';
            tx.addEventListener('click',() => V2.openTxModal(row.tx_hash));
            item.append(tx,'Base · ' + (row.evm_tx_hash || 'Hash unavailable'));
          }
          body.append(item);
        }
      } catch (_) {
        if (valid()) body.textContent = 'Archive unavailable or changed. Reopen to retry.';
      }
    }
    panel.addEventListener('toggle',() => {
      if (panel.open) void load();
      else { ++request; body.replaceChildren(); }
    });
  };

  V2.balanceSamples = function balanceSamples(address) {
    if (!address || V2.getApiBase()) return [];
    try {
      const rows = JSON.parse(localStorage.getItem('v2.samples.' + V2.normalizeAddr(address)) || '[]');
      return rows.filter(r => Number.isSafeInteger(r?.time) && r.time > 0 && r.time <= Date.now() &&
        typeof r.units === 'string' && /^\d{1,21}$/.test(r.units)).slice(-90);
    } catch (_) { return []; }
  };

  function saveObservation(address, units) {
    if (V2.getApiBase() || units == null) return;
    try {
      const rows = V2.balanceSamples(address);
      const time = Date.now();
      if (Math.floor(rows.at(-1)?.time / 86400000) === Math.floor(time / 86400000)) rows.pop();
      localStorage.setItem('v2.samples.' + address, JSON.stringify([...rows, {time,units}].slice(-90)));
    } catch (_) { /* Optional display history. */ }
  }

  V2.balanceText = function balanceText() {
    if (V2.state.hideBalance) return '•••••• BCT';
    const units = V2.state.balanceUnits;
    if (units == null) return V2.fmtBct(V2.state.balance);
    return V2.formatSample(units);
  };

  V2.formatSample = function formatSample(units) {
    const digits = units.padStart(9, '0');
    const fraction = digits.slice(-8).replace(/0+$/, '');
    return BigInt(digits.slice(0, -8)).toLocaleString('en-US') + (fraction ? '.' + fraction : '') + ' BCT';
  };

  // Round for display only. Do not pass the atomic amount through a floating-point conversion.
  V2.compactBalance = (units, balance) => {
    if (units != null && /^\d+$/.test(String(units))) {
      const raw = BigInt(units);
      if (raw > 0n && raw < 1000000n) return '<0.01 BCT';
      const cents = (raw + 500000n) / 1000000n;
      return (cents / 100n).toLocaleString('en-US') + '.' + String(cents % 100n).padStart(2, '0') + ' BCT';
    }
    if (balance == null || !Number.isFinite(Number(balance))) return '— BCT';
    if (balance > 0 && balance < 0.01) return '<0.01 BCT';
    return Number(balance).toLocaleString('en-US', {minimumFractionDigits:2, maximumFractionDigits:2}) + ' BCT';
  };

  V2.balanceDisplay = (other = null) => {
    const balance = (other || V2.state).balance;
    const units = other ? other.balance_units : V2.state.balanceUnits;
    const hidden = !other && V2.state.hideBalance;
    const compact = V2.compactBalance(units, balance);
    const exact = other ? (units != null && /^\d+$/.test(String(units)) ? V2.formatSample(String(units)) : V2.fmtBct(balance)) : '';
    return `<span class="v2-balance-display" ${other ? `data-short="${V2.esc(compact)}" data-full="${V2.esc(exact)}"` : ''}>
      <span ${other ? '' : 'data-active-balance'}>${V2.esc(hidden ? '•••••• BCT' : compact)}</span>
      <button type="button" class="v2-precision" aria-label="Show exact balance" aria-pressed="false" title="Show exact balance"
        ${hidden || compact === '— BCT' ? 'hidden' : ''}><span class="material-symbols-outlined" aria-hidden="true">decimal_increase</span></button>
    </span>`;
  };

  V2.paintPrecision = (button, expanded) => {
    button.setAttribute('aria-pressed', String(expanded));
    button.title = expanded ? 'Show two decimals' : 'Show exact balance';
    button.setAttribute('aria-label', button.title);
    button.firstElementChild.textContent = expanded ? 'decimal_decrease' : 'decimal_increase';
  };

  V2.syncBalance = function syncBalance() {
    const { balance, hideBalance, priceUsd } = V2.state;
    const usd = hideBalance ? 'Balance hidden' : balance == null ? 'Balance unavailable' :
      (V2.fmtUsd(balance) ? '≈ ' + V2.fmtUsd(balance) : 'USD price unavailable') + (priceUsd ? ' · BCT price $' + V2.fmtNum(priceUsd, 6) : '');
    document.querySelectorAll('[data-active-balance]').forEach(el => {
      const button = el.parentElement?.querySelector('.v2-precision');
      if (button) {
        button.hidden = hideBalance || balance == null;
        if (button.hidden) V2.paintPrecision(button, false);
      }
      el.textContent = !button || button.hidden || button.getAttribute('aria-pressed') === 'true'
        ? V2.balanceText() : V2.compactBalance(V2.state.balanceUnits, balance);
    });
    document.querySelectorAll('[data-balance-usd]').forEach(el => { el.textContent = usd; });
    const archive = document.getElementById('wallet-archive');
    if (archive) {
      archive.hidden = hideBalance;
      if (hideBalance) archive.open = false;
    }
    const chart = document.getElementById('balance-observations');
    if (chart) {
      const samples = hideBalance ? [] : V2.balanceSamples(V2.state.wallet?.address);
      chart.replaceChildren();
      chart.hidden = !samples.length;
      const empty = document.getElementById('balance-empty');
      if (empty) {
        empty.hidden = Boolean(samples.length);
        empty.textContent = hideBalance ? 'Show your balance to view its history.' : 'No daily balances saved on this device.';
      }
      if (samples.length) {
        const heading = document.createElement('h3');
        heading.textContent = 'Daily balances';
        const note = document.createElement('small');
        note.textContent = 'Saved on this device · UTC days with data only. Saved balances cannot be spent offline.';
        chart.append(heading, note);
        for (const sample of samples.slice().reverse()) {
          const row = document.createElement('div');
          row.className = 'v2-ledger-head';
          const date = document.createElement('span');
          date.textContent = new Date(sample.time).toISOString().slice(0,10);
          const amount = document.createElement('b');
          amount.textContent = V2.formatSample(sample.units);
          row.append(date, amount);
          chart.append(row);
        }
      }
    }
    const badge = document.getElementById('v2-w-burn-badge');
    if (badge) badge.hidden = !V2.state.wallet?.is_burned;
    if (V2.syncWalletChrome) V2.syncWalletChrome();
  };

  V2.fmtUsd = function fmtUsd(bctAmount) {
    if (!V2.state.priceUsd || !Number.isFinite(Number(bctAmount))) return '';
    const usd = Number(bctAmount) * Number(V2.state.priceUsd);
    if (usd > 0 && usd < 0.01) return '$' + usd.toFixed(4);
    return '$' + usd.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  };

  V2.timeAgo = function timeAgo(ts) {
    if (!ts) return '—';
    let ms = Number(ts);
    if (!Number.isFinite(ms)) ms = Date.parse(ts);
    else if (ms < 1e12) ms *= 1000;
    if (!Number.isFinite(ms)) return '—';
    const diff = Math.max(0, Math.floor((Date.now() - ms) / 1000));
    if (diff < 60) return diff + 's ago';
    if (diff < 3600) return Math.floor(diff / 60) + 'm ago';
    if (diff < 86400) return Math.floor(diff / 3600) + 'h ago';
    return Math.floor(diff / 86400) + 'd ago';
  };

  V2.skeletonRows = function skeletonRows(count = 4) {
    return Array.from({ length: count }, () => '<div class="v2-skel"></div>').join('');
  };

  V2.toast = function toast(message, isErr = false) {
    const wrap = document.getElementById('v2-toast-wrap');
    if (!wrap) return;
    const el = document.createElement('div');
    el.className = 'v2-toast' + (isErr ? ' err' : '');
    const icon = document.createElement('span');
    icon.className = 'material-symbols-outlined';
    icon.style.fontSize = '18px';
    icon.style.color = isErr ? 'var(--v2-error)' : 'var(--v2-primary)';
    icon.textContent = isErr ? 'error' : 'check_circle';
    const txt = document.createElement('span');
    txt.textContent = message;
    el.appendChild(icon);
    el.appendChild(txt);
    wrap.appendChild(el);
    setTimeout(() => {
      el.style.opacity = '0';
      el.style.transition = 'opacity 200ms ease';
      setTimeout(() => el.remove(), 220);
    }, 3200);
  };

  const SENSITIVE_CLIPBOARD_TTL_MS = 60000;
  let _clipboardClearTimer = null;

  /* Auto-clear the clipboard after 60s when it still holds the sensitive text (best effort). */
  function _scheduleClipboardClear(copied) {
    if (_clipboardClearTimer) clearTimeout(_clipboardClearTimer);
    _clipboardClearTimer = setTimeout(async () => {
      _clipboardClearTimer = null;
      try {
        const current = await navigator.clipboard.readText();
        if (current === copied) await navigator.clipboard.writeText('');
      } catch (_e) { /* best effort: permission denied or unfocused */ }
    }, SENSITIVE_CLIPBOARD_TTL_MS);
  }

  V2.copyText = async function copyText(text, label = 'Copied to clipboard', opts = {}) {
    try {
      const value = String(text || '');
      await navigator.clipboard.writeText(value);
      if (opts && opts.sensitive && value) _scheduleClipboardClear(value);
      V2.toast(label);
    } catch (_e) {
      V2.toast('Copy failed', true);
    }
  };

  /* Only same-origin /avatars/ relative paths are rendered; anything else falls back to the default avatar. */
  V2.safeAvatarUrl = function safeAvatarUrl(url) {
    const u = typeof url === 'string' ? url.trim() : '';
    if (!u || u.length > 300 || u.includes('..')) return '';
    return /^\/avatars\/[A-Za-z0-9._\/-]+$/.test(u) ? u : '';
  };

  V2.safeColor = function safeColor(val, fallback = 'var(--v2-surface-high)') {
    const c = typeof val === 'string' ? val.trim() : '';
    return /^#[0-9a-f]{3,8}$/i.test(c) ? c : fallback;
  };

  /* ── Live API Helpers ── */
  async function readResponse(res) {
    const data = await res.json().catch(() => null);
    if (!res.ok || !data || typeof data !== 'object' || data.success === false) {
      const error = new Error(data?.message || data?.error || (res.ok ? 'Invalid server response' : 'HTTP ' + res.status));
      error.status = res.status;
      throw error;
    }
    return data;
  }

  V2.apiGet = async function apiGet(path, opts = {}) {
    if (global.navigator?.onLine === false) throw new Error('Offline. Read-only mode.');
    const ttl = typeof opts.ttl === 'number' ? opts.ttl : 12000;
    const force = Boolean(opts.force);
    const url = V2.getApiBase() + path;

    if (force) _cache.delete(url);
    if (!force && ttl > 0 && _cache.has(url)) {
      const hit = _cache.get(url);
      if (Date.now() - hit.ts < ttl) return hit.data;
    }
    if (!force && _inflight.has(url)) return _inflight.get(url);

    const reqPromise = Promise.resolve().then(async () => {
      const ctrl = typeof AbortController !== 'undefined' ? new AbortController() : null;
      const timer = ctrl ? setTimeout(() => ctrl.abort(), opts.timeout || 15000) : null;
      try {
        const res = await fetch(url, {
          method: 'GET',
          headers: { Accept: 'application/json' },
          cache: 'no-store',
          signal: ctrl ? ctrl.signal : undefined
        });
        const data = await readResponse(res);
        if (ttl > 0 && _inflight.get(url) === reqPromise) {
          _cache.delete(url);
          if (_cache.size >= 256) _cache.delete(_cache.keys().next().value);
          _cache.set(url, { ts: Date.now(), data });
        }
        return data;
      } finally {
        if (timer) clearTimeout(timer);
        if (_inflight.get(url) === reqPromise) _inflight.delete(url);
      }
    });

    _inflight.set(url, reqPromise);
    return reqPromise;
  };

  V2.isHistoricalOnly = h => h?.status === 'degraded' && h.network === 'mainnet' &&
    h.chain_valid === true && h.solvency_ok === false && h.historical_solvency_only === true;

  V2.requireLiveChain = async function requireLiveChain() {
    const base = V2.getApiBase();
    const message = 'Read-only mode. Connect to a healthy blockchain node to continue.';
    if (global.navigator?.onLine === false) throw new Error(message);
    const res = await V2.apiGet('/api/v1/health', { force: true, ttl: 0, timeout: 6000 });
    const h = res?.data || res;
    if (global.navigator?.onLine === false || base !== V2.getApiBase() ||
        h?.chain_valid !== true ||
          !((h.status === 'healthy' && h.solvency_ok === true) ||
            V2.isHistoricalOnly(h))) {
      throw new Error(message);
    }
    return base;
  };

  V2.apiPost = async function apiPost(path, payload) {
    const base = await V2.requireLiveChain();
    if (base !== V2.getApiBase()) throw new Error('RPC changed. Review again.');
    const url = base + path;
    const ctrl = new AbortController();
    const timer = setTimeout(() => ctrl.abort(), 45000);
    try {
      const res = await fetch(url, {
        method: 'POST',
        signal: ctrl.signal,
        headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
        body: JSON.stringify(payload || {})
      });
      const data = await readResponse(res);
      if (data.success !== true) throw new Error('Unconfirmed response. Check status before retrying.');
      return data;
    } catch (err) {
      if (err.name === 'AbortError' || err instanceof TypeError) {
        throw new Error('Request interrupted. Check status before retrying.');
      }
      throw err;
    } finally {
      clearTimeout(timer);
      V2.clearCache();
    }
  };

  /* ── Non-Custodial Security Layer (v4 IndexedDB + v3/v2 Legacy + PBKDF2 PIN Vault) ── */
  const _sessionSecrets = new Map();
  const PIN_VAULT_KDF_ITERATIONS = 600000;
  const PIN_VAULT_LEGACY_ITERATIONS = 100000;

  function _hexToBytes(hex) {
    const clean = String(hex || '').trim().replace(/^0x/i, '');
    const out = new Uint8Array(clean.length / 2);
    for (let i = 0; i < out.length; i++) out[i] = parseInt(clean.substr(i * 2, 2), 16);
    return out;
  }

  function _bytesToHex(bytes) {
    return Array.from(bytes, (b) => b.toString(16).padStart(2, '0')).join('');
  }

  V2.getOrCreateDeviceKey = function getOrCreateDeviceKey() {
    if (typeof indexedDB === 'undefined' || !global.crypto || !global.crypto.subtle) {
      return Promise.resolve(null);
    }
    return new Promise((resolve) => {
      const req = indexedDB.open('locktrace_keystore_v4', 1);
      req.onupgradeneeded = () => {
        const db = req.result;
        if (!db.objectStoreNames.contains('keys')) db.createObjectStore('keys');
      };
      req.onerror = () => resolve(null);
      req.onsuccess = async () => {
        const db = req.result;
        try {
          const existing = await new Promise((res) => {
            const tx = db.transaction('keys', 'readonly');
            const g = tx.objectStore('keys').get('device_aes_gcm_v4');
            g.onsuccess = () => res(g.result || null);
            g.onerror = () => res(null);
          });
          if (existing) { db.close(); resolve(existing); return; }
          const gen = await global.crypto.subtle.generateKey({ name: 'AES-GCM', length: 256 }, false, ['encrypt', 'decrypt']);
          await new Promise((res) => {
            const tx = db.transaction('keys', 'readwrite');
            tx.objectStore('keys').add(gen, 'device_aes_gcm_v4');
            tx.oncomplete = () => res();
            tx.onerror = () => res();
          });
          db.close();
          resolve(gen);
        } catch (_e) { try { db.close(); } catch (_c) {} resolve(null); }
      };
    });
  };

  V2.encryptDeviceEnvelopeV4 = async function encryptDeviceEnvelopeV4(secretsObj) {
    const key = await V2.getOrCreateDeviceKey();
    if (!key) return '';
    const iv = global.crypto.getRandomValues(new Uint8Array(12));
    const pt = new TextEncoder().encode(JSON.stringify(secretsObj));
    try {
      const ctBuf = await global.crypto.subtle.encrypt({ name: 'AES-GCM', iv }, key, pt);
      return 'v4:' + _bytesToHex(iv) + ':' + _bytesToHex(new Uint8Array(ctBuf));
    } finally {
      pt.fill(0);
    }
  };

  V2.unlockDeviceEnvelopeV4 = async function unlockDeviceEnvelopeV4(envelope) {
    if (!envelope || typeof envelope !== 'string' || !envelope.startsWith('v4:')) return null;
    const parts = envelope.split(':');
    if (parts.length !== 3 || parts[1].length !== 24 || parts[2].length < 32 || parts[2].length % 2 !== 0) return null;
    const key = await V2.getOrCreateDeviceKey();
    if (!key) return null;
    const ptBuf = await global.crypto.subtle.decrypt(
      { name: 'AES-GCM', iv: _hexToBytes(parts[1]) },
      key,
      _hexToBytes(parts[2])
    );
    const ptView = new Uint8Array(ptBuf);
    try {
      return JSON.parse(new TextDecoder().decode(ptView));
    } finally {
      ptView.fill(0);
    }
  };

  V2.unlockLegacyDeviceEnvelope = async function unlockLegacyDeviceEnvelope(hexCipher) {
    if (!hexCipher || typeof hexCipher !== 'string' || hexCipher.startsWith('v4:')) return null;
    try {
      const devKey = localStorage.getItem('locktrace_device_entropy') || '';
      if (!devKey) return null;
      let saltStr = devKey + '::locktrace_v2_vault';
      let rawCtHex = hexCipher;
      if (hexCipher.startsWith('v3') && hexCipher.length >= 34) {
        saltStr = devKey + '::' + hexCipher.slice(2, 34) + '::locktrace_v3_vault';
        rawCtHex = hexCipher.slice(34);
      }
      if (rawCtHex.length % 2 !== 0) return null;
      const ctBytes = _hexToBytes(rawCtHex);
      const saltBytes = new TextEncoder().encode(saltStr);
      const out = new Uint8Array(ctBytes.length);
      let block = 0;
      for (let i = 0; i < ctBytes.length; i += 32) {
        const msg = new Uint8Array(saltBytes.length + 4);
        msg.set(saltBytes);
        new DataView(msg.buffer).setUint32(saltBytes.length, block++, false);
        const hashBuf = await global.crypto.subtle.digest('SHA-256', msg);
        const ks = new Uint8Array(hashBuf);
        for (let j = 0; j < 32 && (i + j) < ctBytes.length; j++) {
          out[i + j] = ctBytes[i + j] ^ ks[j];
        }
      }
      return JSON.parse(new TextDecoder().decode(out));
    } catch (_e) {
      return null;
    }
  };

  V2.deriveAesKeyFromPin = async function deriveAesKeyFromPin(pin, saltBytes, iterations = PIN_VAULT_KDF_ITERATIONS) {
    const safeIter = Number(iterations) >= 100000 ? Math.floor(Number(iterations)) : PIN_VAULT_KDF_ITERATIONS;
    const baseKey = await global.crypto.subtle.importKey(
      'raw',
      new TextEncoder().encode(String(pin)),
      'PBKDF2',
      false,
      ['deriveKey']
    );
    return global.crypto.subtle.deriveKey(
      { name: 'PBKDF2', salt: saltBytes, iterations: safeIter, hash: 'SHA-256' },
      baseKey,
      { name: 'AES-GCM', length: 256 },
      false,
      ['encrypt', 'decrypt']
    );
  };

  V2.decryptSecretsWithPin = async function decryptSecretsWithPin(vaultBundle, pin) {
    if (!vaultBundle || !vaultBundle.saltHex || !vaultBundle.ivHex || !vaultBundle.cipherHex) {
      throw new Error('Invalid vault bundle.');
    }
    const iter = Number(vaultBundle.iterations) >= 100000 ? Math.floor(Number(vaultBundle.iterations)) : PIN_VAULT_LEGACY_ITERATIONS;
    const key = await V2.deriveAesKeyFromPin(pin, _hexToBytes(vaultBundle.saltHex), iter);
    const ptBuf = await global.crypto.subtle.decrypt(
      { name: 'AES-GCM', iv: _hexToBytes(vaultBundle.ivHex) },
      key,
      _hexToBytes(vaultBundle.cipherHex)
    );
    const ptBytes = new Uint8Array(ptBuf);
    try {
      return JSON.parse(new TextDecoder().decode(ptBytes));
    } finally {
      ptBytes.fill(0);
    }
  };

  V2.protectionLabel = wallet => !wallet ? 'No wallet connected' :
    wallet.vaultEncrypted && wallet.vaultBundle ? 'PIN vault' :
    _isV4Envelope(wallet.deviceEncryptedEnvelope) ? 'Device encryption (AES-GCM)' : 'Recovery required';

  V2.changeProtection = async (wallet, currentPin, newPin) => {
    if (!wallet || wallet !== V2.state.wallet) throw new Error('Wallet changed.');
    await V2.ensureEthers();
    const secret = wallet.vaultEncrypted ? await V2.decryptSecretsWithPin(wallet.vaultBundle, currentPin)
      : await V2.unlockDeviceEnvelopeV4(wallet.deviceEncryptedEnvelope);
    const key = _extractPrivFromSecrets(secret);
    if (!key || V2.normalizeAddr(V2.deriveWalletFromPrivateKey(key).address) !== wallet.address)
      throw new Error('Key verification failed.');
    const data = {private_key:key, mnemonic:_extractMnemonicFromSecrets(secret)};
    const next = {...wallet, vaultEncrypted:Boolean(newPin), vaultBundle:null, deviceEncryptedEnvelope:''};
    let verify;
    if (newPin) {
      if (newPin.length < 8) throw new Error('Use at least eight characters.');
      const salt = global.crypto.getRandomValues(new Uint8Array(16));
      const iv = global.crypto.getRandomValues(new Uint8Array(12));
      const aes = await V2.deriveAesKeyFromPin(newPin, salt);
      const bytes = new TextEncoder().encode(JSON.stringify(data));
      try {
        const cipher = await global.crypto.subtle.encrypt({name:'AES-GCM',iv}, aes, bytes);
        next.vaultBundle = {v:2, iterations:PIN_VAULT_KDF_ITERATIONS,
          saltHex:_bytesToHex(salt), ivHex:_bytesToHex(iv), cipherHex:_bytesToHex(new Uint8Array(cipher))};
      } finally { bytes.fill(0); }
      verify = await V2.decryptSecretsWithPin(next.vaultBundle, newPin);
    } else {
      if (!wallet.vaultEncrypted) throw new Error('Choose a new PIN.');
      next.deviceEncryptedEnvelope = await V2.encryptDeviceEnvelopeV4(data);
      verify = await V2.unlockDeviceEnvelopeV4(next.deviceEncryptedEnvelope);
    }
    if (wallet !== V2.state.wallet || _extractPrivFromSecrets(verify) !== key || _extractMnemonicFromSecrets(verify) !== data.mnemonic)
      throw new Error('Local encryption verification failed.');
    await V2.saveWallet(next);
    // Keep legacy Pro localStorage slots synchronized so reloading never resurrects an obsolete PIN vault
    try {
      const syncSlot = (slotObj) => {
        if (!slotObj || typeof slotObj !== 'object' || V2.normalizeAddr(slotObj.address) !== wallet.address) return slotObj;
        const copy = { ...slotObj, vaultEncrypted: Boolean(next.vaultEncrypted), vaultBundle: next.vaultBundle || null };
        if (next.vaultEncrypted) copy.deviceEncryptedEnvelope = '';
        else if (_isV4Envelope(next.deviceEncryptedEnvelope)) copy.deviceEncryptedEnvelope = next.deviceEncryptedEnvelope;
        delete copy.private_key;
        delete copy.mnemonic;
        return copy;
      };
      [PRO_ACTIVE_KEY, 'locktrace_wallet_v1', 'bct_wallet'].forEach((k) => {
        const raw = localStorage.getItem(k);
        if (!raw) return;
        const parsed = JSON.parse(raw);
        if (parsed && typeof parsed === 'object' && V2.normalizeAddr(parsed.address) === wallet.address) {
          localStorage.setItem(k, JSON.stringify(syncSlot(parsed)));
        }
      });
      [PRO_VAULT_KEY, 'locktrace_wallets_vault_v1'].forEach((k) => {
        const raw = localStorage.getItem(k);
        if (!raw) return;
        const arr = JSON.parse(raw);
        if (Array.isArray(arr)) {
          localStorage.setItem(k, JSON.stringify(arr.map(syncSlot)));
        }
      });
    } catch (_e) { /* storage sync best-effort */ }
    _sessionSecrets.delete(wallet.address);
  };

  V2.lockSessionVault = function lockSessionVault() {
    _sessionSecrets.clear();
    if (V2.state.wallet) {
      V2.state.wallet.private_key = '';
      V2.state.wallet.mnemonic = '';
    }
    V2.toast('Vault locked — session keys cleared from memory.');
  };

  V2.isVaultUnlockedInMemory = function isVaultUnlockedInMemory(address) {
    if (!address) return false;
    const s = _sessionSecrets.get(V2.normalizeAddr(address));
    return Boolean(s && s.private_key);
  };

  let _ethersPromise = null;
  V2.ensureEthers = function ensureEthers() {
    if (global.ethers && global.ethers.SigningKey) return Promise.resolve(global.ethers);
    if (_ethersPromise) return _ethersPromise;
    _ethersPromise = new Promise((resolve, reject) => {
      const s = document.createElement('script');
      s.src = '/vendor/ethers.umd.min.js';
      s.integrity = 'sha384-NRAZj94DQk3dgtsOZzVYHbYVV1DFkF5QhL5RRxF0ILZLi6OQ7CsMlun748D42JbO';
      s.crossOrigin = 'anonymous';
      s.onload = () => {
        if (global.ethers && global.ethers.SigningKey) resolve(global.ethers);
        else { _ethersPromise = null; reject(new Error('Cryptography library failed to initialize.')); }
      };
      s.onerror = () => {
        _ethersPromise = null;
        reject(new Error('Failed to load cryptography library.'));
      };
      document.head.appendChild(s);
    });
    return _ethersPromise;
  };

  V2.sha256Hex = async function sha256Hex(input) {
    const bytes = typeof input === 'string'
      ? new TextEncoder().encode(input)
      : (input instanceof Uint8Array ? input : new Uint8Array(input));
    const buf = await global.crypto.subtle.digest('SHA-256', bytes);
    return _bytesToHex(new Uint8Array(buf));
  };

  V2.ensureHtml5Qrcode = function ensureHtml5Qrcode() {
    if (typeof global.Html5Qrcode !== 'undefined') return Promise.resolve(global.Html5Qrcode);
    return new Promise((resolve, reject) => {
      const s = document.createElement('script');
      s.src = '/vendor/html5-qrcode.min.js';
      s.integrity = 'sha384-c9d8RFSL+u3exBOJ4Yp3HUJXS4znl9f+z66d1y54ig+ea249SpqR+w1wyvXz/lk+';
      s.crossOrigin = 'anonymous';
      s.onload = () => resolve(global.Html5Qrcode);
      s.onerror = () => reject(new Error('Failed to load QR camera module.'));
      document.head.appendChild(s);
    });
  };

  /* ── Client-Side Key Derivation & Human-Challenge PoW ── */
  V2.deriveWalletFromPrivateKey = function deriveWalletFromPrivateKey(privHex) {
    if (!global.ethers || !global.ethers.SigningKey) {
      throw new Error('Cryptography library not loaded.');
    }
    const clean = String(privHex || '').trim().replace(/^0x/i, '').toLowerCase();
    if (!/^[0-9a-f]{64}$/.test(clean)) {
      throw new Error('Invalid private key (64 hex chars required).');
    }
    const sk = new global.ethers.SigningKey('0x' + clean);
    const uncompressed = sk.publicKey.replace(/^0x04/i, '').replace(/^0x/i, '').toLowerCase();
    const pubBytes = global.ethers.getBytes('0x' + uncompressed);
    const h1 = global.ethers.sha256(pubBytes).replace(/^0x/, '').toLowerCase();
    const h2 = global.ethers.sha256(global.ethers.toUtf8Bytes(h1)).replace(/^0x/, '').toLowerCase();
    const address = 'BCT' + h2.slice(0, 40);
    return { address, public_key: uncompressed, private_key: clean };
  };

  V2.deriveWalletFromMnemonic = function deriveWalletFromMnemonic(phrase) {
    if (!global.ethers || !global.ethers.Mnemonic) {
      throw new Error('Cryptography library not loaded.');
    }
    const norm = String(phrase || '').normalize('NFKD').toLowerCase().trim().replace(/\s+/g, ' ');
    const words = norm.split(' ').filter(Boolean);
    if (words.length < 12) throw new Error('Enter a valid 12-word recovery phrase.');
    const mn = global.ethers.Mnemonic.fromPhrase(norm);
    const seedHex = mn.computeSeed().replace(/^0x/i, '');
    const privHex = seedHex.slice(0, 64);
    return { ...V2.deriveWalletFromPrivateKey(privHex), mnemonic: norm };
  };

  V2.generateMnemonic = function generateMnemonic() {
    if (!global.ethers || !global.ethers.Mnemonic) {
      throw new Error('Cryptography library not loaded.');
    }
    return global.ethers.Mnemonic.fromEntropy(global.ethers.randomBytes(16)).phrase;
  };

  V2.solveHumanChallenge = async function solveHumanChallenge(ch) {
    const bits = Number(ch.difficulty_bits || 14);
    const prefix = `${ch.challenge_id}:${ch.salt}:`;
    const enc = new TextEncoder();
    const fullBytes = Math.floor(bits / 8);
    const remBits = bits % 8;
    const mask = remBits ? (0xff << (8 - remBits)) & 0xff : 0;

    for (let nonce = 0; nonce < 5000000; nonce++) {
      const buf = await crypto.subtle.digest('SHA-256', enc.encode(prefix + nonce));
      const arr = new Uint8Array(buf);
      let ok = true;
      for (let i = 0; i < fullBytes; i++) {
        if (arr[i] !== 0) { ok = false; break; }
      }
      if (ok && remBits > 0 && (arr[fullBytes] & mask) !== 0) ok = false;
      if (ok) return String(nonce);
      if (nonce % 400 === 399) await new Promise((r) => setTimeout(r, 0));
    }
    throw new Error('Human verification timed out.');
  };

  function _isV4Envelope(env) {
    return typeof env === 'string' && env.startsWith('v4:');
  }

  function _extractMnemonicFromSecrets(sec) {
    if (!sec) return '';
    return String(sec.mnemonic || sec.m || '').trim();
  }

  function _extractPrivFromSecrets(sec) {
    if (!sec) return '';
    const p = String(sec.private_key || sec.k || '').trim().replace(/^0x/i, '').toLowerCase();
    if (/^[0-9a-f]{64}$/.test(p)) return p;
    const mn = _extractMnemonicFromSecrets(sec);
    if (mn) {
      try { return V2.deriveWalletFromMnemonic(mn).private_key; } catch (_e) {}
    }
    return '';
  }

  const _pendingLegacyEnvelopes = new Map();

  function _sanitizeWalletForStorage(w) {
    const rawEnv = w && w.deviceEncryptedEnvelope;
    return {
      address: w.address,
      public_key: w.public_key || '',
      deviceEncryptedEnvelope: _isV4Envelope(rawEnv) ? rawEnv : '',
      vaultBundle: w.vaultBundle || null,
      vaultEncrypted: Boolean(w.vaultEncrypted),
      label: w.label || '',
      primary_bns: w.primary_bns || ''
    };
  }

  function _isLegacyMaterial(p) {
    if (!p || typeof p !== 'object' || p.vaultEncrypted) return false;
    if (p.deviceEncryptedEnvelope && !_isV4Envelope(p.deviceEncryptedEnvelope)) return true;
    return Boolean(String(p.private_key || '').trim() || String(p.mnemonic || '').trim());
  }

  /* Persist the wallet list without ever erasing un-migrated legacy envelopes / plaintext entries
     that were stored under the same key until a v4 envelope is confirmed for that wallet. */
  function _writeWalletList(wallets = V2.state.wallets) {
    const out = wallets.map(_sanitizeWalletForStorage);
    let prev = [];
    try {
      const parsed = JSON.parse(localStorage.getItem(V2_WALLETS_KEY) || '[]');
      if (Array.isArray(parsed)) prev = parsed;
    } catch (_e) { /* ignore */ }
    for (const p of prev) {
      if (!_isLegacyMaterial(p) || !p.address) continue;
      const addr = V2.normalizeAddr(p.address);
      const cur = out.find((o) => o.address === addr);
      if (!cur || cur.vaultEncrypted || _isV4Envelope(cur.deviceEncryptedEnvelope)) continue;
      if (p.deviceEncryptedEnvelope && !_isV4Envelope(p.deviceEncryptedEnvelope)) {
        cur.deviceEncryptedEnvelope = p.deviceEncryptedEnvelope;
      }
      if (p.private_key) cur.private_key = p.private_key;
      if (p.mnemonic) cur.mnemonic = p.mnemonic;
    }
    const encoded = JSON.stringify(out);
    localStorage.setItem(V2_WALLETS_KEY, encoded);
    if (localStorage.getItem(V2_WALLETS_KEY) !== encoded) throw new Error('Wallet storage verification failed.');
  }

  function _cleanupLegacyDeviceEntropyIfMigrated() {
    try {
      const legacyKeys = [PRO_ACTIVE_KEY, 'locktrace_wallet_v1', 'bct_wallet'];
      for (const k of legacyKeys) {
        const raw = localStorage.getItem(k);
        if (!raw) continue;
        const p = JSON.parse(raw);
        if (p && !p.vaultEncrypted && p.deviceEncryptedEnvelope && !_isV4Envelope(p.deviceEncryptedEnvelope)) {
          return;
        }
      }
      const listKeys = [PRO_VAULT_KEY, 'locktrace_wallets_vault_v1', V2_WALLETS_KEY];
      for (const k of listKeys) {
        const raw = localStorage.getItem(k);
        if (!raw) continue;
        const arr = JSON.parse(raw);
        if (Array.isArray(arr)) {
          for (const w of arr) {
            if (w && !w.vaultEncrypted && w.deviceEncryptedEnvelope && !_isV4Envelope(w.deviceEncryptedEnvelope)) {
              return;
            }
          }
        }
      }
      localStorage.removeItem('locktrace_device_entropy');
    } catch (_e) { /* ignore */ }
  }

  V2.upgradeLegacyWalletsToV4 = async function upgradeLegacyWalletsToV4() {
    if (!_pendingLegacyEnvelopes.size) {
      _cleanupLegacyDeviceEntropyIfMigrated();
      return;
    }
    const devKey = await V2.getOrCreateDeviceKey();
    if (!devKey) {
      // Refuse legacy XOR fallback when WebCrypto AES-GCM / IndexedDB is unavailable.
      // Keep the pending legacy envelopes and the raw storage untouched until a v4 write is possible.
      return;
    }
    let upgradedAny = false;
    for (const [addr, legacyEnv] of Array.from(_pendingLegacyEnvelopes.entries())) {
      try {
        const sec = await V2.unlockLegacyDeviceEnvelope(legacyEnv);
        const priv = _extractPrivFromSecrets(sec);
        const mn = _extractMnemonicFromSecrets(sec);
        if (!priv && !mn) {
          _pendingLegacyEnvelopes.delete(addr);
          continue;
        }
        if (priv && global.ethers && global.ethers.SigningKey) {
          const derived = V2.deriveWalletFromPrivateKey(priv);
          if (derived.address.toLowerCase() !== addr.toLowerCase()) {
            _pendingLegacyEnvelopes.delete(addr);
            continue;
          }
        }
        const envV4 = await V2.encryptDeviceEnvelopeV4({ private_key: priv, mnemonic: mn });
        if (envV4 && _isV4Envelope(envV4)) {
          const target = V2.state.wallets.find((x) => x.address === addr);
          if (target && !target.vaultEncrypted) {
            target.deviceEncryptedEnvelope = envV4;
            upgradedAny = true;
          }
          _pendingLegacyEnvelopes.delete(addr);
        }
      } catch (_e) {
        /* keep the legacy envelope pending; never drop it on a transient failure */
      }
    }
    if (upgradedAny) {
      try {
        _writeWalletList();
      } catch (_e) { /* ignore */ }
    }
    _cleanupLegacyDeviceEntropyIfMigrated();
  };

  V2.resolvePrivateKey = async function resolvePrivateKey(w) {
    if (!w || !w.address) return '';
    const normAddr = V2.normalizeAddr(w.address);

    // 1. In-memory session cache
    const cached = _sessionSecrets.get(normAddr);
    if (cached && /^[0-9a-f]{64}$/i.test(cached.private_key || '')) {
      return cached.private_key.toLowerCase();
    }

    // 2. Direct in-memory key (never persisted in plaintext; upgrade to AES-GCM v4)
    let priv = _extractPrivFromSecrets(w);
    if (priv) {
      const mn = _extractMnemonicFromSecrets(w);
      _sessionSecrets.set(normAddr, { private_key: priv, mnemonic: mn, unlockedAt: Date.now() });
      w.private_key = '';
      w.mnemonic = '';
      return priv;
    }

    // 3. Device AES-GCM v4 envelope (WebCrypto non-extractable key in IndexedDB)
    if (_isV4Envelope(w.deviceEncryptedEnvelope) && !w.vaultEncrypted) {
      try {
        const sec = await V2.unlockDeviceEnvelopeV4(w.deviceEncryptedEnvelope);
        priv = _extractPrivFromSecrets(sec);
        if (priv) {
          _sessionSecrets.set(normAddr, { private_key: priv, mnemonic: _extractMnemonicFromSecrets(sec), unlockedAt: Date.now() });
          return priv;
        }
      } catch (_e) { /* fallthrough */ }
    }

    // 4. Legacy v3 / v2 XOR device envelope: require immediate upgrade to AES-GCM v4 (never write XOR back)
    const legacyEnv = _pendingLegacyEnvelopes.get(normAddr)
      || (w.deviceEncryptedEnvelope && !_isV4Envelope(w.deviceEncryptedEnvelope) ? w.deviceEncryptedEnvelope : '');
    if (legacyEnv && !w.vaultEncrypted) {
      try {
        const sec = await V2.unlockLegacyDeviceEnvelope(legacyEnv);
        priv = _extractPrivFromSecrets(sec);
        const mn = _extractMnemonicFromSecrets(sec);
        if (priv) {
          const envV4 = await V2.encryptDeviceEnvelopeV4({ private_key: priv, mnemonic: mn });
          if (!_isV4Envelope(envV4)) {
            throw new Error('WebCrypto AES-GCM vault encryption is required (HTTPS context).');
          }
          _sessionSecrets.set(normAddr, { private_key: priv, mnemonic: mn, unlockedAt: Date.now() });
          await V2.saveWallet({ ...w, deviceEncryptedEnvelope: envV4, private_key: priv, mnemonic: mn }, true);
          _pendingLegacyEnvelopes.delete(normAddr);
          _cleanupLegacyDeviceEntropyIfMigrated();
          return priv;
        }
      } catch (_e) {
        /* keep legacy envelope pending: upgrade not confirmed */
      }
    }

    // 5. PIN-Protected Vault (Pro Mode PBKDF2-600k + AES-256-GCM)
    if (w.vaultEncrypted && w.vaultBundle && typeof V2.promptVaultPinUnlock === 'function') {
      const sec = await V2.promptVaultPinUnlock(w);
      priv = _extractPrivFromSecrets(sec);
      if (priv) {
        _sessionSecrets.set(normAddr, { private_key: priv, mnemonic: _extractMnemonicFromSecrets(sec), unlockedAt: Date.now() });
        return priv;
      }
    }

    // 6. Interactive One-Time Key Unlock Modal (watch-only / unsynced device; requires AES-GCM)
    if (typeof V2.promptKeyUnlock === 'function') {
      const derived = await V2.promptKeyUnlock(w);
      if (derived && derived.private_key) {
        _sessionSecrets.set(normAddr, { private_key: derived.private_key, mnemonic: derived.mnemonic || '', unlockedAt: Date.now() });
        await V2.saveWallet({ ...w, ...derived }, true);
        return derived.private_key;
      }
    }

    return '';
  };

  V2.signAction = async function signAction(canonicalPayload, requireNonce = true) {
    const w = V2.state.wallet;
    if (!w || !w.address) throw new Error('Connect a wallet first.');
    const normAddr = V2.normalizeAddr(w.address);
    if (global.navigator?.onLine === false) throw new Error('Offline. Read-only mode.');
    const signingBase = V2.getApiBase();
    await V2.ensureEthers();
    const privRaw = await V2.resolvePrivateKey(w);
    if (!privRaw || privRaw.length !== 64) {
      throw new Error('Signing cancelled — wallet key is still locked.');
    }
    if (!global.ethers || !global.ethers.SigningKey) {
      throw new Error('Cryptography library not loaded.');
    }

    // Verify private key matches wallet address before sending to network
    const derived = V2.deriveWalletFromPrivateKey(privRaw);
    if (derived.address.toLowerCase() !== normAddr.toLowerCase()) {
      throw new Error('Signing key does not match the active wallet address.');
    }

    let nonce = 0;
    if (requireNonce) {
      const balRes = await V2.apiGet('/api/v1/balance/' + encodeURIComponent(normAddr), { force: true, ttl: 0 });
      const d = balRes.data || balRes;
      if (V2.normalizeAddr(d.address) !== normAddr || !Number.isSafeInteger(d.nonce) || d.nonce < 0) {
        throw new Error('Could not confirm wallet state. Please refresh.');
      }
      nonce = d.nonce;
    }

    await V2.requireLiveChain();
    if (signingBase !== V2.getApiBase()) throw new Error('RPC changed. Review again.');
    if (V2.state.wallet?.address !== normAddr) throw new Error('Wallet changed. Review before signing.');
    const timestamp = Math.floor(Date.now() / 1000);
    const signedStr = requireNonce
      ? `${canonicalPayload}:${timestamp}:${nonce}`
      : `${canonicalPayload}:${timestamp}`;

    const digest = global.ethers.sha256(global.ethers.toUtf8Bytes(signedStr));
    const sk = new global.ethers.SigningKey('0x' + privRaw);
    const sig = sk.sign(digest);
    const signature = sig.r.replace(/^0x/i, '').padStart(64, '0') + sig.s.replace(/^0x/i, '').padStart(64, '0');
    const public_key = derived.public_key;

    return {
      public_key,
      signature,
      timestamp,
      ...(requireNonce ? { nonce } : {})
    };
  };

  /* ── Wallet Storage (Pro Mode + v2 Sync, Zero Plaintext Keys on Disk) ── */
  const PRO_ACTIVE_KEY = 'locktrace_active_wallet_v2';
  const PRO_VAULT_KEY = 'locktrace_saved_wallets_v1';
  const V2_WALLETS_KEY = 'locktrace_uiv2_wallets_v1';
  const V2_ACTIVE_KEY = 'locktrace_uiv2_active_v1';

  V2.loadWallets = function loadWallets() {
    const map = new Map();
    const addWallet = (w, authoritative = false) => {
      if (!w || !w.address) return;
      const addr = V2.normalizeAddr(w.address);
      if (!addr) return;
      const existing = map.get(addr) || {};
      const rawEnv = w.deviceEncryptedEnvelope || '';
      const validV4 = _isV4Envelope(rawEnv) ? rawEnv : (_isV4Envelope(existing.deviceEncryptedEnvelope) ? existing.deviceEncryptedEnvelope : '');
      if (rawEnv && !_isV4Envelope(rawEnv) && !w.vaultEncrypted) {
        _pendingLegacyEnvelopes.set(addr, rawEnv);
      }
      const rawPriv = String(w.private_key || '').trim().replace(/^0x/i, '').toLowerCase();
      const rawMn = String(w.mnemonic || '').trim();
      if (/^[0-9a-f]{64}$/.test(rawPriv)) {
        _sessionSecrets.set(addr, { private_key: rawPriv, mnemonic: rawMn, unlockedAt: Date.now() });
      }
      // UI v2's own wallet list (authoritative=true) overrides stale legacy Pro PIN vault flags when user switched to device encryption
      const hasExplicitV2Protection = authoritative && (_isV4Envelope(rawEnv) || Boolean(w.vaultEncrypted));
      map.set(addr, {
        address: addr,
        public_key: w.public_key || existing.public_key || '',
        deviceEncryptedEnvelope: hasExplicitV2Protection ? (_isV4Envelope(rawEnv) ? rawEnv : '') : validV4,
        vaultBundle: hasExplicitV2Protection ? (w.vaultEncrypted ? (w.vaultBundle || null) : null) : (w.vaultBundle || existing.vaultBundle || null),
        label: w.label || w.name || existing.label || '',
        primary_bns: w.primary_bns || existing.primary_bns || '',
        vaultEncrypted: hasExplicitV2Protection ? Boolean(w.vaultEncrypted) : Boolean(w.vaultEncrypted || existing.vaultEncrypted)
      });
    };

    let proActiveAddr = '';
    [PRO_ACTIVE_KEY, 'locktrace_wallet_v1', 'bct_wallet'].forEach((k) => {
      try {
        const raw = localStorage.getItem(k);
        if (raw) {
          const parsed = JSON.parse(raw);
          addWallet(parsed, false);
          if (k === PRO_ACTIVE_KEY && parsed && parsed.address) proActiveAddr = V2.normalizeAddr(parsed.address);
        }
      } catch (_e) { /* ignore */ }
    });

    [PRO_VAULT_KEY, 'locktrace_wallets_vault_v1', V2_WALLETS_KEY].forEach((k) => {
      try {
        const raw = localStorage.getItem(k);
        const arr = raw ? JSON.parse(raw) : [];
        const isV2Store = k === V2_WALLETS_KEY;
        if (Array.isArray(arr)) arr.forEach((item) => addWallet(item, isV2Store));
      } catch (_e) { /* ignore */ }
    });

    V2.state.wallets = Array.from(map.values());
    for (const entry of V2.state.wallets) {
      if (entry.vaultEncrypted) {
        entry.deviceEncryptedEnvelope = '';
        _sessionSecrets.delete(entry.address);
        _pendingLegacyEnvelopes.delete(entry.address);
      }
    }
    let savedActive = proActiveAddr;
    try { savedActive = V2.normalizeAddr(localStorage.getItem(V2_ACTIVE_KEY) || proActiveAddr); }
    catch (_err) { V2.toast?.('Wallet storage is unavailable.', true); }
    V2.state.wallet =
      V2.state.wallets.find((w) => w.address === savedActive) ||
      V2.state.wallets.find((w) => w.address === proActiveAddr) ||
      V2.state.wallets[0] ||
      null;

    // Immediately upgrade any legacy v3/v2 XOR or plaintext session keys to AES-GCM v4
    if (_pendingLegacyEnvelopes.size > 0 || _sessionSecrets.size > 0) {
      Promise.resolve().then(async () => {
        await V2.upgradeLegacyWalletsToV4();
        for (const w of V2.state.wallets) {
          if (!w.vaultEncrypted && !_isV4Envelope(w.deviceEncryptedEnvelope)) {
            const sec = _sessionSecrets.get(w.address);
            if (sec && (sec.private_key || sec.mnemonic)) {
              const envV4 = await V2.encryptDeviceEnvelopeV4({ private_key: sec.private_key, mnemonic: sec.mnemonic });
              if (_isV4Envelope(envV4)) {
                w.deviceEncryptedEnvelope = envV4;
                try {
                  _writeWalletList();
                } catch (_e) { /* ignore */ }
              }
            }
          }
        }
      }).catch(() => {});
    }
  };

  V2.saveWallet = async function saveWallet(walletObj, makeActive = true) {
    if (!walletObj?.address) throw new Error('Wallet address required.');
    const addr = V2.normalizeAddr(walletObj.address);
    const priv = String(walletObj.private_key || '').trim().replace(/^0x/i, '').toLowerCase();
    const mn = String(walletObj.mnemonic || '').trim();
    if (!walletObj.vaultEncrypted && (priv || mn)) {
      const encrypted = await V2.encryptDeviceEnvelopeV4({ private_key: priv, mnemonic: mn });
      if (!_isV4Envelope(encrypted)) throw new Error('Wallet encryption failed. Keep your recovery backup.');
      walletObj = { ...walletObj, deviceEncryptedEnvelope: encrypted };
    }
    const list = V2.state.wallets.filter((w) => w.address !== addr);
    const entry = _sanitizeWalletForStorage({
      address: addr,
      public_key: walletObj.public_key || '',
      deviceEncryptedEnvelope: walletObj.deviceEncryptedEnvelope || '',
      vaultBundle: walletObj.vaultBundle || null,
      vaultEncrypted: Boolean(walletObj.vaultEncrypted),
      label: walletObj.label || '',
      primary_bns: walletObj.primary_bns || ''
    });
    list.unshift(entry);
    try {
      _writeWalletList(list);
    } catch (_err) {
      throw new Error('Could not verify local wallet storage. Keep your recovery backup and retry.');
    }
    V2.state.wallets = list;
    if (priv) _sessionSecrets.set(addr, { private_key: priv, mnemonic: mn, unlockedAt: Date.now() });
    if (entry.deviceEncryptedEnvelope || entry.vaultEncrypted) _pendingLegacyEnvelopes.delete(addr);
    if (makeActive || V2.state.wallet?.address === addr) V2.setActiveWallet(addr);
  };

  let balanceGeneration = 0;
  let identityGeneration = 0;
  V2.setActiveWallet = function setActiveWallet(address) {
    const found = V2.state.wallets.find(w => w.address === V2.normalizeAddr(address));
    if (address && !found) return;
    ++balanceGeneration;
    ++identityGeneration;
    V2.state.wallet = found || null;
    V2.state.balance = null;
    V2.state.balanceUnits = null;
    try {
      if (found) localStorage.setItem(V2_ACTIVE_KEY, found.address);
      else localStorage.removeItem(V2_ACTIVE_KEY);
    } catch (_err) {
      V2.toast?.('Active wallet selection could not be saved.', true);
    }
    V2.syncBalance();
    if (found) return V2.refreshBalance(true);
  };

  V2.removeWallet = function removeWallet(address) {
    const norm = V2.normalizeAddr(address);
    try {
      localStorage.removeItem('v2.recipients.' + norm);
      localStorage.removeItem('v2.alerts.' + norm);
      localStorage.removeItem('v2.samples.' + norm);
      localStorage.removeItem('v2.pendingBurn.' + norm);
      const prefix = 'v2.history.' + norm + ':';
      Object.keys(localStorage).filter(k => k.startsWith(prefix)).forEach(k => localStorage.removeItem(k));
      [PRO_ACTIVE_KEY, 'locktrace_wallet_v1', 'bct_wallet'].forEach((k) => {
        try {
          const raw = localStorage.getItem(k);
          if (!raw) return;
          const parsed = JSON.parse(raw);
          const cand = typeof parsed === 'string' ? parsed : parsed?.address;
          if (V2.normalizeAddr(cand) === norm) localStorage.removeItem(k);
        } catch (_e) { /* ignore malformed legacy slot */ }
      });
      [PRO_VAULT_KEY, 'locktrace_wallets_vault_v1'].forEach((k) => {
        try {
          const raw = localStorage.getItem(k);
          if (!raw) return;
          const arr = JSON.parse(raw);
          if (!Array.isArray(arr)) return;
          const next = arr.filter((w) => V2.normalizeAddr(typeof w === 'string' ? w : w?.address) !== norm);
          if (next.length !== arr.length) localStorage.setItem(k, JSON.stringify(next));
        } catch (_e) { /* ignore malformed legacy vault list */ }
      });
    } catch (_) { /* Storage may be disabled. */ }
    const remaining = V2.state.wallets.filter(w => w.address !== norm);
    _writeWalletList(remaining);
    V2.state.wallets = remaining;
    _sessionSecrets.delete(norm);
    _pendingLegacyEnvelopes.delete(norm);
    if (V2.state.wallet?.address === norm) V2.setActiveWallet(remaining[0]?.address || '');
    else {
      try {
        if (V2.normalizeAddr(localStorage.getItem(V2_ACTIVE_KEY)) === norm) {
          if (V2.state.wallet?.address) localStorage.setItem(V2_ACTIVE_KEY, V2.state.wallet.address);
          else localStorage.removeItem(V2_ACTIVE_KEY);
        }
      } catch (_) {}
    }
  };

  /* ── Live Network Heartbeat ── */
  V2.syncNetworkBadge = function syncNetworkBadge() {
    const pill = document.getElementById('v2-net-pill');
    const mobDot = document.getElementById('v2-mobile-net-dot');
    const deskDot = document.getElementById('v2-desktop-net-dot');
    const mobSecBtn = document.getElementById('v2-mobile-sec-btn');
    const deskSecBtn = document.getElementById('v2-desktop-sec-btn');
    const mobVer = document.getElementById('v2-mobile-ver-text');
    const deskVer = document.getElementById('v2-desktop-ver-text');
    const online = V2.state.netOnline;
    const h = V2.state.netHeight;
    const health = V2.state.health || {};
    const ver = String(health.version || V2.state.protocolVersion || '2.40.0');
    const historical = V2.isHistoricalOnly(health);
    const verLabel = ver.startsWith('v') ? ver : ('v' + ver);
    const verified = Boolean(online && global.isSecureContext && health.frontend_verified === true && health.uiv2_verified === true && !health.frontend_dev_mode &&
      health.chain_valid === true && ((health.solvency_ok === true && health.status === 'healthy') || historical));

    const degraded = online && health.status === 'degraded' && !historical;
    if (mobVer) mobVer.textContent = degraded ? 'Degraded' : verLabel;
    if (deskVer) deskVer.textContent = degraded ? 'Degraded' : verLabel;
    if (pill) {
      pill.className = 'v2-net-pill ' + (online ? 'online' : 'offline');
      pill.classList.toggle('degraded', degraded);
      pill.textContent = degraded ? 'Mainnet · Degraded' : online ? ('Mainnet · #' + (h != null ? V2.fmtNum(h, 0) : '—')) : 'Connecting…';
    }
    [mobDot, deskDot].forEach((dot) => {
      if (!dot) return;
      dot.className = 'v2-wallet-dot ' + (!online ? 'offline' : degraded ? 'degraded' : '');
    });
    V2.syncReadOnlyBanner(online, health, historical);
    [mobSecBtn, deskSecBtn].forEach((btn) => {
      if (!btn) return;
      btn.classList.toggle('verified', verified);
      btn.title = verified
        ? ((historical ? 'Historical ledger exception · ' : '') + 'Classic, UI v2 and chain verified · MainNet #' + (h != null ? h : '—') + ' — Tap to inspect')
        : (online ? ('MainNet #' + (h != null ? h : '—') + ' — Tap to verify security') : 'Connecting — Tap to inspect security');
    });
  };

  /* Persistent read-only notice: writes are blocked by requireLiveChain(), so say so up front
     instead of letting users fill forms that fail with a one-second toast. */
  V2.syncReadOnlyBanner = function syncReadOnlyBanner(online, health, historical) {
    const h = health || {};
    const healthKnown = Boolean(h.status);
    const writable = online === true && h.chain_valid === true &&
      ((h.status === 'healthy' && h.solvency_ok === true) || historical);
    const offline = online === false;
    const readOnly = offline || (healthKnown && !writable);
    if (!document.documentElement) return;
    document.documentElement.classList.toggle('v2-readonly', readOnly);
    let banner = document.getElementById('v2-readonly-banner');
    if (!readOnly) {
      if (banner) banner.remove();
      return;
    }
    if (!banner) {
      banner = document.createElement('div');
      banner.id = 'v2-readonly-banner';
      banner.className = 'v2-callout warn v2-readonly-banner';
      banner.setAttribute('role', 'status');
      const ic = document.createElement('span');
      ic.className = 'material-symbols-outlined';
      const txt = document.createElement('div');
      banner.append(ic, txt);
      const main = document.getElementById('v2-main');
      const view = document.getElementById('v2-view');
      if (main && view?.parentNode === main) main.insertBefore(banner, view);
    }
    banner.querySelector('.material-symbols-outlined').textContent = offline ? 'wifi_off' : 'cloud_off';
    banner.querySelector('div').innerHTML = offline
      ? '<strong>You are offline.</strong> Balances may be out of date and signing is paused until the connection returns.'
      : '<strong>Read-only mode.</strong> The network is reporting a degraded state, so sending, posting and wallet creation are paused. Actions resume when the network checks pass.';
  };

  let networkGeneration = 0;
  global.addEventListener?.('offline', () => {
    ++networkGeneration;
    ++balanceGeneration;
    _cache.clear();
    _inflight.clear();
    V2.state.netOnline = false;
    V2.state.health = V2.state.priceUsd = null;
    V2.state.balance = V2.state.balanceUnits = null;
    V2.syncNetworkBadge();
    V2.syncBalance();
    document.getElementById('v2-history-status')?.dispatchEvent(new Event('offline'));
  });

  V2.refreshNetwork = async function refreshNetwork(force = false) {
    const generation = ++networkGeneration;
    try {
      const [statsRes, priceRes, healthRes] = await Promise.all([
        V2.apiGet('/api/v1/stats', { ttl: 10000, force }).catch(() => null),
        V2.apiGet('/api/v1/market/price', { ttl: 20000, force }).catch(() => null),
        V2.apiGet('/api/v1/health', { ttl: 15000, force }).catch(() => null)
      ]);
      if (generation !== networkGeneration) return V2.state.stats;
      V2.state.health = null;
      V2.state.priceUsd = null;
      const st = statsRes && (statsRes.data || statsRes);
      if (st && typeof st.total_blocks !== 'undefined') {
        V2.state.stats = st;
        V2.state.netOnline = true;
        V2.state.netHeight = st.total_blocks;
      } else {
        V2.state.netOnline = false;
      }
      const hl = healthRes && (healthRes.data || healthRes);
      if (hl && (hl.version || hl.status)) {
        V2.state.health = hl;
        if (hl.version) V2.state.protocolVersion = String(hl.version);
      }
      const p = priceRes && (priceRes.data || priceRes);
      if (p && p.price_available !== false && (p.price_usd || p.usd || p.price)) {
        V2.state.priceUsd = Number(p.price_usd || p.usd || p.price);
      }
    } catch (_e) {
      V2.state.netOnline = false;
    }
    V2.syncNetworkBadge();
    V2.syncBalance();
    return V2.state.stats;
  };

  async function refreshIdentity(wallet, force) {
    const id = ++identityGeneration;
    const path = encodeURIComponent(wallet.address);
    const options = { ttl: 300000, force };
    const [names, profile] = await Promise.all([
      V2.apiGet('/api/v1/bns/lookup/' + path, options).catch(err => err.status === 404 ? {} : null),
      V2.apiGet('/api/v1/profile/' + path, options).catch(() => null)
    ]);
    if (id !== identityGeneration || wallet !== V2.state.wallet) return;
    const bns = names?.data || names;
    if (bns) wallet.primary_bns = bns.primary_name || bns.name || '';
    const pd = profile?.data || profile;
    if (pd) {
      wallet.avatar_url = V2.safeAvatarUrl(pd.avatar_url || pd.avatar?.image_url || '');
      wallet.avatar_bg = V2.safeColor(pd.avatar?.bg_color, '');
    }
    V2.syncWalletChrome?.();
  }

  V2.refreshBalance = async function refreshBalance(force = false) {
    const wallet = V2.state.wallet;
    const id = ++balanceGeneration;
    if (!wallet?.address) {
      V2.state.balance = null;
      V2.state.balanceUnits = null;
      V2.syncBalance();
      return null;
    }
    const addr = V2.normalizeAddr(wallet.address);
    void refreshIdentity(wallet, force);
    try {
      const res = await V2.apiGet('/api/v1/balance/' + encodeURIComponent(addr), { ttl: 8000, force });
      if (id !== balanceGeneration || wallet !== V2.state.wallet) return null;
      const d = res.data || res;
      if (V2.normalizeAddr(d.address) !== addr || !Number.isFinite(d.balance) || d.balance < 0) {
        throw new Error('Invalid balance response');
      }
      if (d.balance_units != null && !/^\d{1,21}$/.test(d.balance_units)) throw new Error('Invalid atomic balance');
      V2.state.balanceUnits = d.balance_units == null ? null : String(d.balance_units);
      V2.state.balance = d.balance;
      saveObservation(addr,V2.state.balanceUnits);
      wallet.is_burned = Boolean(d.is_burned);
      wallet.nonce = d.nonce;
      V2.syncBalance();
      return d;
    } catch (_err) {
      if (id === balanceGeneration && wallet === V2.state.wallet) {
        V2.state.balance = null;
        V2.state.balanceUnits = null;
        V2.syncBalance();
      }
      return null;
    }
  };

  let _pollTimer = null;
  let _heartbeatVisBound = false;
  V2.startNetworkHeartbeat = function startNetworkHeartbeat() {
    if (_pollTimer) return;
    V2.refreshNetwork();
    if (V2.state.wallet) V2.refreshBalance();
    _pollTimer = setInterval(() => {
      if (document.visibilityState !== 'visible') return;
      V2.refreshNetwork();
      if (V2.state.wallet) V2.refreshBalance();
    }, 20000);
    if (!_heartbeatVisBound) {
      _heartbeatVisBound = true;
      document.addEventListener('visibilitychange', () => {
        if (document.visibilityState !== 'visible') return;
        V2.refreshNetwork();
        if (V2.state.wallet) V2.refreshBalance();
      });
    }
  };
})(window);
