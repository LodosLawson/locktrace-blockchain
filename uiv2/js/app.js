/* ==========================================================================
   LockTrace UI v2 — Router, Modals, Vault Unlock & PWA Controller (English)
   Zero Inline Events · Strict CSP Compliant · iOS/Android Scroll-Locked
   ========================================================================== */

(function (global) {
  'use strict';

  const V2 = global.LTv2;
  V2.state.likedIds = V2.state.likedIds || new Set();

  V2.hasAddress = function hasAddress(list, addr) {
    if (!addr || !Array.isArray(list)) return false;
    const target = String(addr).trim().toLowerCase();
    return list.some((item) => {
      const a = typeof item === 'string'
        ? item
        : (item && (item.address || item.wallet || item.liker || item.voter) || '');
      return String(a).trim().toLowerCase() === target;
    });
  };

  const PAGE_TITLES = {
    home: 'Home',
    wallet: 'Wallet',
    send: 'Send',
    'create-wallet': 'Create Wallet',
    space: 'Space',
    rooms: 'Rooms',
    profile: 'Profile',
    bns: 'BNS Domains',
    explorer: 'Explorer',
    nodes: 'Nodes & Staking',
    bridge: 'Bridge',
    'system-wallets': 'System Wallets',
    'api-docs': 'API & Dev',
    settings: 'Security & Settings'
  };

  /* ── Modal Helpers (Zero-Shift iOS/Android Scroll Lock) ── */
  const backdrop = () => document.getElementById('v2-modal-backdrop');
  const modalTitle = () => document.getElementById('v2-modal-title');
  const modalBody = () => document.getElementById('v2-modal-body');
  let _pendingResolver = null;

  function _lockBgScroll() {
    document.documentElement.classList.add('v2-modal-open');
    document.body.classList.add('v2-modal-open');
  }

  function _unlockBgScroll() {
    document.documentElement.classList.remove('v2-modal-open');
    document.body.classList.remove('v2-modal-open');
  }

  V2.openModal = function openModal(title, html) {
    modalTitle().textContent = title;
    modalBody().innerHTML = html;
    backdrop().hidden = false;
    _lockBgScroll();
  };

  V2.closeModal = function closeModal() {
    if (document.activeElement && typeof document.activeElement.blur === 'function') {
      try { document.activeElement.blur(); } catch (_e) {}
    }
    backdrop().hidden = true;
    modalBody().innerHTML = '';
    _unlockBgScroll();
    if (_pendingResolver) {
      const r = _pendingResolver;
      _pendingResolver = null;
      r(null);
    }
  };

  /* ── PIN Vault Unlock Modal (PBKDF2-600k + AES-256-GCM) ── */
  V2.promptVaultPinUnlock = function promptVaultPinUnlock(w) {
    return new Promise((resolve) => {
      _pendingResolver = resolve;
      V2.openModal('Unlock Vault (PIN)', `
        <form class="v2-stack" id="v2-pin-unlock-form">
          <p class="v2-page-sub" style="margin:0;">Your wallet (<span class="mono">${V2.esc(V2.shortAddr(w.address))}</span>) is protected by a PIN vault. Enter your PIN to sign this action locally on your device.</p>
          <div class="v2-field">
            <label class="v2-label" for="v2-pin-input">Vault PIN / Password</label>
            <input class="v2-input" id="v2-pin-input" type="password" autocomplete="current-password" placeholder="Enter your PIN" required>
          </div>
          <div id="v2-pin-err" style="font-size:12.5px;color:var(--v2-error);" hidden></div>
          <button type="submit" class="v2-btn v2-btn-primary block" id="v2-pin-submit">
            <span class="material-symbols-outlined">lock_open</span>
            <span>Unlock &amp; Continue</span>
          </button>
        </form>
      `);
      const form = document.getElementById('v2-pin-unlock-form');
      const inp = document.getElementById('v2-pin-input');
      const errEl = document.getElementById('v2-pin-err');
      const btn = document.getElementById('v2-pin-submit');
      if (inp) setTimeout(() => inp.focus(), 60);
      if (form) {
        form.addEventListener('submit', async (ev) => {
          ev.preventDefault();
          const pin = inp.value;
          if (!pin) return;
          errEl.hidden = true;
          btn.disabled = true;
          btn.textContent = 'Decrypting…';
          try {
            const secrets = await V2.decryptSecretsWithPin(w.vaultBundle, pin);
            const done = _pendingResolver;
            _pendingResolver = null;
            V2.closeModal();
            if (done) done(secrets);
          } catch (_e) {
            errEl.textContent = 'Incorrect PIN or unable to decrypt vault. Please try again.';
            errEl.hidden = false;
            btn.disabled = false;
            btn.innerHTML = '<span class="material-symbols-outlined">lock_open</span><span>Unlock &amp; Continue</span>';
            inp.select();
          }
        });
      }
    });
  };

  /* ── One-Time Interactive Key Unlock Fallback (Watch-Only / Unsynced Key) ── */
  V2.promptKeyUnlock = function promptKeyUnlock(w) {
    return new Promise((resolve) => {
      _pendingResolver = resolve;
      V2.openModal('Unlock Signing Key', `
        <form class="v2-stack" id="v2-key-unlock-form">
          <p class="v2-page-sub" style="margin:0;">Your signing key for <span class="mono">${V2.esc(V2.shortAddr(w.address))}</span> is not yet stored in this browser's v4 encrypted keystore. Enter your 12-word phrase or 64-char private key once — it will be encrypted locally with AES-256-GCM and never sent to any server.</p>
          <div class="v2-field">
            <label class="v2-label" for="v2-ku-secret">12-Word Recovery Phrase or Private Key</label>
            <textarea class="v2-textarea mono" id="v2-ku-secret" placeholder="word1 word2 word3 ..." required style="min-height:76px;"></textarea>
          </div>
          <div id="v2-ku-err" style="font-size:12.5px;color:var(--v2-error);" hidden></div>
          <button type="submit" class="v2-btn v2-btn-primary block" id="v2-ku-submit">
            <span class="material-symbols-outlined">key</span>
            <span>Verify, Encrypt &amp; Sign</span>
          </button>
        </form>
      `);
      const form = document.getElementById('v2-key-unlock-form');
      const inp = document.getElementById('v2-ku-secret');
      const errEl = document.getElementById('v2-ku-err');
      if (form) {
        form.addEventListener('submit', (ev) => {
          ev.preventDefault();
          const raw = inp.value.trim();
          errEl.hidden = true;
          try {
            const isMn = raw.split(/\s+/).length >= 12;
            const derived = isMn ? V2.deriveWalletFromMnemonic(raw) : V2.deriveWalletFromPrivateKey(raw);
            if (derived.address.toLowerCase() !== V2.normalizeAddr(w.address).toLowerCase()) {
              throw new Error('This key belongs to ' + V2.shortAddr(derived.address) + ', not ' + V2.shortAddr(w.address) + '.');
            }
            const done = _pendingResolver;
            _pendingResolver = null;
            V2.closeModal();
            if (done) done(derived);
          } catch (err) {
            errEl.textContent = err.message || 'Invalid key or recovery phrase.';
            errEl.hidden = false;
          }
        });
      }
    });
  };

  /* ── Sync Sidebar & Mobile Top-Left Avatar Chrome ── */
  V2.syncWalletChrome = function syncWalletChrome() {
    const w = V2.state.wallet;
    const title = document.getElementById('v2-sidebar-wallet-title');
    const sub = document.getElementById('v2-sidebar-wallet-sub');
    const sideAv = document.getElementById('v2-sidebar-wallet-av');
    const mobAv = document.getElementById('v2-mobile-avatar-btn');

    if (w) {
      if (title) title.textContent = w.primary_bns || w.label || 'Active Wallet';
      if (sub) sub.textContent = V2.state.balance != null ? V2.fmtBct(V2.state.balance) : V2.shortAddr(w.address, 8, 6);
      const avHtml = w.avatar_url
        ? `<img src="${V2.esc(w.avatar_url)}" alt="">`
        : `<span style="font-weight:700;font-size:12px;">${V2.esc((w.primary_bns || w.address.slice(3)).slice(0, 2).toUpperCase())}</span>`;
      if (sideAv) {
        sideAv.style.background = w.avatar_bg || 'var(--v2-surface-high)';
        sideAv.innerHTML = avHtml;
      }
      if (mobAv) {
        mobAv.style.background = w.avatar_bg || 'var(--v2-surface-high)';
        mobAv.innerHTML = avHtml;
      }
    } else {
      if (title) title.textContent = 'No Wallet Connected';
      if (sub) sub.textContent = 'Create or Import';
      if (sideAv) {
        sideAv.style.background = 'var(--v2-surface-high)';
        sideAv.innerHTML = '<span class="v2-wallet-dot offline"></span>';
      }
      if (mobAv) {
        mobAv.style.background = 'var(--v2-surface-high)';
        mobAv.innerHTML = '<svg width="16" height="16" viewBox="0 0 36 36" fill="none"><path d="M18 4L30 11V25L18 32L6 25V11L18 4Z" stroke="currentColor" stroke-width="2.6" stroke-linejoin="round"></path><circle cx="18" cy="18" r="3.4" fill="currentColor"></circle></svg>';
      }
    }
  };

  /* ── Receive Modal (QR Code + Optional Request Amount) ── */
  V2.openReceiveModal = function openReceiveModal() {
    const w = V2.state.wallet;
    if (!w) { V2.navigate('create-wallet'); return; }
    const buildQrUrl = (data) =>
      'https://api.qrserver.com/v1/create-qr-code/?size=240x240&margin=10&data=' + encodeURIComponent(data);

    V2.openModal('Receive BCT (QR)', `
      <div class="v2-stack" style="align-items:center;">
        <div class="v2-qr-frame">
          <img id="v2-recv-qr-img" src="${V2.esc(buildQrUrl(w.address))}" alt="BCT QR Code" width="210" height="210">
        </div>
        <div class="v2-field" style="width:100%;">
          <label class="v2-label" for="v2-recv-req-amt">Request Amount (Optional BCT)</label>
          <input class="v2-input mono" id="v2-recv-req-amt" type="number" step="any" min="0" placeholder="e.g. 25">
        </div>
        ${w.primary_bns ? `
          <div class="v2-list-item" style="width:100%;">
            <div>
              <div style="font-size:11.5px;color:var(--v2-text-muted);">Your BNS Handle</div>
              <div class="mono" style="font-weight:700;color:var(--v2-primary);">${V2.esc(w.primary_bns)}</div>
            </div>
            <button type="button" class="v2-btn v2-btn-secondary xs" data-copy="${V2.esc(w.primary_bns)}">Copy</button>
          </div>
        ` : ''}
        <div class="v2-list-item" style="width:100%;align-items:flex-start;">
          <div style="min-width:0;">
            <div style="font-size:11.5px;color:var(--v2-text-muted);">Wallet Address</div>
            <div class="mono" style="font-size:12px;word-break:break-all;margin-top:3px;">${V2.esc(w.address)}</div>
          </div>
        </div>
        <div class="v2-grid-2" style="width:100%;">
          <button type="button" class="v2-btn v2-btn-primary sm" data-copy="${V2.esc(w.address)}">
            <span class="material-symbols-outlined">content_copy</span>
            <span>Copy Address</span>
          </button>
          <button type="button" class="v2-btn v2-btn-secondary sm" id="v2-recv-share-btn">
            <span class="material-symbols-outlined">share</span>
            <span>Share</span>
          </button>
        </div>
      </div>
    `);

    const amtInp = document.getElementById('v2-recv-req-amt');
    const qrImg = document.getElementById('v2-recv-qr-img');
    if (amtInp && qrImg) {
      amtInp.addEventListener('input', () => {
        const val = Number(amtInp.value);
        const payload = (Number.isFinite(val) && val > 0) ? `locktrace:${w.address}?amount=${val}` : w.address;
        qrImg.src = buildQrUrl(payload);
      });
    }
    const shareBtn = document.getElementById('v2-recv-share-btn');
    if (shareBtn) {
      shareBtn.addEventListener('click', async () => {
        if (navigator.share) {
          try { await navigator.share({ title: 'My LockTrace (BCT) Address', text: w.address }); return; } catch (_e) {}
        }
        V2.copyText(w.address, 'Address copied');
      });
    }
  };

  /* ── Shared Transaction Detail & SPV Merkle Proof Modal ── */
  V2.openTxModal = async function openTxModal(txHash) {
    if (!txHash) return;
    V2.openModal('Transaction Details', V2.skeletonRows(3));
    try {
      const r = await V2.apiGet('/api/v1/explorer/tx/' + encodeURIComponent(txHash));
      const t = r.data || r;
      const toAddr = t.receiver || t.recipient || t.to || '';
      modalBody().innerHTML = `
        <div class="v2-stack">
          <div class="v2-row between wrap">
            <span class="v2-chip ok">${V2.esc(String(t.tx_type || t.type || 'transfer').toUpperCase())}</span>
            <span class="v2-chip">${V2.esc(t.status || 'confirmed')} · ${V2.esc(t.confirmations ?? 0)} conf</span>
          </div>
          <div class="v2-grid-2">
            <div class="v2-stat"><span class="v2-stat-lbl">Amount</span><span class="v2-stat-val mono" style="color:var(--v2-primary);">${V2.esc(V2.fmtBct(t.amount || 0))}</span></div>
            <div class="v2-stat"><span class="v2-stat-lbl">Network Fee</span><span class="v2-stat-val mono">${V2.esc(V2.fmtBct(t.fee || 0))}</span></div>
          </div>
          <div class="v2-list-item">
            <div style="min-width:0;">
              <div style="font-size:11px;color:var(--v2-text-muted);">Sender</div>
              <div class="mono" style="font-size:12px;word-break:break-all;">${V2.esc(t.sender || '—')}</div>
            </div>
            ${t.sender ? `<button type="button" class="v2-btn v2-btn-ghost xs" data-open-profile="${V2.esc(t.sender)}">Profile</button>` : ''}
          </div>
          <div class="v2-list-item">
            <div style="min-width:0;">
              <div style="font-size:11px;color:var(--v2-text-muted);">Recipient</div>
              <div class="mono" style="font-size:12px;word-break:break-all;">${V2.esc(toAddr || '—')}</div>
            </div>
            ${toAddr ? `<button type="button" class="v2-btn v2-btn-ghost xs" data-open-profile="${V2.esc(toAddr)}">Profile</button>` : ''}
          </div>
          <div class="v2-list-item">
            <span style="font-size:12px;color:var(--v2-text-muted);">Block &amp; Time</span>
            <span class="mono" style="font-size:12px;">#${V2.esc(t.block_index ?? 'Mempool')} · ${V2.esc(V2.timeAgo(t.timestamp))}</span>
          </div>
          <div class="v2-list-item">
            <div style="min-width:0;">
              <div style="font-size:11px;color:var(--v2-text-muted);">Tx Hash</div>
              <div class="mono" style="font-size:11px;word-break:break-all;">${V2.esc(t.tx_hash || txHash)}</div>
            </div>
            <button type="button" class="v2-btn v2-btn-ghost xs" data-copy="${V2.esc(t.tx_hash || txHash)}">Copy</button>
          </div>
          <button type="button" class="v2-btn v2-btn-secondary sm block" id="v2-tx-merkle-btn">
            <span class="material-symbols-outlined">verified</span>
            <span>Verify SPV Merkle Proof</span>
          </button>
          <div id="v2-tx-merkle-out" hidden></div>
        </div>
      `;
      const mb = document.getElementById('v2-tx-merkle-btn');
      if (mb) {
        mb.addEventListener('click', async () => {
          mb.disabled = true;
          const out = document.getElementById('v2-tx-merkle-out');
          try {
            const mr = await V2.apiGet('/api/v1/explorer/merkle-proof/' + encodeURIComponent(txHash));
            const md = mr.data || mr;
            out.hidden = false;
            out.innerHTML = `<div class="v2-list-item"><span style="font-size:12px;">Merkle Proof</span><span class="v2-chip ${md.verified ? 'ok' : 'err'}">${md.verified ? 'VERIFIED (Block #' + md.block_index + ')' : 'INVALID'}</span></div>`;
          } catch (err) {
            out.hidden = false;
            out.innerHTML = `<div class="v2-list-item"><span style="font-size:12px;color:var(--v2-error);">${V2.esc(err.message || 'Proof unavailable')}</span></div>`;
          } finally { mb.disabled = false; }
        });
      }
    } catch (_e) {
      modalBody().innerHTML = `<div class="v2-empty"><div class="v2-empty-desc">Unable to load transaction details.</div></div>`;
    }
  };

  /* ── Multi-Wallet Switcher Modal ── */
  V2.openWalletsModal = function openWalletsModal() {
    const wallets = V2.state.wallets || [];
    const activeAddr = V2.state.wallet ? V2.state.wallet.address : '';
    const rows = !wallets.length
      ? `<div class="v2-empty"><div class="v2-empty-title">No wallets saved</div><div class="v2-empty-desc">Create a new wallet or import with your 12-word recovery phrase.</div></div>`
      : wallets.map((w) => {
          const isActive = w.address === activeAddr;
          return `
            <div class="v2-list-item">
              <button type="button" data-select-wallet="${V2.esc(w.address)}" style="flex:1;background:none;border:none;color:inherit;text-align:left;cursor:pointer;padding:0;">
                <div class="v2-row">
                  <span class="v2-wallet-dot ${isActive ? '' : 'offline'}"></span>
                  <div style="min-width:0;">
                    <div style="font-weight:600;font-size:14px;">${V2.esc(w.primary_bns || w.label || 'Wallet')}</div>
                    <div class="mono" style="font-size:12px;color:var(--v2-text-muted);">${V2.esc(V2.shortAddr(w.address, 10, 8))}</div>
                  </div>
                </div>
              </button>
              <button type="button" class="v2-btn v2-btn-ghost xs" data-remove-wallet="${V2.esc(w.address)}" aria-label="Remove Wallet">
                <span class="material-symbols-outlined" style="font-size:17px;color:var(--v2-error);">delete</span>
              </button>
            </div>
          `;
        }).join('');

    V2.openModal('My Wallets', `
      <div class="v2-stack">
        ${rows}
        <div class="v2-grid-2" style="margin-top:6px;">
          <button type="button" class="v2-btn v2-btn-primary sm" data-nav="create-wallet">Create New</button>
          <button type="button" class="v2-btn v2-btn-secondary sm" data-nav="create-wallet" data-sub="import">Import</button>
        </div>
      </div>
    `);
  };

  /* ── Mobile Menu Sheet (Excludes items already in Bottom Nav: Wallet, Space, Send, Rooms) ── */
  V2.openAllPagesSheet = function openAllPagesSheet() {
    const items = [
      { id: 'home', icon: 'home', label: 'Home' },
      { id: 'profile', icon: 'person', label: 'Profile & Avatars' },
      { id: 'bns', icon: 'alternate_email', label: 'BNS Domains' },
      { id: 'explorer', icon: 'explore', label: 'Explorer' },
      { id: 'nodes', icon: 'dns', label: 'Nodes & Staking' },
      { id: 'bridge', icon: 'sync_alt', label: 'Bridge' },
      { id: 'system-wallets', icon: 'account_balance', label: 'System Wallets' },
      { id: 'api-docs', icon: 'code', label: 'API & Dev' },
      { id: 'create-wallet', icon: 'add_card', label: 'Create / Import' },
      { id: 'settings', icon: 'tune', label: 'Security & Settings' }
    ];
    V2.openModal('Menu', `
      <div class="v2-grid-2">
        ${items.map((it) => `
          <button type="button" class="v2-list-item clickable" data-nav="${it.id}" style="width:100%;justify-content:flex-start;">
            <span class="material-symbols-outlined" style="color:var(--v2-primary);">${it.icon}</span>
            <span class="v2-truncate" style="font-weight:600;font-size:13px;">${it.label}</span>
          </button>
        `).join('')}
      </div>
      <div style="margin-top:12px;">
        <a href="/" class="v2-btn v2-btn-ghost sm block">Back to Classic UI</a>
      </div>
    `);
  };

  /* ── Space Post Detail, Likers, Like & Comment Composer Modal ── */
  V2.openPostModal = async function openPostModal(postId) {
    if (!postId) return;
    V2.openModal('Post Details', V2.skeletonRows(2));
    const renderPostDetail = async () => {
      try {
        const res = await V2.apiGet('/api/v1/space/post/' + encodeURIComponent(postId), { force: true, ttl: 0 });
        const p = res.data || res.post || res;
        const comments = Array.isArray(p.comments) ? p.comments : [];
        const likers = Array.isArray(p.likers_details) ? p.likers_details : [];
        const w = V2.state.wallet;
        const isLiked = Boolean(
          V2.state.likedIds.has('post:' + postId)
          || (w && (V2.hasAddress(likers, w.address) || V2.hasAddress(p.likes, w.address)))
        );
        const likeCount = likers.length || p.likes_count || (Array.isArray(p.likes) ? p.likes.length : 0);
        const avBg = (p.author_avatar && p.author_avatar.bg_color) || 'var(--v2-surface-high)';
        modalBody().innerHTML = `
          <div class="v2-stack">
            <div class="v2-card compact v2-stack">
              <div class="v2-row between">
                <button type="button" class="v2-row" data-open-profile="${V2.esc(p.author || p.address || '')}" style="background:none;border:none;color:inherit;cursor:pointer;padding:0;text-align:left;">
                  <span class="v2-avatar" style="width:34px;height:34px;background:${V2.esc(avBg)};">
                    ${p.author_avatar && p.author_avatar.image_url ? `<img src="${V2.esc(p.author_avatar.image_url)}" alt="">` : `<span class="material-symbols-outlined">person</span>`}
                  </span>
                  <div>
                    <div style="font-weight:600;font-size:13.5px;">${V2.esc(p.author_bns || V2.shortAddr(p.author || p.address))}</div>
                    <div style="font-size:11px;color:var(--v2-text-muted);">${V2.esc(V2.timeAgo(p.timestamp || p.created_at))}</div>
                  </div>
                </button>
                <button type="button" class="v2-like-pill ${isLiked ? 'v2-liked' : ''}" id="v2-modal-like-btn" aria-label="Like Post" title="Like Post">
                  <span class="material-symbols-outlined">favorite</span>
                  <span data-like-cnt>${V2.esc(likeCount)}</span>
                </button>
              </div>
              <div class="v2-post-body">${V2.esc(p.content || p.text || '')}</div>
            </div>

            ${likers.length ? `
              <details class="v2-details">
                <summary><span>Liked by (${likers.length}) — View Profiles</span><span class="material-symbols-outlined">expand_more</span></summary>
                <div class="v2-details-body v2-stack">
                  ${likers.slice(0, 30).map((lk) => `
                    <button type="button" class="v2-list-item clickable" data-open-profile="${V2.esc(lk.address)}" style="width:100%;text-align:left;">
                      <div class="v2-row">
                        <span class="v2-avatar" style="width:30px;height:30px;">
                          ${lk.avatar && lk.avatar.image_url ? `<img src="${V2.esc(lk.avatar.image_url)}" alt="">` : `<span class="material-symbols-outlined" style="font-size:16px;">person</span>`}
                        </span>
                        <div>
                          <div style="font-weight:600;font-size:13px;">${V2.esc(lk.bns_name || V2.shortAddr(lk.address))}</div>
                          <div class="mono" style="font-size:11px;color:var(--v2-text-muted);">${V2.esc(V2.shortAddr(lk.address, 8, 6))}</div>
                        </div>
                      </div>
                      <span class="material-symbols-outlined" style="font-size:16px;color:var(--v2-text-muted);">chevron_right</span>
                    </button>
                  `).join('')}
                </div>
              </details>
            ` : ''}

            ${w ? `
              <form class="v2-row" id="v2-modal-comment-form">
                <input class="v2-input" id="v2-modal-comment-input" type="text" maxlength="300" placeholder="Write a comment…" required style="flex:1;">
                <button type="submit" class="v2-btn v2-btn-primary sm" id="v2-modal-comment-btn">Send</button>
              </form>
            ` : ''}

            <div class="v2-card-label">Comments (${comments.length})</div>
            ${!comments.length
              ? `<div class="v2-empty"><div class="v2-empty-desc">No comments yet.</div></div>`
              : comments.map((c) => `
                  <div class="v2-list-item" style="align-items:flex-start;">
                    <div style="min-width:0;">
                      <button type="button" data-open-profile="${V2.esc(c.commenter || c.author || c.address || '')}" style="background:none;border:none;color:var(--v2-primary);font-weight:600;font-size:13px;cursor:pointer;padding:0;">
                        ${V2.esc(c.commenter_bns || c.author_bns || V2.shortAddr(c.commenter || c.author || c.address))}
                      </button>
                      <div style="font-size:13px;color:var(--v2-text-secondary);margin-top:2px;">${V2.esc(c.content || c.text || '')}</div>
                    </div>
                    <span style="font-size:11px;color:var(--v2-text-muted);white-space:nowrap;">${V2.esc(V2.timeAgo(c.timestamp || c.created_at))}</span>
                  </div>
                `).join('')}
          </div>
        `;

        const likeBtn = document.getElementById('v2-modal-like-btn');
        if (likeBtn) {
          likeBtn.addEventListener('click', async () => {
            if (!V2.state.wallet) { V2.toast('Connect a wallet to like posts.', true); return; }
            likeBtn.disabled = true;
            try {
              const auth = await V2.signAction(`SPACE_LIKE:${V2.state.wallet.address}:${postId}`, true);
              const r = await V2.apiPost('/api/v1/space/like', { liker: V2.state.wallet.address, post_id: postId, ...auth });
              if (r.success === false) throw new Error(r.message || 'Like failed');
              V2.state.likedIds.add('post:' + postId);
              likeBtn.classList.add('v2-liked');
              V2.toast('Post liked!');
              await renderPostDetail();
            } catch (err) { V2.toast(err.message || 'Like failed', true); }
            finally { likeBtn.disabled = false; }
          });
        }

        const cForm = document.getElementById('v2-modal-comment-form');
        if (cForm) {
          cForm.addEventListener('submit', async (ev) => {
            ev.preventDefault();
            const txt = document.getElementById('v2-modal-comment-input').value.trim();
            if (!txt) return;
            const cBtn = document.getElementById('v2-modal-comment-btn');
            cBtn.disabled = true;
            try {
              const auth = await V2.signAction(`SPACE_COMMENT:${V2.state.wallet.address}:${postId}:${txt}`, true);
              const r = await V2.apiPost('/api/v1/space/comment', {
                commenter: V2.state.wallet.address,
                post_id: postId,
                content: txt,
                ...auth
              });
              if (r.success === false) throw new Error(r.message || 'Comment failed');
              V2.toast('Comment published on-chain!');
              await renderPostDetail();
            } catch (err) { V2.toast(err.message || 'Comment failed', true); }
            finally { cBtn.disabled = false; }
          });
        }
      } catch (_e) {
        modalBody().innerHTML = `<div class="v2-empty"><div class="v2-empty-desc">Unable to load post details.</div></div>`;
      }
    };
    await renderPostDetail();
  };

  /* ── Open User Profile Page (Dedicated #profile View) ── */
  V2.openProfileModal = function openProfileModal(address) {
    V2.closeModal();
    V2.navigate('profile', { address: address || '' });
  };

  /* ── Router & Navigation History ── */
  const ROOT_TABS = new Set(['wallet', 'space', 'send', 'rooms', 'home']);
  V2.state.navHistory = V2.state.navHistory || [];
  let _currentOpts = {};

  function _syncBackButtons() {
    const hasBack = V2.state.navHistory.length > 0;
    const mBack = document.getElementById('v2-mobile-back-btn');
    const dWrap = document.getElementById('v2-desktop-back-wrap');
    if (mBack) mBack.hidden = !hasBack;
    if (dWrap) dWrap.hidden = !hasBack;
  }

  V2.goBack = function goBack() {
    if (!V2.state.navHistory.length) return;
    const prev = V2.state.navHistory.pop();
    _syncBackButtons();
    if (prev && prev.page) {
      V2.navigate(prev.page, { ...(prev.opts || {}), _isBack: true });
    }
  };

  V2.navigate = async function navigate(pageId, opts = {}) {
    const target = V2.pages[pageId] ? pageId : 'wallet';
    const prevPage = V2.state.page;
    const prevAddr = (_currentOpts && _currentOpts.address) || '';
    const nextAddr = (opts && opts.address) || '';
    const isRootSwitch = ROOT_TABS.has(target) && !(opts && opts.prefillTo);

    if (!opts._isBack) {
      if (isRootSwitch) {
        V2.state.navHistory = [];
      } else if (prevPage && (prevPage !== target || prevAddr !== nextAddr)) {
        V2.state.navHistory.push({ page: prevPage, opts: { ..._currentOpts } });
        if (V2.state.navHistory.length > 30) V2.state.navHistory.shift();
      }
    }

    V2.state.page = target;
    _currentOpts = { ...opts };
    delete _currentOpts._isBack;
    _syncBackButtons();

    if (global.location.hash !== '#' + target) {
      try { global.history.replaceState(null, '', '#' + target); }
      catch (_e) { global.location.hash = target; }
    }

    document.querySelectorAll('[data-nav]').forEach((el) => {
      if (el.classList.contains('v2-nav-btn') || el.classList.contains('v2-bottom-btn')) {
        el.classList.toggle('active', el.getAttribute('data-nav') === target);
      }
    });

    const mobileTitle = document.getElementById('v2-mobile-page-title');
    if (mobileTitle) mobileTitle.textContent = PAGE_TITLES[target] || 'LockTrace';

    const view = document.getElementById('v2-view');
    if (!view) return;
    window.scrollTo({ top: 0, behavior: 'instant' });
    await V2.pages[target](view, opts);
  };

  /* ── Global Event Delegation (Zero Inline Handlers) ── */
  document.addEventListener('click', (ev) => {
    const navEl = ev.target.closest('[data-nav]');
    if (navEl) {
      ev.preventDefault();
      V2.closeModal();
      V2.navigate(navEl.getAttribute('data-nav'), { sub: navEl.getAttribute('data-sub') || '' });
      return;
    }

    const copyEl = ev.target.closest('[data-copy]');
    if (copyEl) {
      ev.preventDefault();
      V2.copyText(copyEl.getAttribute('data-copy'), 'Copied to clipboard');
      return;
    }

    const actionEl = ev.target.closest('[data-action]');
    if (actionEl) {
      const act = actionEl.getAttribute('data-action');
      if (act === 'open-receive') V2.openReceiveModal();
      else if (act === 'open-wallets') V2.openWalletsModal();
      return;
    }

    const selW = ev.target.closest('[data-select-wallet]');
    if (selW) {
      V2.setActiveWallet(selW.getAttribute('data-select-wallet'));
      V2.closeModal();
      V2.toast('Active wallet switched');
      V2.navigate(V2.state.page);
      return;
    }

    const remW = ev.target.closest('[data-remove-wallet]');
    if (remW) {
      V2.removeWallet(remW.getAttribute('data-remove-wallet'));
      V2.openWalletsModal();
      V2.toast('Wallet removed from list');
      return;
    }

    const txEl = ev.target.closest('[data-open-tx]');
    if (txEl) {
      ev.preventDefault();
      V2.openTxModal(txEl.getAttribute('data-open-tx'));
      return;
    }

    const profEl = ev.target.closest('[data-open-profile]');
    if (profEl) {
      ev.preventDefault();
      V2.openProfileModal(profEl.getAttribute('data-open-profile'));
    }
  });

  function init() {
    try {
      const savedTheme = localStorage.getItem('locktrace_uiv2_theme');
      if (savedTheme === 'light' || savedTheme === 'dark') {
        document.documentElement.setAttribute('data-theme', savedTheme);
      }
    } catch (_e) { /* ignore */ }

    V2.loadWallets();
    V2.syncWalletChrome();
    V2.startNetworkHeartbeat();

    const sidebarWalletBtn = document.getElementById('v2-sidebar-wallet-btn');
    if (sidebarWalletBtn) sidebarWalletBtn.addEventListener('click', V2.openWalletsModal);

    const mobileWalletBtn = document.getElementById('v2-mobile-wallet-btn');
    if (mobileWalletBtn) mobileWalletBtn.addEventListener('click', V2.openWalletsModal);

    const mobileNotifBtn = document.getElementById('v2-mobile-notif-btn');
    if (mobileNotifBtn) {
      mobileNotifBtn.addEventListener('click', async () => {
        const w = V2.state.wallet;
        if (!w) { V2.toast('Connect a wallet to view alerts.', true); return; }
        V2.openModal('Alerts', V2.skeletonRows(3));
        try {
          const res = await V2.apiGet('/api/v1/rooms/notifications/' + encodeURIComponent(w.address), { force: true, ttl: 0 });
          const items = V2.unwrapList(res, 'notifications');
          modalBody().innerHTML = !items.length
            ? `<div class="v2-empty"><span class="material-symbols-outlined">notifications_none</span><div class="v2-empty-title">No new alerts</div></div>`
            : `<div class="v2-stack">${items.map((n) => `
                <div class="v2-list-item">
                  <div style="min-width:0;">
                    <div style="font-weight:600;font-size:13.5px;">${V2.esc(n.title || n.type || 'Alert')}</div>
                    <div style="font-size:12.5px;color:var(--v2-text-secondary);">${V2.esc(n.message || n.body || '')}</div>
                  </div>
                  <span style="font-size:11px;color:var(--v2-text-muted);">${V2.esc(V2.timeAgo(n.timestamp || n.created_at))}</span>
                </div>
              `).join('')}</div>`;
        } catch (_e) {
          modalBody().innerHTML = `<div class="v2-empty"><div class="v2-empty-desc">Unable to load alerts.</div></div>`;
        }
      });
    }

    const moreBtn = document.getElementById('v2-more-btn');
    if (moreBtn) moreBtn.addEventListener('click', V2.openAllPagesSheet);

    const mBack = document.getElementById('v2-mobile-back-btn');
    if (mBack) mBack.addEventListener('click', V2.goBack);
    const dBack = document.getElementById('v2-desktop-back-btn');
    if (dBack) dBack.addEventListener('click', V2.goBack);

    /* ── Zero-Zoom Lock (iOS Safari Pinch / Double-Tap Guard) ── */
    ['gesturestart', 'gesturechange', 'gestureend'].forEach((evtName) => {
      document.addEventListener(evtName, (ev) => ev.preventDefault(), { passive: false });
    });
    document.addEventListener('touchmove', (ev) => {
      if (ev.touches && ev.touches.length > 1) ev.preventDefault();
    }, { passive: false });
    let lastTouchEnd = 0;
    document.addEventListener('touchend', (ev) => {
      const tag = ev.target && ev.target.tagName;
      if (tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT') return;
      const now = Date.now();
      if (now - lastTouchEnd <= 300) ev.preventDefault();
      lastTouchEnd = now;
    }, { passive: false });

    /* ── Bottom-Nav Keyboard Lock (Prevents Floating Above Soft Keyboard) ── */
    let kbdTimer = null;
    const isEditable = (el) => Boolean(el && (el.tagName === 'INPUT' || el.tagName === 'TEXTAREA' || el.tagName === 'SELECT' || el.isContentEditable));
    const setKbdOpen = (open) => {
      if (kbdTimer) { clearTimeout(kbdTimer); kbdTimer = null; }
      if (open) {
        document.body.classList.add('v2-kbd-open');
      } else {
        kbdTimer = setTimeout(() => {
          if (!isEditable(document.activeElement)) {
            document.body.classList.remove('v2-kbd-open');
          }
        }, 120);
      }
    };
    document.addEventListener('focusin', (ev) => {
      if (isEditable(ev.target)) setKbdOpen(true);
    });
    document.addEventListener('focusout', () => {
      setKbdOpen(false);
    });
    if (global.visualViewport) {
      global.visualViewport.addEventListener('resize', () => {
        const shrunk = global.visualViewport.height < global.innerHeight * 0.78;
        setKbdOpen(shrunk || isEditable(document.activeElement));
      });
    }

    const modalClose = document.getElementById('v2-modal-close');
    if (modalClose) modalClose.addEventListener('click', V2.closeModal);

    const modalBg = backdrop();
    if (modalBg) {
      modalBg.addEventListener('click', (ev) => {
        if (ev.target === modalBg) V2.closeModal();
      });
      modalBg.addEventListener('touchmove', (ev) => {
        if (ev.target === modalBg) ev.preventDefault();
      }, { passive: false });
    }

    document.addEventListener('keydown', (ev) => {
      if (ev.key === 'Escape' && modalBg && !modalBg.hidden) V2.closeModal();
    });

    global.addEventListener('beforeinstallprompt', (ev) => {
      ev.preventDefault();
      V2.state.deferredInstallPrompt = ev;
    });

    if ('serviceWorker' in navigator) {
      navigator.serviceWorker.register('/uiv2/sw.js', { scope: '/uiv2/' }).catch(() => {});
    }

    global.addEventListener('hashchange', () => {
      const h = (global.location.hash || '').replace(/^#/, '');
      if (h && V2.pages[h] && h !== V2.state.page) V2.navigate(h);
    });

    const initialHash = (global.location.hash || '').replace(/^#/, '');
    V2.navigate(V2.pages[initialHash] ? initialHash : 'wallet');
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
  else init();
})(window);
