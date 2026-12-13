/* ==========================================================================
   LockTrace UI v2 — Router, App Shell Controller, Modals & PWA Bootstrap
   Zero Inline Events · Strict CSP Compliant
   ========================================================================== */

(function (global) {
  'use strict';

  const V2 = global.LTv2;

  const PAGE_TITLES = {
    home: 'Ana Sayfa',
    wallet: 'Cüzdanım',
    send: 'Para Gönder',
    'create-wallet': 'Cüzdan Oluştur',
    space: 'Space',
    rooms: 'Odalar',
    bns: 'BNS İsimler',
    explorer: 'Ağ & Explorer',
    nodes: 'Düğüm & Stake',
    bridge: 'Köprü',
    'system-wallets': 'Sistem Cüzdanları',
    'api-docs': 'API & Geliştirici',
    settings: 'Güvenlik & Ayarlar'
  };

  /* ── Modal Helpers (With Full iOS/Android Background Scroll Lock) ── */
  const backdrop = () => document.getElementById('v2-modal-backdrop');
  const modalTitle = () => document.getElementById('v2-modal-title');
  const modalBody = () => document.getElementById('v2-modal-body');
  let _lockedScrollY = 0;
  let _pinResolver = null;

  function _lockBgScroll() {
    if (document.body.classList.contains('v2-modal-open')) return;
    _lockedScrollY = window.scrollY || document.documentElement.scrollTop || 0;
    document.documentElement.classList.add('v2-modal-open');
    document.body.classList.add('v2-modal-open');
    document.body.style.top = '-' + _lockedScrollY + 'px';
  }

  function _unlockBgScroll() {
    if (!document.body.classList.contains('v2-modal-open')) return;
    document.documentElement.classList.remove('v2-modal-open');
    document.body.classList.remove('v2-modal-open');
    document.body.style.top = '';
    window.scrollTo(0, _lockedScrollY);
  }

  V2.openModal = function openModal(title, html) {
    modalTitle().textContent = title;
    modalBody().innerHTML = html;
    backdrop().hidden = false;
    _lockBgScroll();
  };

  V2.closeModal = function closeModal() {
    backdrop().hidden = true;
    modalBody().innerHTML = '';
    _unlockBgScroll();
    if (_pinResolver) {
      const r = _pinResolver;
      _pinResolver = null;
      r(null);
    }
  };

  /* ── PIN Vault Unlock Modal (Pro Mode PBKDF2-600k + AES-256-GCM Compatible) ── */
  V2.promptVaultPinUnlock = function promptVaultPinUnlock(w) {
    return new Promise((resolve) => {
      _pinResolver = resolve;
      V2.openModal('Kasa Kilidini Aç (PIN)', `
        <form class="v2-stack" id="v2-pin-unlock-form">
          <p class="v2-page-sub" style="margin:0;">Cüzdanınız (<span class="mono">${V2.esc(V2.shortAddr(w.address))}</span>) PIN kasası ile korunuyor. İşlemi cihazınızda imzalamak için kasa PIN şifrenizi girin.</p>
          <div class="v2-field">
            <label class="v2-label" for="v2-pin-input">Kasa PIN / Şifre</label>
            <input class="v2-input" id="v2-pin-input" type="password" autocomplete="current-password" placeholder="PIN şifreniz" required>
          </div>
          <div id="v2-pin-err" style="font-size:12.5px;color:var(--v2-error);" hidden></div>
          <button type="submit" class="v2-btn v2-btn-primary block" id="v2-pin-submit">
            <span class="material-symbols-outlined">lock_open</span>
            <span>Kilidi Aç ve Devam Et</span>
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
          btn.textContent = 'Şifre çözülüyor…';
          try {
            const secrets = await V2.decryptSecretsWithPin(w.vaultBundle, pin);
            const done = _pinResolver;
            _pinResolver = null;
            V2.closeModal();
            if (done) done(secrets);
          } catch (_e) {
            errEl.textContent = 'PIN hatalı veya kasa çözülemedi. Tekrar deneyin.';
            errEl.hidden = false;
            btn.disabled = false;
            btn.innerHTML = '<span class="material-symbols-outlined">lock_open</span><span>Kilidi Aç ve Devam Et</span>';
            inp.select();
          }
        });
      }
    });
  };

  /* ── Sync Sidebar & Mobile Wallet Chrome ── */
  V2.syncWalletChrome = function syncWalletChrome() {
    const w = V2.state.wallet;
    const dot = document.getElementById('v2-sidebar-wallet-dot');
    const title = document.getElementById('v2-sidebar-wallet-title');
    const sub = document.getElementById('v2-sidebar-wallet-sub');
    if (!dot || !title || !sub) return;

    if (w) {
      dot.classList.remove('offline');
      title.textContent = w.primary_bns || w.label || 'Aktif Cüzdan';
      sub.textContent = V2.state.balance != null
        ? V2.fmtBct(V2.state.balance)
        : V2.shortAddr(w.address, 8, 6);
    } else {
      dot.classList.add('offline');
      title.textContent = 'Cüzdan Bağlı Değil';
      sub.textContent = 'Oluştur veya İçe Aktar';
    }
  };

  /* ── Receive Modal (Live QR Code + Optional Payment Request Amount) ── */
  V2.openReceiveModal = function openReceiveModal() {
    const w = V2.state.wallet;
    if (!w) {
      V2.navigate('create-wallet');
      return;
    }
    const buildQrUrl = (data) =>
      'https://api.qrserver.com/v1/create-qr-code/?size=240x240&margin=10&data=' + encodeURIComponent(data);

    V2.openModal('BCT Al (QR Kod)', `
      <div class="v2-stack" style="align-items:center;">
        <div class="v2-qr-frame">
          <img id="v2-recv-qr-img" src="${V2.esc(buildQrUrl(w.address))}" alt="BCT QR Kod" width="210" height="210">
        </div>
        <div class="v2-field" style="width:100%;">
          <label class="v2-label" for="v2-recv-req-amt">Ödeme Tutarı Ekle (İsteğe Bağlı BCT)</label>
          <input class="v2-input mono" id="v2-recv-req-amt" type="number" step="any" min="0" placeholder="Örn: 25">
        </div>
        ${w.primary_bns ? `
          <div class="v2-list-item" style="width:100%;">
            <div>
              <div style="font-size:11.5px;color:var(--v2-text-muted);">BNS Adınız</div>
              <div class="mono" style="font-weight:700;color:var(--v2-primary);">${V2.esc(w.primary_bns)}</div>
            </div>
            <button type="button" class="v2-btn v2-btn-secondary xs" data-copy="${V2.esc(w.primary_bns)}">Kopyala</button>
          </div>
        ` : ''}
        <div class="v2-list-item" style="width:100%;align-items:flex-start;">
          <div style="min-width:0;">
            <div style="font-size:11.5px;color:var(--v2-text-muted);">Cüzdan Adresi</div>
            <div class="mono" style="font-size:12px;word-break:break-all;margin-top:3px;">${V2.esc(w.address)}</div>
          </div>
        </div>
        <div class="v2-grid-2" style="width:100%;">
          <button type="button" class="v2-btn v2-btn-primary sm" data-copy="${V2.esc(w.address)}">
            <span class="material-symbols-outlined">content_copy</span>
            <span>Adresi Kopyala</span>
          </button>
          <button type="button" class="v2-btn v2-btn-secondary sm" id="v2-recv-share-btn">
            <span class="material-symbols-outlined">share</span>
            <span>Paylaş</span>
          </button>
        </div>
      </div>
    `);

    const amtInp = document.getElementById('v2-recv-req-amt');
    const qrImg = document.getElementById('v2-recv-qr-img');
    if (amtInp && qrImg) {
      amtInp.addEventListener('input', () => {
        const val = Number(amtInp.value);
        const payload = (Number.isFinite(val) && val > 0)
          ? `locktrace:${w.address}?amount=${val}`
          : w.address;
        qrImg.src = buildQrUrl(payload);
      });
    }
    const shareBtn = document.getElementById('v2-recv-share-btn');
    if (shareBtn) {
      shareBtn.addEventListener('click', async () => {
        if (navigator.share) {
          try { await navigator.share({ title: 'LockTrace (BCT) Adresim', text: w.address }); return; } catch (_e) {}
        }
        V2.copyText(w.address, 'Adres panoya kopyalandı');
      });
    }
  };

  /* ── Shared Transaction Detail & SPV Merkle Verification Modal ── */
  V2.openTxModal = async function openTxModal(txHash) {
    if (!txHash) return;
    V2.openModal('İşlem Detayı', V2.skeletonRows(3));
    try {
      const r = await V2.apiGet('/api/v1/explorer/tx/' + encodeURIComponent(txHash));
      const t = r.data || r;
      const toAddr = t.receiver || t.recipient || t.to || '';
      modalBody().innerHTML = `
        <div class="v2-stack">
          <div class="v2-row between wrap">
            <span class="v2-chip ok">${V2.esc(String(t.tx_type || t.type || 'transfer').toUpperCase())}</span>
            <span class="v2-chip">${V2.esc(t.status || 'confirmed')} · ${V2.esc(t.confirmations ?? 0)} onay</span>
          </div>
          <div class="v2-grid-2">
            <div class="v2-stat"><span class="v2-stat-lbl">Tutar</span><span class="v2-stat-val mono" style="color:var(--v2-primary);">${V2.esc(V2.fmtBct(t.amount || 0))}</span></div>
            <div class="v2-stat"><span class="v2-stat-lbl">Ağ Ücreti</span><span class="v2-stat-val mono">${V2.esc(V2.fmtBct(t.fee || 0))}</span></div>
          </div>
          <div class="v2-list-item">
            <div style="min-width:0;">
              <div style="font-size:11px;color:var(--v2-text-muted);">Gönderen</div>
              <div class="mono" style="font-size:12px;word-break:break-all;">${V2.esc(t.sender || '—')}</div>
            </div>
            ${t.sender ? `<button type="button" class="v2-btn v2-btn-ghost xs" data-open-profile="${V2.esc(t.sender)}">Profil</button>` : ''}
          </div>
          <div class="v2-list-item">
            <div style="min-width:0;">
              <div style="font-size:11px;color:var(--v2-text-muted);">Alıcı</div>
              <div class="mono" style="font-size:12px;word-break:break-all;">${V2.esc(toAddr || '—')}</div>
            </div>
            ${toAddr ? `<button type="button" class="v2-btn v2-btn-ghost xs" data-open-profile="${V2.esc(toAddr)}">Profil</button>` : ''}
          </div>
          <div class="v2-list-item">
            <span style="font-size:12px;color:var(--v2-text-muted);">Blok &amp; Zaman</span>
            <span class="mono" style="font-size:12px;">#${V2.esc(t.block_index ?? 'Mempool')} · ${V2.esc(V2.timeAgo(t.timestamp))}</span>
          </div>
          <div class="v2-list-item">
            <div style="min-width:0;">
              <div style="font-size:11px;color:var(--v2-text-muted);">Tx Hash</div>
              <div class="mono" style="font-size:11px;word-break:break-all;">${V2.esc(t.tx_hash || txHash)}</div>
            </div>
            <button type="button" class="v2-btn v2-btn-ghost xs" data-copy="${V2.esc(t.tx_hash || txHash)}">Kopyala</button>
          </div>
          <button type="button" class="v2-btn v2-btn-secondary sm block" id="v2-tx-merkle-btn">
            <span class="material-symbols-outlined">verified</span>
            <span>SPV Merkle Kanıtını Doğrula</span>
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
            out.innerHTML = `<div class="v2-list-item"><span style="font-size:12px;">Merkle Kanıtı</span><span class="v2-chip ${md.verified ? 'ok' : 'err'}">${md.verified ? 'DOĞRULANDI (Blok #' + md.block_index + ')' : 'GEÇERSİZ'}</span></div>`;
          } catch (err) {
            out.hidden = false;
            out.innerHTML = `<div class="v2-list-item"><span style="font-size:12px;color:var(--v2-error);">${V2.esc(err.message || 'Kanıt alınamadı')}</span></div>`;
          } finally { mb.disabled = false; }
        });
      }
    } catch (_e) {
      modalBody().innerHTML = `<div class="v2-empty"><div class="v2-empty-desc">İşlem detayı alınamadı.</div></div>`;
    }
  };

  /* ── Multi-Wallet Switcher Modal ── */
  V2.openWalletsModal = function openWalletsModal() {
    const wallets = V2.state.wallets || [];
    const activeAddr = V2.state.wallet ? V2.state.wallet.address : '';
    const rows = !wallets.length
      ? `<div class="v2-empty"><div class="v2-empty-title">Kayıtlı cüzdan yok</div><div class="v2-empty-desc">Yeni bir cüzdan oluşturun veya 12 kelimenizle içe aktarın.</div></div>`
      : wallets.map((w) => {
          const isActive = w.address === activeAddr;
          return `
            <div class="v2-list-item">
              <button type="button" data-select-wallet="${V2.esc(w.address)}" style="flex:1;background:none;border:none;color:inherit;text-align:left;cursor:pointer;padding:0;">
                <div class="v2-row">
                  <span class="v2-wallet-dot ${isActive ? '' : 'offline'}"></span>
                  <div style="min-width:0;">
                    <div style="font-weight:600;font-size:14px;">${V2.esc(w.primary_bns || w.label || 'Cüzdan')}</div>
                    <div class="mono" style="font-size:12px;color:var(--v2-text-muted);">${V2.esc(V2.shortAddr(w.address, 10, 8))}</div>
                  </div>
                </div>
              </button>
              <button type="button" class="v2-btn v2-btn-ghost xs" data-remove-wallet="${V2.esc(w.address)}" aria-label="Cüzdanı Kaldır">
                <span class="material-symbols-outlined" style="font-size:17px;color:var(--v2-error);">delete</span>
              </button>
            </div>
          `;
        }).join('');

    V2.openModal('Cüzdanlarım', `
      <div class="v2-stack">
        ${rows}
        <div class="v2-grid-2" style="margin-top:6px;">
          <button type="button" class="v2-btn v2-btn-primary sm" data-nav="create-wallet">Yeni Oluştur</button>
          <button type="button" class="v2-btn v2-btn-secondary sm" data-nav="create-wallet" data-sub="import">İçe Aktar</button>
        </div>
      </div>
    `);
  };

  /* ── All Pages Mobile Sheet ("Tümü") ── */
  V2.openAllPagesSheet = function openAllPagesSheet() {
    const items = [
      { id: 'home', icon: 'home', label: 'Ana Sayfa' },
      { id: 'wallet', icon: 'account_balance_wallet', label: 'Cüzdanım' },
      { id: 'send', icon: 'north_east', label: 'Para Gönder' },
      { id: 'create-wallet', icon: 'add_card', label: 'Cüzdan Oluştur' },
      { id: 'space', icon: 'groups', label: 'Space' },
      { id: 'rooms', icon: 'forum', label: 'Odalar' },
      { id: 'bns', icon: 'alternate_email', label: 'BNS (.bct)' },
      { id: 'explorer', icon: 'explore', label: 'Ağ & Explorer' },
      { id: 'nodes', icon: 'dns', label: 'Düğüm & Stake' },
      { id: 'bridge', icon: 'sync_alt', label: 'Köprü' },
      { id: 'system-wallets', icon: 'account_balance', label: 'Sistem Cüzdanları' },
      { id: 'api-docs', icon: 'code', label: 'API & Geliştirici' },
      { id: 'settings', icon: 'tune', label: 'Güvenlik & Ayarlar' }
    ];
    V2.openModal('Tüm Sayfalar', `
      <div class="v2-grid-2">
        ${items.map((it) => `
          <button type="button" class="v2-list-item clickable" data-nav="${it.id}" style="width:100%;justify-content:flex-start;">
            <span class="material-symbols-outlined" style="color:var(--v2-primary);">${it.icon}</span>
            <span style="font-weight:600;font-size:13px;">${it.label}</span>
          </button>
        `).join('')}
      </div>
      <div style="margin-top:12px;">
        <a href="/" class="v2-btn v2-btn-ghost sm block">Klasik Arayüze Dön</a>
      </div>
    `);
  };

  /* ── Space Post Detail, Like & Comment Composer Modal ── */
  V2.openPostModal = async function openPostModal(postId) {
    if (!postId) return;
    V2.openModal('Gönderi Detayı', V2.skeletonRows(2));
    const renderPostDetail = async () => {
      try {
        const res = await V2.apiGet('/api/v1/space/post/' + encodeURIComponent(postId), { force: true, ttl: 0 });
        const p = res.data || res.post || res;
        const comments = Array.isArray(p.comments) ? p.comments : [];
        const likers = Array.isArray(p.likers_details) ? p.likers_details : [];
        const w = V2.state.wallet;
        modalBody().innerHTML = `
          <div class="v2-stack">
            <div class="v2-card compact v2-stack">
              <div class="v2-row between">
                <button type="button" class="v2-row" data-open-profile="${V2.esc(p.author || p.address || '')}" style="background:none;border:none;color:inherit;cursor:pointer;padding:0;text-align:left;">
                  <span class="v2-avatar" style="width:34px;height:34px;">
                    ${p.author_avatar && p.author_avatar.image_url ? `<img src="${V2.esc(p.author_avatar.image_url)}" alt="">` : `<span class="material-symbols-outlined">person</span>`}
                  </span>
                  <div>
                    <div style="font-weight:600;font-size:13.5px;">${V2.esc(p.author_bns || V2.shortAddr(p.author || p.address))}</div>
                    <div style="font-size:11px;color:var(--v2-text-muted);">${V2.esc(V2.timeAgo(p.timestamp || p.created_at))}</div>
                  </div>
                </button>
                <button type="button" class="v2-btn v2-btn-secondary xs" id="v2-modal-like-btn">
                  <span class="material-symbols-outlined" style="font-size:15px;">favorite</span>
                  <span>${V2.esc(likers.length || p.likes_count || (Array.isArray(p.likes) ? p.likes.length : 0))}</span>
                </button>
              </div>
              <div class="v2-post-body">${V2.esc(p.content || p.text || '')}</div>
            </div>

            ${likers.length ? `
              <details class="v2-details">
                <summary><span>Beğenenler (${likers.length}) — Profili Gör</span><span class="material-symbols-outlined">expand_more</span></summary>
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
                <input class="v2-input" id="v2-modal-comment-input" type="text" maxlength="300" placeholder="Yorum yazın..." required style="flex:1;">
                <button type="submit" class="v2-btn v2-btn-primary sm" id="v2-modal-comment-btn">Gönder</button>
              </form>
            ` : ''}

            <div class="v2-card-label">Yorumlar (${comments.length})</div>
            ${!comments.length
              ? `<div class="v2-empty"><div class="v2-empty-desc">Henüz yorum yapılmamış.</div></div>`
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
            if (!V2.state.wallet) { V2.toast('Beğenmek için cüzdan bağlayın.', true); return; }
            likeBtn.disabled = true;
            try {
              const auth = await V2.signAction(`SPACE_LIKE:${V2.state.wallet.address}:${postId}`);
              const r = await V2.apiPost('/api/v1/space/like', { liker: V2.state.wallet.address, post_id: postId, ...auth });
              if (r.success === false) throw new Error(r.message || 'Beğenilemedi');
              V2.toast('Gönderi beğenildi!');
              await renderPostDetail();
            } catch (err) { V2.toast(err.message || 'Beğenilemedi', true); }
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
              const auth = await V2.signAction(`SPACE_COMMENT:${V2.state.wallet.address}:${postId}:${txt}`);
              const r = await V2.apiPost('/api/v1/space/comment', {
                commenter: V2.state.wallet.address,
                post_id: postId,
                content: txt,
                ...auth
              });
              if (r.success === false) throw new Error(r.message || 'Yorum gönderilemedi');
              V2.toast('Yorumunuz zincire eklendi!');
              await renderPostDetail();
            } catch (err) { V2.toast(err.message || 'Yorum gönderilemedi', true); }
            finally { cBtn.disabled = false; }
          });
        }
      } catch (_e) {
        modalBody().innerHTML = `<div class="v2-empty"><div class="v2-empty-desc">Gönderi detayı alınamadı.</div></div>`;
      }
    };
    await renderPostDetail();
  };

  /* ── Space Profile, Follow & Followers/Following Modal (Real On-Chain Data Only) ── */
  V2.openProfileModal = async function openProfileModal(address) {
    if (!address) return;
    V2.openModal('Kullanıcı Profili', V2.skeletonRows(2));
    const renderProf = async () => {
      try {
        const res = await V2.apiGet('/api/v1/profile/' + encodeURIComponent(address), { force: true, ttl: 0 });
        const d = res.data || res;
        const followers = Array.isArray(d.followers) ? d.followers : [];
        const following = Array.isArray(d.following) ? d.following : [];
        const w = V2.state.wallet;
        const isSelf = w && w.address.toLowerCase() === String(address).toLowerCase();
        const isFollowing = w && followers.some((f) => String(typeof f === 'string' ? f : (f.address || '')).toLowerCase() === w.address.toLowerCase());
        const avUrl = d.avatar_url || (d.avatar && d.avatar.image_url) || '';

        modalBody().innerHTML = `
          <div class="v2-stack">
            <div class="v2-row between wrap">
              <div class="v2-row" style="min-width:0;">
                <span class="v2-avatar" style="width:46px;height:46px;">
                  ${avUrl ? `<img src="${V2.esc(avUrl)}" alt="">` : `<span class="material-symbols-outlined">person</span>`}
                </span>
                <div style="min-width:0;">
                  <div style="font-weight:700;font-size:15px;">${V2.esc(d.primary_bns || d.name || V2.shortAddr(address))}</div>
                  <div class="mono" style="font-size:11.5px;color:var(--v2-text-muted);word-break:break-all;">${V2.esc(V2.shortAddr(address, 10, 8))}</div>
                </div>
              </div>
              ${w && !isSelf ? `
                <button type="button" class="v2-btn ${isFollowing ? 'v2-btn-secondary' : 'v2-btn-primary'} sm" id="v2-modal-follow-btn">
                  ${isFollowing ? 'Takibi Bırak' : 'Takip Et'}
                </button>
              ` : ''}
            </div>

            <div class="v2-grid-2">
              <div class="v2-stat">
                <span class="v2-stat-lbl">Takipçiler</span>
                <span class="v2-stat-val mono">${followers.length}</span>
              </div>
              <div class="v2-stat">
                <span class="v2-stat-lbl">Takip Edilenler</span>
                <span class="v2-stat-val mono">${following.length}</span>
              </div>
            </div>

            <details class="v2-details">
              <summary><span>Takipçiler (${followers.length}) — Profile Git</span><span class="material-symbols-outlined">expand_more</span></summary>
              <div class="v2-details-body v2-stack">
                ${!followers.length
                  ? `<div style="font-size:13px;color:var(--v2-text-muted);">Henüz takipçi yok.</div>`
                  : followers.slice(0, 30).map((f) => {
                      const fAddr = typeof f === 'string' ? f : (f.address || '');
                      const fName = typeof f === 'string' ? V2.shortAddr(f) : (f.primary_bns || f.bns_name || V2.shortAddr(fAddr));
                      return `
                        <button type="button" class="v2-list-item clickable" data-open-profile="${V2.esc(fAddr)}" style="width:100%;text-align:left;">
                          <div class="v2-row">
                            <span class="v2-avatar" style="width:28px;height:28px;"><span class="material-symbols-outlined" style="font-size:15px;">person</span></span>
                            <span class="mono" style="font-size:12.5px;font-weight:600;">${V2.esc(fName)}</span>
                          </div>
                          <span class="material-symbols-outlined" style="font-size:16px;color:var(--v2-text-muted);">chevron_right</span>
                        </button>
                      `;
                    }).join('')}
              </div>
            </details>

            <details class="v2-details">
              <summary><span>Takip Edilenler (${following.length}) — Profile Git</span><span class="material-symbols-outlined">expand_more</span></summary>
              <div class="v2-details-body v2-stack">
                ${!following.length
                  ? `<div style="font-size:13px;color:var(--v2-text-muted);">Henüz kimse takip edilmiyor.</div>`
                  : following.slice(0, 30).map((f) => {
                      const fAddr = typeof f === 'string' ? f : (f.address || '');
                      const fName = typeof f === 'string' ? V2.shortAddr(f) : (f.primary_bns || f.bns_name || V2.shortAddr(fAddr));
                      return `
                        <button type="button" class="v2-list-item clickable" data-open-profile="${V2.esc(fAddr)}" style="width:100%;text-align:left;">
                          <div class="v2-row">
                            <span class="v2-avatar" style="width:28px;height:28px;"><span class="material-symbols-outlined" style="font-size:15px;">person</span></span>
                            <span class="mono" style="font-size:12.5px;font-weight:600;">${V2.esc(fName)}</span>
                          </div>
                          <span class="material-symbols-outlined" style="font-size:16px;color:var(--v2-text-muted);">chevron_right</span>
                        </button>
                      `;
                    }).join('')}
              </div>
            </details>
          </div>
        `;

        const fBtn = document.getElementById('v2-modal-follow-btn');
        if (fBtn) {
          fBtn.addEventListener('click', async () => {
            fBtn.disabled = true;
            try {
              const auth = await V2.signAction(`follow:${w.address}:${address}`);
              const r = await V2.apiPost('/api/v1/space/follow', { follower: w.address, target: address, ...auth });
              if (r.success === false) throw new Error(r.message || 'İşlem başarısız');
              V2.toast(isFollowing ? 'Takipten çıkıldı' : 'Takip edildi!');
              await renderProf();
            } catch (err) { V2.toast(err.message || 'Takip işlemi başarısız', true); }
            finally { fBtn.disabled = false; }
          });
        }
      } catch (_e) {
        modalBody().innerHTML = `<div class="v2-empty"><div class="v2-empty-desc">Profil verisi alınamadı.</div></div>`;
      }
    };
    await renderProf();
  };

  /* ── Router ── */
  V2.navigate = async function navigate(pageId, opts = {}) {
    const target = V2.pages[pageId] ? pageId : 'wallet';
    V2.state.page = target;

    if (global.location.hash !== '#' + target) {
      try {
        global.history.replaceState(null, '', '#' + target);
      } catch (_e) {
        global.location.hash = target;
      }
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
      V2.copyText(copyEl.getAttribute('data-copy'), 'Panoya kopyalandı');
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
      V2.toast('Aktif cüzdan değiştirildi');
      V2.navigate(V2.state.page);
      return;
    }

    const remW = ev.target.closest('[data-remove-wallet]');
    if (remW) {
      V2.removeWallet(remW.getAttribute('data-remove-wallet'));
      V2.openWalletsModal();
      V2.toast('Cüzdan listeden kaldırıldı');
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

  /* ── Bootstrap ── */
  function init() {
    // Restore theme
    try {
      const savedTheme = localStorage.getItem('locktrace_uiv2_theme');
      if (savedTheme === 'light' || savedTheme === 'dark') {
        document.documentElement.setAttribute('data-theme', savedTheme);
      }
    } catch (_e) { /* ignore */ }

    V2.loadWallets();
    V2.syncWalletChrome();
    V2.startNetworkHeartbeat();

    // Wire fixed shell buttons
    const sidebarWalletBtn = document.getElementById('v2-sidebar-wallet-btn');
    if (sidebarWalletBtn) sidebarWalletBtn.addEventListener('click', V2.openWalletsModal);

    const mobileWalletBtn = document.getElementById('v2-mobile-wallet-btn');
    if (mobileWalletBtn) mobileWalletBtn.addEventListener('click', V2.openWalletsModal);

    const mobileNotifBtn = document.getElementById('v2-mobile-notif-btn');
    if (mobileNotifBtn) mobileNotifBtn.addEventListener('click', () => V2.navigate('space'));

    const moreBtn = document.getElementById('v2-more-btn');
    if (moreBtn) moreBtn.addEventListener('click', V2.openAllPagesSheet);

    const modalClose = document.getElementById('v2-modal-close');
    if (modalClose) modalClose.addEventListener('click', V2.closeModal);

    const modalBg = backdrop();
    if (modalBg) {
      modalBg.addEventListener('click', (ev) => {
        if (ev.target === modalBg) V2.closeModal();
      });
    }

    document.addEventListener('keydown', (ev) => {
      if (ev.key === 'Escape' && modalBg && !modalBg.hidden) {
        V2.closeModal();
      }
    });

    // PWA install prompt listener
    global.addEventListener('beforeinstallprompt', (ev) => {
      ev.preventDefault();
      V2.state.deferredInstallPrompt = ev;
    });

    // Register uiv2 Service Worker
    if ('serviceWorker' in navigator) {
      navigator.serviceWorker.register('/uiv2/sw.js', { scope: '/uiv2/' }).catch(() => {});
    }

    // Hash change support
    global.addEventListener('hashchange', () => {
      const h = (global.location.hash || '').replace(/^#/, '');
      if (h && V2.pages[h] && h !== V2.state.page) {
        V2.navigate(h);
      }
    });

    const initialHash = (global.location.hash || '').replace(/^#/, '');
    V2.navigate(V2.pages[initialHash] ? initialHash : 'wallet');
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
  } else {
    init();
  }
})(window);
