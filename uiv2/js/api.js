/* ==========================================================================
   LockTrace UI v2 — Optimized Live Network Client, Caching & Wallet Sync
   Zero Mock Data: 100% live /api/v1/* data with SWR cache + heartbeat.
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
    deferredInstallPrompt: null
  };

  /* ── In-Memory SWR Cache & In-Flight Request Deduplication ── */
  const _cache = new Map();     // key -> { ts, data }
  const _inflight = new Map();  // key -> Promise

  V2.clearCache = function clearCache(prefix = '') {
    if (!prefix) {
      _cache.clear();
      return;
    }
    for (const k of _cache.keys()) {
      if (k.startsWith(prefix)) _cache.delete(k);
    }
  };

  /* ── Resolve Custom RPC Base if configured in Pro Mode ── */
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

  /* ── Safe HTML Escaping ── */
  V2.esc = function esc(val) {
    return String(val == null ? '' : val)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#39;');
  };

  /* ── Smart Payload Unwrapper for LockTrace { success, data: { <key>: [...] } } ── */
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

  /* ── Formatters ── */
  V2.shortAddr = function shortAddr(addr, left = 8, right = 6) {
    const s = String(addr || '').trim();
    if (!s) return '—';
    if (s.length <= left + right + 3) return s;
    return s.slice(0, left) + '…' + s.slice(-right);
  };

  V2.fmtNum = function fmtNum(n, maxFrac = 4) {
    const num = Number(n);
    if (!Number.isFinite(num)) return '0';
    return num.toLocaleString('tr-TR', { maximumFractionDigits: maxFrac });
  };

  V2.fmtBct = function fmtBct(n) {
    return V2.fmtNum(n, 4) + ' BCT';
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
    if (!Number.isFinite(ms)) {
      ms = Date.parse(ts);
    } else if (ms < 1e12) {
      ms *= 1000;
    }
    if (!Number.isFinite(ms)) return '—';
    const diff = Math.max(0, Math.floor((Date.now() - ms) / 1000));
    if (diff < 60) return diff + ' sn önce';
    if (diff < 3600) return Math.floor(diff / 60) + ' dk önce';
    if (diff < 86400) return Math.floor(diff / 3600) + ' sa önce';
    return Math.floor(diff / 86400) + ' gün önce';
  };

  /* ── Skeleton Loader HTML ── */
  V2.skeletonRows = function skeletonRows(count = 4) {
    return Array.from({ length: count }, () => '<div class="v2-skel"></div>').join('');
  };

  /* ── Toast & Clipboard ── */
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
    }, 3000);
  };

  V2.copyText = async function copyText(text, label = 'Kopyalandı') {
    try {
      await navigator.clipboard.writeText(String(text || ''));
      V2.toast(label);
    } catch (_e) {
      V2.toast('Kopyalama başarısız', true);
    }
  };

  /* ── Optimized Live API Helpers (Deduplicated + TTL Cache + Timeout) ── */
  V2.apiGet = async function apiGet(path, opts = {}) {
    const ttl = typeof opts.ttl === 'number' ? opts.ttl : 12000;
    const force = Boolean(opts.force);
    const url = V2.getApiBase() + path;

    if (!force && ttl > 0 && _cache.has(url)) {
      const hit = _cache.get(url);
      if (Date.now() - hit.ts < ttl) {
        return hit.data;
      }
    }

    if (!force && _inflight.has(url)) {
      return _inflight.get(url);
    }

    const reqPromise = (async () => {
      const ctrl = typeof AbortController !== 'undefined' ? new AbortController() : null;
      const timer = ctrl ? setTimeout(() => ctrl.abort(), opts.timeout || 15000) : null;
      try {
        const res = await fetch(url, {
          method: 'GET',
          headers: { Accept: 'application/json' },
          cache: 'no-store',
          signal: ctrl ? ctrl.signal : undefined
        });
        const data = await res.json().catch(() => ({}));
        if (!res.ok && data.success !== false) {
          throw new Error(data.message || data.error || ('HTTP ' + res.status));
        }
        if (ttl > 0) _cache.set(url, { ts: Date.now(), data });
        return data;
      } finally {
        if (timer) clearTimeout(timer);
        _inflight.delete(url);
      }
    })();

    _inflight.set(url, reqPromise);
    return reqPromise;
  };

  V2.apiPost = async function apiPost(path, payload) {
    const url = V2.getApiBase() + path;
    const res = await fetch(url, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        Accept: 'application/json'
      },
      body: JSON.stringify(payload || {})
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok && data.success !== false) {
      throw new Error(data.message || data.error || ('HTTP ' + res.status));
    }
    V2.clearCache();
    return data;
  };

  /* ── Non-Custodial Security Layer: IndexedDB v4 AES-256-GCM + PBKDF2-600k PIN Vault ── */
  const _sessionSecrets = new Map(); // address -> { private_key, mnemonic, unlockedAt }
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

  V2.encryptSecretsWithPin = async function encryptSecretsWithPin(secretsObj, pin) {
    const salt = global.crypto.getRandomValues(new Uint8Array(16));
    const iv = global.crypto.getRandomValues(new Uint8Array(12));
    const key = await V2.deriveAesKeyFromPin(pin, salt, PIN_VAULT_KDF_ITERATIONS);
    const pt = new TextEncoder().encode(JSON.stringify(secretsObj));
    try {
      const ctBuf = await global.crypto.subtle.encrypt({ name: 'AES-GCM', iv }, key, pt);
      return {
        v: 2,
        iterations: PIN_VAULT_KDF_ITERATIONS,
        saltHex: _bytesToHex(salt),
        ivHex: _bytesToHex(iv),
        cipherHex: _bytesToHex(new Uint8Array(ctBuf))
      };
    } finally {
      pt.fill(0);
    }
  };

  V2.decryptSecretsWithPin = async function decryptSecretsWithPin(vaultBundle, pin) {
    if (!vaultBundle || !vaultBundle.saltHex || !vaultBundle.ivHex || !vaultBundle.cipherHex) {
      throw new Error('Geçersiz kasa verisi.');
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

  V2.lockSessionVault = function lockSessionVault() {
    _sessionSecrets.clear();
    if (V2.state.wallet) {
      V2.state.wallet.private_key = '';
      V2.state.wallet.mnemonic = '';
    }
    V2.toast('Kasa kilitlendi — oturum anahtarları bellekten silindi.');
  };

  V2.isVaultUnlockedInMemory = function isVaultUnlockedInMemory(address) {
    if (!address) return false;
    const s = _sessionSecrets.get(String(address));
    return Boolean(s && s.private_key);
  };

  V2.resolvePrivateKey = async function resolvePrivateKey(w) {
    if (!w || !w.address) return '';
    // 1. Check in-memory session cache first
    const cached = _sessionSecrets.get(w.address);
    if (cached && /^[0-9a-f]{64}$/i.test(cached.private_key || '')) {
      return cached.private_key.toLowerCase();
    }

    // 2. Direct in-memory private_key
    let priv = String(w.private_key || '').trim().replace(/^0x/i, '');
    if (/^[0-9a-f]{64}$/i.test(priv)) {
      _sessionSecrets.set(w.address, { private_key: priv.toLowerCase(), mnemonic: w.mnemonic || '', unlockedAt: Date.now() });
      return priv.toLowerCase();
    }

    // 3. Device AES-GCM v4 envelope (auto-unlock without PIN)
    if (w.deviceEncryptedEnvelope && !w.vaultEncrypted) {
      try {
        const sec = await V2.unlockDeviceEnvelopeV4(w.deviceEncryptedEnvelope);
        if (sec) {
          let p = String(sec.private_key || '').trim().replace(/^0x/i, '');
          if (!/^[0-9a-f]{64}$/i.test(p) && sec.mnemonic) {
            const d = V2.deriveWalletFromMnemonic(sec.mnemonic);
            p = d.private_key;
            if (!w.public_key) w.public_key = d.public_key;
          }
          if (/^[0-9a-f]{64}$/i.test(p)) {
            _sessionSecrets.set(w.address, { private_key: p.toLowerCase(), mnemonic: sec.mnemonic || '', unlockedAt: Date.now() });
            return p.toLowerCase();
          }
        }
      } catch (_e) { /* fallthrough */ }
    }

    // 4. PIN-Protected Vault (Pro Mode PBKDF2-600k + AES-256-GCM)
    if (w.vaultEncrypted && w.vaultBundle && typeof V2.promptVaultPinUnlock === 'function') {
      const sec = await V2.promptVaultPinUnlock(w);
      if (sec) {
        let p = String(sec.private_key || '').trim().replace(/^0x/i, '');
        if (!/^[0-9a-f]{64}$/i.test(p) && sec.mnemonic) {
          const d = V2.deriveWalletFromMnemonic(sec.mnemonic);
          p = d.private_key;
          if (!w.public_key) w.public_key = d.public_key;
        }
        if (/^[0-9a-f]{64}$/i.test(p)) {
          _sessionSecrets.set(w.address, { private_key: p.toLowerCase(), mnemonic: sec.mnemonic || '', unlockedAt: Date.now() });
          return p.toLowerCase();
        }
      }
    }

    // 5. Fallback mnemonic in memory
    if (w.mnemonic) {
      try {
        const d = V2.deriveWalletFromMnemonic(w.mnemonic);
        _sessionSecrets.set(w.address, { private_key: d.private_key, mnemonic: w.mnemonic, unlockedAt: Date.now() });
        if (!w.public_key) w.public_key = d.public_key;
        return d.private_key;
      } catch (_e) { /* fallthrough */ }
    }
    return '';
  };

  V2.ensureHtml5Qrcode = function ensureHtml5Qrcode() {
    if (typeof global.Html5Qrcode !== 'undefined') return Promise.resolve(global.Html5Qrcode);
    return new Promise((resolve, reject) => {
      const s = document.createElement('script');
      s.src = '/vendor/html5-qrcode.min.js';
      s.onload = () => resolve(global.Html5Qrcode);
      s.onerror = () => reject(new Error('QR kamera modülü yüklenemedi.'));
      document.head.appendChild(s);
    });
  };

  V2.signAction = async function signAction(canonicalPayload, requireNonce = true) {
    const w = V2.state.wallet;
    if (!w || !w.address) {
      throw new Error('Bu işlem için önce bir cüzdan bağlayın.');
    }
    const privRaw = await V2.resolvePrivateKey(w);
    if (!privRaw || privRaw.length !== 64) {
      throw new Error('İmzalama anahtarı kilitli. Cüzdanınızı 12 kelime ile içe aktarın veya Pro Modda kilidini açın.');
    }
    if (!global.ethers || !global.ethers.SigningKey) {
      throw new Error('Kriptografik imzalama kütüphanesi yüklenemedi.');
    }

    let nonce = 0;
    if (requireNonce) {
      const balRes = await V2.apiGet('/api/v1/balance/' + encodeURIComponent(w.address), { force: true, ttl: 0 });
      const d = balRes.data || balRes;
      nonce = Number(d.nonce ?? 0);
    }

    const timestamp = Math.floor(Date.now() / 1000);
    const signedStr = requireNonce
      ? `${canonicalPayload}:${timestamp}:${nonce}`
      : `${canonicalPayload}:${timestamp}`;

    const digest = global.ethers.sha256(global.ethers.toUtf8Bytes(signedStr));
    const sk = new global.ethers.SigningKey('0x' + privRaw);
    const sig = sk.sign(digest);
    const signature = sig.r.replace(/^0x/, '') + sig.s.replace(/^0x/, '');
    const public_key = (w.public_key || sk.publicKey.replace(/^0x04/, '').replace(/^0x/, '')).trim();

    return {
      public_key,
      signature,
      timestamp,
      ...(requireNonce ? { nonce } : {})
    };
  };

  /* ── Client-Side Non-Custodial Key Derivation & Human-Challenge PoW ── */
  V2.deriveWalletFromPrivateKey = function deriveWalletFromPrivateKey(privHex) {
    if (!global.ethers || !global.ethers.SigningKey) {
      throw new Error('Kriptografik kütüphane henüz yüklenmedi.');
    }
    const clean = String(privHex || '').trim().replace(/^0x/i, '').toLowerCase();
    if (!/^[0-9a-f]{64}$/.test(clean)) {
      throw new Error('Geçersiz özel anahtar (64 karakter hex gerekli).');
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
      throw new Error('Kriptografik kütüphane henüz yüklenmedi.');
    }
    const norm = String(phrase || '').normalize('NFKD').toLowerCase().trim().replace(/\s+/g, ' ');
    const words = norm.split(' ').filter(Boolean);
    if (words.length < 12) {
      throw new Error('En az 12 kelimelik kurtarma ifadesi girin.');
    }
    const mn = global.ethers.Mnemonic.fromPhrase(norm);
    const seedHex = mn.computeSeed().replace(/^0x/i, '');
    const privHex = seedHex.slice(0, 64);
    return { ...V2.deriveWalletFromPrivateKey(privHex), mnemonic: norm };
  };

  V2.generateMnemonic = function generateMnemonic() {
    if (!global.ethers || !global.ethers.Mnemonic) {
      throw new Error('Kriptografik kütüphane henüz yüklenmedi.');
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
      if (nonce % 400 === 399) {
        await new Promise((r) => setTimeout(r, 0));
      }
    }
    throw new Error('İnsan doğrulaması zaman aşımına uğradı.');
  };

  /* ── Wallet Storage Compatibility (Exact Pro Mode Keys + v2 List) ── */
  const PRO_ACTIVE_KEY = 'locktrace_active_wallet_v2';
  const PRO_VAULT_KEY = 'locktrace_saved_wallets_v1';
  const V2_WALLETS_KEY = 'locktrace_uiv2_wallets_v1';
  const V2_ACTIVE_KEY = 'locktrace_uiv2_active_v1';

  V2.loadWallets = function loadWallets() {
    const map = new Map();
    const addWallet = (w) => {
      if (!w || !w.address) return;
      const addr = String(w.address).trim();
      if (!addr) return;
      const existing = map.get(addr) || {};
      map.set(addr, {
        address: addr,
        public_key: w.public_key || existing.public_key || '',
        private_key: w.private_key || existing.private_key || '',
        mnemonic: w.mnemonic || existing.mnemonic || '',
        deviceEncryptedEnvelope: w.deviceEncryptedEnvelope || existing.deviceEncryptedEnvelope || '',
        vaultBundle: w.vaultBundle || existing.vaultBundle || null,
        label: w.label || w.name || existing.label || '',
        primary_bns: w.primary_bns || existing.primary_bns || '',
        vaultEncrypted: Boolean(w.vaultEncrypted || existing.vaultEncrypted)
      });
    };

    let proActiveAddr = '';
    [PRO_ACTIVE_KEY, 'locktrace_wallet_v1', 'bct_wallet'].forEach((k) => {
      try {
        const raw = localStorage.getItem(k);
        if (raw) {
          const parsed = JSON.parse(raw);
          addWallet(parsed);
          if (k === PRO_ACTIVE_KEY && parsed && parsed.address) proActiveAddr = String(parsed.address).trim();
        }
      } catch (_e) { /* ignore */ }
    });

    [PRO_VAULT_KEY, 'locktrace_wallets_vault_v1', V2_WALLETS_KEY].forEach((k) => {
      try {
        const raw = localStorage.getItem(k);
        const arr = raw ? JSON.parse(raw) : [];
        if (Array.isArray(arr)) arr.forEach(addWallet);
      } catch (_e) { /* ignore */ }
    });

    V2.state.wallets = Array.from(map.values());
    const savedActive = localStorage.getItem(V2_ACTIVE_KEY) || proActiveAddr;
    V2.state.wallet =
      V2.state.wallets.find((w) => w.address === savedActive) ||
      V2.state.wallets.find((w) => w.address === proActiveAddr) ||
      V2.state.wallets[0] ||
      null;
  };

  V2.saveWallet = function saveWallet(walletObj, makeActive = true) {
    if (!walletObj || !walletObj.address) return;
    const addr = String(walletObj.address).trim();
    const priv = String(walletObj.private_key || '').trim().replace(/^0x/i, '').toLowerCase();
    const mn = String(walletObj.mnemonic || '').trim();
    if (/^[0-9a-f]{64}$/.test(priv)) {
      _sessionSecrets.set(addr, { private_key: priv, mnemonic: mn, unlockedAt: Date.now() });
    }

    const list = V2.state.wallets.filter((w) => w.address !== addr);
    // Security: NEVER persist plaintext private_key or mnemonic in localStorage
    const entry = {
      address: addr,
      public_key: walletObj.public_key || '',
      deviceEncryptedEnvelope: walletObj.deviceEncryptedEnvelope || '',
      vaultBundle: walletObj.vaultBundle || null,
      vaultEncrypted: Boolean(walletObj.vaultEncrypted),
      label: walletObj.label || '',
      primary_bns: walletObj.primary_bns || ''
    };
    list.unshift(entry);
    V2.state.wallets = list;
    const persistSafe = () => {
      try {
        const sanitized = V2.state.wallets.map((w) => ({
          address: w.address,
          public_key: w.public_key || '',
          deviceEncryptedEnvelope: w.deviceEncryptedEnvelope || '',
          vaultBundle: w.vaultBundle || null,
          vaultEncrypted: Boolean(w.vaultEncrypted),
          label: w.label || '',
          primary_bns: w.primary_bns || ''
        }));
        localStorage.setItem(V2_WALLETS_KEY, JSON.stringify(sanitized));
        if (makeActive) {
          V2.state.wallet = entry;
          localStorage.setItem(V2_ACTIVE_KEY, addr);
        }
      } catch (_e) { /* ignore */ }
    };
    persistSafe();
    if (!entry.vaultEncrypted && (/^[0-9a-f]{64}$/.test(priv) || mn)) {
      V2.encryptDeviceEnvelopeV4({ private_key: priv, mnemonic: mn }).then((env) => {
        if (env) {
          entry.deviceEncryptedEnvelope = env;
          persistSafe();
        }
      }).catch(() => {});
    }
    if (typeof V2.syncWalletChrome === 'function') V2.syncWalletChrome();
  };

  V2.setActiveWallet = function setActiveWallet(address) {
    const found = V2.state.wallets.find((w) => w.address === address);
    if (!found) return;
    V2.state.wallet = found;
    V2.state.balance = null;
    try { localStorage.setItem(V2_ACTIVE_KEY, found.address); } catch (_e) { /* ignore */ }
    if (typeof V2.syncWalletChrome === 'function') V2.syncWalletChrome();
  };

  V2.removeWallet = function removeWallet(address) {
    V2.state.wallets = V2.state.wallets.filter((w) => w.address !== address);
    if (V2.state.wallet && V2.state.wallet.address === address) {
      V2.state.wallet = V2.state.wallets[0] || null;
    }
    try {
      localStorage.setItem(V2_WALLETS_KEY, JSON.stringify(V2.state.wallets));
      if (V2.state.wallet) localStorage.setItem(V2_ACTIVE_KEY, V2.state.wallet.address);
      else localStorage.removeItem(V2_ACTIVE_KEY);
    } catch (_e) { /* ignore */ }
    if (typeof V2.syncWalletChrome === 'function') V2.syncWalletChrome();
  };

  /* ── Live Network Sync & Heartbeat ── */
  V2.syncNetworkBadge = function syncNetworkBadge() {
    const pill = document.getElementById('v2-net-pill');
    const mobDot = document.getElementById('v2-mobile-net-dot');
    const online = V2.state.netOnline;
    const h = V2.state.netHeight;
    if (pill) {
      pill.className = 'v2-net-pill ' + (online ? 'online' : 'offline');
      pill.textContent = online
        ? ('Mainnet · #' + (h != null ? V2.fmtNum(h, 0) : '—'))
        : 'Ağa bağlanıyor…';
    }
    if (mobDot) {
      mobDot.className = 'v2-wallet-dot ' + (online ? '' : 'offline');
      mobDot.title = online ? ('Mainnet #' + h) : 'Bağlantı bekleniyor';
    }
  };

  V2.refreshNetwork = async function refreshNetwork(force = false) {
    try {
      const [statsRes, priceRes] = await Promise.all([
        V2.apiGet('/api/v1/stats', { ttl: 10000, force }).catch(() => null),
        V2.apiGet('/api/v1/market/price', { ttl: 20000, force }).catch(() => null)
      ]);
      const st = statsRes && (statsRes.data || statsRes);
      if (st && typeof st.total_blocks !== 'undefined') {
        V2.state.stats = st;
        V2.state.netOnline = true;
        V2.state.netHeight = st.total_blocks;
      } else {
        V2.state.netOnline = false;
      }

      const p = priceRes && (priceRes.data || priceRes);
      if (p && (p.price_usd || p.usd || p.price)) {
        V2.state.priceUsd = Number(p.price_usd || p.usd || p.price);
      }
    } catch (_e) {
      V2.state.netOnline = false;
    }
    V2.syncNetworkBadge();
    return V2.state.stats;
  };

  V2.refreshBalance = async function refreshBalance(force = false) {
    if (!V2.state.wallet || !V2.state.wallet.address) {
      V2.state.balance = null;
      return null;
    }
    try {
      const addr = V2.state.wallet.address;
      const [res, bnsRes] = await Promise.all([
        V2.apiGet('/api/v1/balance/' + encodeURIComponent(addr), { ttl: 8000, force }),
        V2.apiGet('/api/v1/bns/lookup/' + encodeURIComponent(addr), { ttl: 30000, force }).catch(() => null)
      ]);
      const d = res.data || res;
      V2.state.balance = Number(d.balance ?? 0);
      V2.state.wallet.is_burned = Boolean(d.is_burned);
      V2.state.wallet.nonce = Number(d.nonce ?? 0);
      const bnsData = bnsRes && (bnsRes.data || bnsRes);
      if (bnsData && (bnsData.primary_name || bnsData.name)) {
        V2.state.wallet.primary_bns = bnsData.primary_name || bnsData.name;
      }
      if (typeof V2.syncWalletChrome === 'function') V2.syncWalletChrome();
      return d;
    } catch (_e) {
      return null;
    }
  };

  /* ── Battery-Friendly Live Polling (Only when tab is visible) ── */
  let _pollTimer = null;
  V2.startNetworkHeartbeat = function startNetworkHeartbeat() {
    if (_pollTimer) return;
    V2.refreshNetwork(true);
    if (V2.state.wallet) V2.refreshBalance(true);
    _pollTimer = setInterval(() => {
      if (document.visibilityState !== 'visible') return;
      V2.refreshNetwork(true);
      if (V2.state.wallet) V2.refreshBalance(true);
    }, 20000);
  };
})(window);
