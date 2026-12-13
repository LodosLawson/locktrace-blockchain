/* ==========================================================================
   LockTrace UI v2 — Live API Client, Wallet Session & Utilities
   Zero Mock Data: Every call hits real on-chain /api/v1/* endpoints.
   ========================================================================== */

(function (global) {
  'use strict';

  const V2 = (global.LTv2 = global.LTv2 || {});

  V2.state = {
    page: 'wallet',
    stats: null,
    priceUsd: null,
    wallet: null,       // { address, public_key, private_key?, mnemonic?, label?, primary_bns? }
    wallets: [],
    balance: null,
    deferredInstallPrompt: null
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
    }, 3200);
  };

  V2.copyText = async function copyText(text, label = 'Kopyalandı') {
    try {
      await navigator.clipboard.writeText(String(text || ''));
      V2.toast(label);
    } catch (_e) {
      V2.toast('Kopyalama başarısız', true);
    }
  };

  /* ── Live API Helpers ── */
  V2.apiGet = async function apiGet(path) {
    const res = await fetch(path, {
      method: 'GET',
      headers: { Accept: 'application/json' },
      cache: 'no-store'
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok && data.success !== false) {
      throw new Error(data.message || data.error || ('HTTP ' + res.status));
    }
    return data;
  };

  V2.apiPost = async function apiPost(path, payload) {
    const res = await fetch(path, {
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
    return data;
  };

  /* ── Wallet Storage Compatibility (Reads Classic LockTrace Vault + v2 List) ── */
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
        label: w.label || w.name || existing.label || '',
        primary_bns: w.primary_bns || existing.primary_bns || ''
      });
    };

    // 1. Read classic LockTrace localStorage keys if present
    ['locktrace_wallet_v1', 'bct_wallet', 'locktrace_active_wallet'].forEach((k) => {
      try {
        const raw = localStorage.getItem(k);
        if (raw) addWallet(JSON.parse(raw));
      } catch (_e) { /* ignore */ }
    });
    ['locktrace_wallets_vault_v1', 'locktrace_wallets_v1', V2_WALLETS_KEY].forEach((k) => {
      try {
        const raw = localStorage.getItem(k);
        const arr = raw ? JSON.parse(raw) : [];
        if (Array.isArray(arr)) arr.forEach(addWallet);
      } catch (_e) { /* ignore */ }
    });

    V2.state.wallets = Array.from(map.values());
    const savedActive = localStorage.getItem(V2_ACTIVE_KEY);
    V2.state.wallet =
      V2.state.wallets.find((w) => w.address === savedActive) ||
      V2.state.wallets[0] ||
      null;
  };

  V2.saveWallet = function saveWallet(walletObj, makeActive = true) {
    if (!walletObj || !walletObj.address) return;
    const addr = String(walletObj.address).trim();
    const list = V2.state.wallets.filter((w) => w.address !== addr);
    const entry = {
      address: addr,
      public_key: walletObj.public_key || '',
      private_key: walletObj.private_key || '',
      mnemonic: walletObj.mnemonic || '',
      label: walletObj.label || '',
      primary_bns: walletObj.primary_bns || ''
    };
    list.unshift(entry);
    V2.state.wallets = list;
    try {
      localStorage.setItem(V2_WALLETS_KEY, JSON.stringify(list));
      if (makeActive) {
        V2.state.wallet = entry;
        localStorage.setItem(V2_ACTIVE_KEY, addr);
      }
    } catch (_e) { /* ignore */ }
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

  /* ── Shared Live Stats & Price Refresh ── */
  V2.refreshNetwork = async function refreshNetwork() {
    try {
      const [statsRes, priceRes] = await Promise.all([
        V2.apiGet('/api/v1/stats').catch(() => null),
        V2.apiGet('/api/v1/market/price').catch(() => null)
      ]);
      if (statsRes && statsRes.data) V2.state.stats = statsRes.data;
      else if (statsRes && typeof statsRes.blocks !== 'undefined') V2.state.stats = statsRes;

      const p = priceRes && (priceRes.data || priceRes);
      if (p && (p.price_usd || p.usd || p.price)) {
        V2.state.priceUsd = Number(p.price_usd || p.usd || p.price);
      }
    } catch (_e) { /* silent */ }
  };

  V2.refreshBalance = async function refreshBalance() {
    if (!V2.state.wallet || !V2.state.wallet.address) {
      V2.state.balance = null;
      return null;
    }
    try {
      const res = await V2.apiGet('/api/v1/balance/' + encodeURIComponent(V2.state.wallet.address));
      const d = res.data || res;
      V2.state.balance = Number(d.balance ?? d.available ?? 0);
      if (d.primary_bns && V2.state.wallet) {
        V2.state.wallet.primary_bns = d.primary_bns;
      }
      if (typeof V2.syncWalletChrome === 'function') V2.syncWalletChrome();
      return d;
    } catch (_e) {
      return null;
    }
  };
})(window);
