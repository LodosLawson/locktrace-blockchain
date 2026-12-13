/* ==========================================================================
   LockTrace UI v2 — Core Pages (Ultra-Simple Redesign)
   Pages: home, wallet, send, create-wallet, space, rooms
   Zero Mock Data: 100% live /api/v1/* data with clean empty states.
   ========================================================================== */

(function (global) {
  'use strict';

  const V2 = global.LTv2;
  const P = (V2.pages = V2.pages || {});

  /* ── 1. ANA SAYFA (home) ── */
  P.home = async function renderHome(container) {
    container.className = 'v2-container';
    container.innerHTML = `
      <div class="v2-page-head">
        <div>
          <h1 class="v2-page-title">Hoş Geldiniz</h1>
          <p class="v2-page-sub">LockTrace ağındaki tüm işlemler tek ve sade bir ekranda.</p>
        </div>
        <button type="button" class="v2-btn v2-btn-primary sm" data-nav="send">
          <span class="material-symbols-outlined">north_east</span>
          <span>Para Gönder</span>
        </button>
      </div>

      <div id="v2-home-hero"></div>

      <div class="v2-grid-4" id="v2-home-stats">
        <div class="v2-stat"><span class="v2-stat-lbl">Blok Yüksekliği</span><span class="v2-stat-val mono">—</span></div>
        <div class="v2-stat"><span class="v2-stat-lbl">BCT Fiyatı</span><span class="v2-stat-val mono">—</span></div>
        <div class="v2-stat"><span class="v2-stat-lbl">Toplam Cüzdan</span><span class="v2-stat-val mono">—</span></div>
        <div class="v2-stat"><span class="v2-stat-lbl">Toplam İşlem</span><span class="v2-stat-val mono">—</span></div>
      </div>

      <div class="v2-grid-3">
        <button type="button" class="v2-list-item clickable" data-nav="space" style="width:100%;text-align:left;">
          <div class="v2-row">
            <span class="v2-avatar"><span class="material-symbols-outlined">groups</span></span>
            <div>
              <div style="font-weight:600;">Space Akışı</div>
              <div style="font-size:12px;color:var(--v2-text-muted);">Zincir üstü sosyal akış</div>
            </div>
          </div>
          <span class="material-symbols-outlined" style="color:var(--v2-text-muted);">chevron_right</span>
        </button>
        <button type="button" class="v2-list-item clickable" data-nav="bns" style="width:100%;text-align:left;">
          <div class="v2-row">
            <span class="v2-avatar"><span class="material-symbols-outlined">alternate_email</span></span>
            <div>
              <div style="font-weight:600;">BNS (.bct)</div>
              <div style="font-size:12px;color:var(--v2-text-muted);">Kısa cüzdan adı al</div>
            </div>
          </div>
          <span class="material-symbols-outlined" style="color:var(--v2-text-muted);">chevron_right</span>
        </button>
        <button type="button" class="v2-list-item clickable" data-nav="explorer" style="width:100%;text-align:left;">
          <div class="v2-row">
            <span class="v2-avatar"><span class="material-symbols-outlined">explore</span></span>
            <div>
              <div style="font-weight:600;">Ağ &amp; Explorer</div>
              <div style="font-size:12px;color:var(--v2-text-muted);">Canlı blok ve işlemler</div>
            </div>
          </div>
          <span class="material-symbols-outlined" style="color:var(--v2-text-muted);">chevron_right</span>
        </button>
      </div>

      <section class="v2-card">
        <div class="v2-card-head">
          <h2 class="v2-card-title">Son Ağ İşlemleri</h2>
          <button type="button" class="v2-btn v2-btn-ghost xs" data-nav="explorer">Tümünü Gör</button>
        </div>
        <div class="v2-stack" id="v2-home-txs">
          ${V2.skeletonRows(4)}
        </div>
      </section>
    `;

    // Render hero wallet summary or onboarding
    const heroEl = container.querySelector('#v2-home-hero');
    const w = V2.state.wallet;
    if (w) {
      await V2.refreshBalance();
      const bal = V2.state.balance != null ? V2.fmtBct(V2.state.balance) : '— BCT';
      const usd = V2.state.balance != null ? V2.fmtUsd(V2.state.balance) : '';
      heroEl.innerHTML = `
        <section class="v2-card hero">
          <div class="v2-row between wrap">
            <div>
              <span class="v2-card-label">Aktif Cüzdan Bakiyesi</span>
              <div class="v2-balance-amount" style="text-align:left;margin-top:4px;">${V2.esc(bal)}</div>
              <div class="v2-balance-sub">${usd ? V2.esc(usd) + ' · ' : ''}${V2.esc(w.primary_bns || V2.shortAddr(w.address))}</div>
            </div>
            <div class="v2-row wrap">
              <button type="button" class="v2-btn v2-btn-primary sm" data-nav="wallet">Cüzdana Git</button>
              <button type="button" class="v2-btn v2-btn-secondary sm" data-action="open-receive">Al</button>
            </div>
          </div>
        </section>
      `;
    } else {
      heroEl.innerHTML = `
        <section class="v2-card hero">
          <div class="v2-row between wrap">
            <div style="max-width:480px;">
              <span class="v2-chip ok">Sade Başlangıç</span>
              <h2 class="v2-card-title" style="font-size:20px;margin-top:10px;">Henüz bir cüzdan bağlamadınız</h2>
              <p class="v2-page-sub" style="margin-top:6px;">Saniyeler içinde 12 kelimelik yeni bir cüzdan oluşturun veya mevcut cüzdanınızı içe aktarın.</p>
            </div>
            <div class="v2-row wrap">
              <button type="button" class="v2-btn v2-btn-primary" data-nav="create-wallet">Cüzdan Oluştur / Bağla</button>
            </div>
          </div>
        </section>
      `;
    }

    // Live stats + latest transactions
    await V2.refreshNetwork();
    const st = V2.state.stats || {};
    const statsEl = container.querySelector('#v2-home-stats');
    if (statsEl) {
      const blocks = st.total_blocks ?? st.blocks ?? st.chain_length ?? '—';
      const walletsCount = st.total_wallets ?? st.wallets ?? '—';
      const txCount = st.total_transactions ?? st.transactions ?? '—';
      const priceText = V2.state.priceUsd ? ('$' + Number(V2.state.priceUsd).toFixed(4)) : '—';
      statsEl.innerHTML = `
        <div class="v2-stat"><span class="v2-stat-lbl">Blok Yüksekliği</span><span class="v2-stat-val mono">${V2.esc(V2.fmtNum(blocks, 0))}</span></div>
        <div class="v2-stat"><span class="v2-stat-lbl">BCT Fiyatı</span><span class="v2-stat-val mono" style="color:var(--v2-primary);">${V2.esc(priceText)}</span></div>
        <div class="v2-stat"><span class="v2-stat-lbl">Toplam Cüzdan</span><span class="v2-stat-val mono">${V2.esc(V2.fmtNum(walletsCount, 0))}</span></div>
        <div class="v2-stat"><span class="v2-stat-lbl">Toplam İşlem</span><span class="v2-stat-val mono">${V2.esc(V2.fmtNum(txCount, 0))}</span></div>
      `;
    }

    const txBox = container.querySelector('#v2-home-txs');
    try {
      const res = await V2.apiGet('/api/v1/transactions/latest?limit=5');
      const list = V2.unwrapList(res, 'transactions');
      if (!list.length) {
        txBox.innerHTML = `<div class="v2-empty"><span class="material-symbols-outlined">receipt_long</span><div class="v2-empty-title">Henüz işlem yok</div><div class="v2-empty-desc">Ağda yeni işlemler onaylandıkça burada canlı olarak görünür.</div></div>`;
      } else {
        txBox.innerHTML = list.slice(0, 5).map((tx) => `
          <div class="v2-list-item">
            <div class="v2-row" style="min-width:0;">
              <span class="v2-avatar"><span class="material-symbols-outlined">swap_horiz</span></span>
              <div style="min-width:0;">
                <div class="mono" style="font-size:13px;font-weight:600;">${V2.esc(V2.shortAddr(tx.sender || tx.from))} → ${V2.esc(V2.shortAddr(tx.recipient || tx.to))}</div>
                <div style="font-size:12px;color:var(--v2-text-muted);">${V2.esc(tx.type || 'TRANSFER')} · ${V2.esc(V2.timeAgo(tx.timestamp))}</div>
              </div>
            </div>
            <div class="mono" style="font-weight:600;color:var(--v2-primary);white-space:nowrap;">${V2.esc(V2.fmtBct(tx.amount || 0))}</div>
          </div>
        `).join('');
      }
    } catch (_e) {
      txBox.innerHTML = `<div class="v2-empty"><div class="v2-empty-desc">İşlemler şu an alınamadı.</div></div>`;
    }
  };

  /* ── 2. CÜZDANIM (wallet) ── */
  P.wallet = async function renderWallet(container) {
    container.className = 'v2-container narrow';
    const w = V2.state.wallet;

    if (!w) {
      container.innerHTML = `
        <section class="v2-card hero v2-balance-hero">
          <span class="v2-avatar" style="width:56px;height:56px;"><span class="material-symbols-outlined" style="font-size:28px;">account_balance_wallet</span></span>
          <h1 class="v2-page-title" style="margin-top:6px;">Cüzdanınız Hazır Değil</h1>
          <p class="v2-page-sub" style="max-width:380px;">BCT göndermek, almak, Space'de paylaşım yapmak ve BNS almak için bir cüzdan oluşturun veya içe aktarın.</p>
          <div class="v2-row wrap" style="margin-top:12px;justify-content:center;">
            <button type="button" class="v2-btn v2-btn-primary" data-nav="create-wallet">
              <span class="material-symbols-outlined">add</span>
              <span>Yeni Cüzdan Oluştur</span>
            </button>
            <button type="button" class="v2-btn v2-btn-secondary" data-nav="create-wallet" data-sub="import">
              <span class="material-symbols-outlined">key</span>
              <span>12 Kelime ile İçe Aktar</span>
            </button>
          </div>
        </section>
      `;
      return;
    }

    container.innerHTML = `
      <section class="v2-card hero v2-balance-hero">
        <span class="v2-card-label">Toplam Bakiye</span>
        <div class="v2-balance-amount" id="v2-w-bal">Yükleniyor…</div>
        <div class="v2-balance-sub" id="v2-w-usd"></div>
        <button type="button" class="v2-chip" data-copy="${V2.esc(w.address)}" style="border:none;cursor:pointer;margin-top:4px;">
          <span class="mono">${V2.esc(w.primary_bns ? w.primary_bns + ' · ' : '')}${V2.esc(V2.shortAddr(w.address, 10, 8))}</span>
          <span class="material-symbols-outlined" style="font-size:15px;">content_copy</span>
        </button>

        <div class="v2-quick-actions">
          <button type="button" class="v2-btn v2-btn-primary" data-nav="send">
            <span class="material-symbols-outlined">north_east</span>
            <span>Gönder</span>
          </button>
          <button type="button" class="v2-btn v2-btn-secondary" data-action="open-receive">
            <span class="material-symbols-outlined">south_west</span>
            <span>Al</span>
          </button>
          <button type="button" class="v2-btn v2-btn-secondary" data-action="open-wallets">
            <span class="material-symbols-outlined">swap_horiz</span>
            <span>Değiştir</span>
          </button>
        </div>
      </section>

      <section class="v2-card">
        <div class="v2-card-head">
          <h2 class="v2-card-title">Son İşlemlerim</h2>
          <button type="button" class="v2-btn v2-btn-ghost xs" id="v2-w-refresh">
            <span class="material-symbols-outlined" style="font-size:16px;">refresh</span>
            <span>Yenile</span>
          </button>
        </div>
        <div class="v2-stack" id="v2-w-txs">
          <div class="v2-empty"><div class="v2-empty-desc">İşlem geçmişi yükleniyor...</div></div>
        </div>
      </section>
    `;

    const loadWalletData = async () => {
      await Promise.all([V2.refreshNetwork(), V2.refreshBalance()]);
      const balEl = container.querySelector('#v2-w-bal');
      const usdEl = container.querySelector('#v2-w-usd');
      if (balEl) balEl.textContent = V2.fmtBct(V2.state.balance ?? 0);
      if (usdEl) usdEl.textContent = V2.fmtUsd(V2.state.balance ?? 0) || 'Canlı zincir bakiyesi';

      const txEl = container.querySelector('#v2-w-txs');
      if (!txEl) return;
      try {
        const res = await V2.apiGet('/api/v1/transactions/' + encodeURIComponent(w.address), { force: true });
        const list = V2.unwrapList(res, 'transactions');
        if (!list.length) {
          txEl.innerHTML = `
            <div class="v2-empty">
              <span class="material-symbols-outlined">history</span>
              <div class="v2-empty-title">Henüz işlem geçmişi yok</div>
              <div class="v2-empty-desc">İlk BCT transferinizi yaptığınızda veya aldığınızda burada listelenir.</div>
            </div>
          `;
        } else {
          txEl.innerHTML = list.slice(0, 20).map((tx) => {
            const isOut = String(tx.sender || tx.from || '').toLowerCase() === w.address.toLowerCase();
            const peer = isOut ? (tx.recipient || tx.to) : (tx.sender || tx.from);
            const sign = isOut ? '-' : '+';
            const color = isOut ? 'var(--v2-text)' : 'var(--v2-primary)';
            return `
              <div class="v2-list-item">
                <div class="v2-row" style="min-width:0;">
                  <span class="v2-avatar">
                    <span class="material-symbols-outlined" style="color:${color};">${isOut ? 'north_east' : 'south_west'}</span>
                  </span>
                  <div style="min-width:0;">
                    <div style="font-weight:600;font-size:14px;">${isOut ? 'Gönderildi' : 'Alındı'}</div>
                    <div class="mono" style="font-size:12px;color:var(--v2-text-muted);">${V2.esc(V2.shortAddr(peer))} · ${V2.esc(V2.timeAgo(tx.timestamp))}</div>
                  </div>
                </div>
                <div class="mono" style="font-weight:600;color:${color};white-space:nowrap;">${sign}${V2.esc(V2.fmtBct(tx.amount || 0))}</div>
              </div>
            `;
          }).join('');
        }
      } catch (_e) {
        txEl.innerHTML = `<div class="v2-empty"><div class="v2-empty-desc">İşlem geçmişi yüklenemedi.</div></div>`;
      }
    };

    const refBtn = container.querySelector('#v2-w-refresh');
    if (refBtn) refBtn.addEventListener('click', loadWalletData);
    await loadWalletData();
  };

  /* ── 3. PARA GÖNDER (send) ── */
  P.send = async function renderSend(container) {
    container.className = 'v2-container narrow';
    const w = V2.state.wallet;
    if (w) await V2.refreshBalance();
    const avail = Number(V2.state.balance ?? 0);

    container.innerHTML = `
      <div class="v2-page-head">
        <div>
          <h1 class="v2-page-title">Para Gönder</h1>
          <p class="v2-page-sub">BCT adresi veya <span class="mono">.bct</span> BNS adıyla saniyeler içinde gönderin.</p>
        </div>
      </div>

      ${!w ? `
        <div class="v2-empty">
          <span class="material-symbols-outlined">lock</span>
          <div class="v2-empty-title">Gönderim için cüzdan gerekli</div>
          <div class="v2-empty-desc">Önce cüzdanınızı oluşturun veya içe aktarın.</div>
          <button type="button" class="v2-btn v2-btn-primary sm" data-nav="create-wallet">Cüzdan Oluştur / İçe Aktar</button>
        </div>
      ` : `
        <form class="v2-card v2-stack" id="v2-send-form">
          <div class="v2-field">
            <label class="v2-label" for="v2-send-to">Alıcı (BCT Adresi veya isim.bct)</label>
            <input class="v2-input mono" id="v2-send-to" type="text" placeholder="BCT... veya ornek.bct" required autocomplete="off">
            <div id="v2-send-resolved" style="font-size:12px;color:var(--v2-primary);" hidden></div>
          </div>

          <div class="v2-field">
            <div class="v2-row between">
              <label class="v2-label" for="v2-send-amt">Tutar (BCT)</label>
              <span class="mono" style="font-size:12px;color:var(--v2-text-muted);">Mevcut: ${V2.esc(V2.fmtBct(avail))}</span>
            </div>
            <input class="v2-input lg mono" id="v2-send-amt" type="number" step="any" min="0.0001" placeholder="0.00" required>
            <div class="v2-row wrap" style="margin-top:4px;">
              <button type="button" class="v2-btn v2-btn-secondary xs" data-pct="0.25">%25</button>
              <button type="button" class="v2-btn v2-btn-secondary xs" data-pct="0.50">%50</button>
              <button type="button" class="v2-btn v2-btn-secondary xs" data-pct="0.75">%75</button>
              <button type="button" class="v2-btn v2-btn-secondary xs" data-pct="1">MAX</button>
            </div>
          </div>

          <div class="v2-field">
            <label class="v2-label" for="v2-send-note">Not (İsteğe Bağlı)</label>
            <input class="v2-input" id="v2-send-note" type="text" maxlength="120" placeholder="Kısa bir açıklama">
          </div>

          <div class="v2-list-item">
            <span style="font-size:13px;color:var(--v2-text-secondary);">Tahmini Ağ Ücreti</span>
            <span class="mono" style="font-size:13px;font-weight:600;">Dinamik / Düşük</span>
          </div>

          <button type="submit" class="v2-btn v2-btn-primary block" id="v2-send-submit">
            <span class="material-symbols-outlined">send</span>
            <span>Transferi Gönder</span>
          </button>
        </form>
      `}
    `;

    if (!w) return;

    const toInput = container.querySelector('#v2-send-to');
    const resolvedEl = container.querySelector('#v2-send-resolved');
    const amtInput = container.querySelector('#v2-send-amt');
    let resolvedAddr = '';

    container.querySelectorAll('[data-pct]').forEach((btn) => {
      btn.addEventListener('click', () => {
        const pct = Number(btn.getAttribute('data-pct'));
        const val = Math.max(0, avail * pct);
        amtInput.value = val ? Number(val.toFixed(6)) : '';
      });
    });

    toInput.addEventListener('blur', async () => {
      const val = toInput.value.trim();
      resolvedAddr = '';
      resolvedEl.hidden = true;
      if (val.toLowerCase().endsWith('.bct')) {
        try {
          const res = await V2.apiGet('/api/v1/bns/lookup/' + encodeURIComponent(val));
          const owner = res.data?.owner || res.owner || res.address;
          if (owner) {
            resolvedAddr = owner;
            resolvedEl.textContent = 'Çözümlendi: ' + owner;
            resolvedEl.hidden = false;
          }
        } catch (_e) { /* ignore */ }
      }
    });

    const form = container.querySelector('#v2-send-form');
    form.addEventListener('submit', async (ev) => {
      ev.preventDefault();
      const target = resolvedAddr || toInput.value.trim();
      const amount = Number(amtInput.value);
      if (!target || !Number.isFinite(amount) || amount <= 0) {
        V2.toast('Geçerli bir alıcı ve tutar girin.', true);
        return;
      }
      if (!w.private_key) {
        V2.toast('İmzalamak için cüzdanınızın özel anahtarı/12 kelimesi ile içe aktarılması gerekir.', true);
        return;
      }
      const btn = container.querySelector('#v2-send-submit');
      btn.disabled = true;
      try {
        const res = await V2.apiPost('/api/v1/transaction', {
          sender: w.address,
          recipient: target,
          amount: amount,
          private_key: w.private_key,
          note: container.querySelector('#v2-send-note').value.trim()
        });
        if (res.success === false) throw new Error(res.message || 'Transfer başarısız');
        V2.toast('Transfer ağa iletildi!');
        form.reset();
        await V2.refreshBalance();
      } catch (err) {
        V2.toast(err.message || 'Transfer gönderilemedi', true);
      } finally {
        btn.disabled = false;
      }
    });
  };

  /* ── 4. CÜZDAN OLUŞTUR / İÇE AKTAR (create-wallet) ── */
  P['create-wallet'] = async function renderCreateWallet(container, opts) {
    container.className = 'v2-container narrow';
    const initialMode = (opts && opts.sub === 'import') ? 'import' : 'create';

    container.innerHTML = `
      <div class="v2-page-head">
        <div>
          <h1 class="v2-page-title">Cüzdan Yönetimi</h1>
          <p class="v2-page-sub">Yeni bir cüzdan oluşturun veya mevcut 12 kelimenizle giriş yapın.</p>
        </div>
        <div class="v2-pills" role="tablist">
          <button type="button" class="v2-pill ${initialMode === 'create' ? 'active' : ''}" data-cw-tab="create">Yeni Cüzdan</button>
          <button type="button" class="v2-pill ${initialMode === 'import' ? 'active' : ''}" data-cw-tab="import">İçe Aktar</button>
        </div>
      </div>

      <section class="v2-card v2-stack" id="v2-cw-create" ${initialMode === 'import' ? 'hidden' : ''}>
        <div class="v2-card-title">12 Kelimelik Güvenli Cüzdan</div>
        <p class="v2-page-sub" style="margin:0;">Anahtar kelimelerinizi güvenli bir yere not edin. Bu kelimeler cüzdanınızın tek anahtarıdır.</p>
        <div class="v2-word-grid" id="v2-cw-words">
          <div class="v2-word-pill" style="grid-column:1/-1;justify-content:center;color:var(--v2-text-muted);">Kelimeler hazırlanıyor...</div>
        </div>
        <div class="v2-row wrap">
          <button type="button" class="v2-btn v2-btn-secondary sm" id="v2-cw-copy">
            <span class="material-symbols-outlined">content_copy</span>
            <span>Kelimeleri Kopyala</span>
          </button>
          <button type="button" class="v2-btn v2-btn-ghost sm" id="v2-cw-regen">
            <span class="material-symbols-outlined">refresh</span>
            <span>Yenile</span>
          </button>
        </div>
        <button type="button" class="v2-btn v2-btn-primary block" id="v2-cw-confirm">
          <span class="material-symbols-outlined">check_circle</span>
          <span>Cüzdanı Oluştur ve Kullan</span>
        </button>
      </section>

      <form class="v2-card v2-stack" id="v2-cw-import" ${initialMode === 'create' ? 'hidden' : ''}>
        <div class="v2-card-title">Mevcut Cüzdanı İçe Aktar</div>
        <div class="v2-field">
          <label class="v2-label" for="v2-imp-secret">12 Kelimelik Kurtarma İfadesi veya Özel Anahtar</label>
          <textarea class="v2-textarea mono" id="v2-imp-secret" placeholder="kelime1 kelime2 kelime3 ..." required></textarea>
        </div>
        <button type="submit" class="v2-btn v2-btn-primary block" id="v2-imp-submit">
          <span class="material-symbols-outlined">login</span>
          <span>Cüzdanı İçe Aktar</span>
        </button>
      </form>
    `;

    let previewMnemonic = '';
    const loadPreview = async () => {
      const box = container.querySelector('#v2-cw-words');
      try {
        const res = await V2.apiGet('/api/v1/wallet/mnemonic-preview');
        previewMnemonic = (res.data && res.data.mnemonic) || res.mnemonic || '';
        const words = previewMnemonic.trim().split(/\s+/).filter(Boolean);
        box.innerHTML = words.map((w, i) => `
          <div class="v2-word-pill"><span class="v2-word-num">${i + 1}.</span><span>${V2.esc(w)}</span></div>
        `).join('');
      } catch (_e) {
        box.innerHTML = `<div class="v2-word-pill" style="grid-column:1/-1;">Kelimeler alınamadı, tekrar deneyin.</div>`;
      }
    };

    container.querySelectorAll('[data-cw-tab]').forEach((btn) => {
      btn.addEventListener('click', () => {
        const t = btn.getAttribute('data-cw-tab');
        container.querySelectorAll('[data-cw-tab]').forEach((b) => b.classList.toggle('active', b === btn));
        container.querySelector('#v2-cw-create').hidden = t !== 'create';
        container.querySelector('#v2-cw-import').hidden = t !== 'import';
      });
    });

    container.querySelector('#v2-cw-copy').addEventListener('click', () => {
      if (previewMnemonic) V2.copyText(previewMnemonic, '12 kelime kopyalandı');
    });
    container.querySelector('#v2-cw-regen').addEventListener('click', loadPreview);

    container.querySelector('#v2-cw-confirm').addEventListener('click', async () => {
      const btn = container.querySelector('#v2-cw-confirm');
      btn.disabled = true;
      try {
        const payload = previewMnemonic ? { mnemonic: previewMnemonic } : {};
        const res = await V2.apiPost('/api/v1/wallet/create', payload);
        const w = res.data || res.wallet || res;
        if (!w.address) throw new Error(res.message || 'Cüzdan oluşturulamadı');
        V2.saveWallet(w, true);
        V2.toast('Yeni cüzdanınız hazır!');
        V2.navigate('wallet');
      } catch (err) {
        V2.toast(err.message || 'Cüzdan oluşturulamadı', true);
      } finally {
        btn.disabled = false;
      }
    });

    container.querySelector('#v2-cw-import').addEventListener('submit', async (ev) => {
      ev.preventDefault();
      const secret = container.querySelector('#v2-imp-secret').value.trim();
      if (!secret) return;
      const btn = container.querySelector('#v2-imp-submit');
      btn.disabled = true;
      try {
        const isMnemonic = secret.split(/\s+/).length >= 12;
        const payload = isMnemonic ? { mnemonic: secret } : { private_key: secret };
        const res = await V2.apiPost('/api/v1/wallet/import', payload);
        const w = res.data || res.wallet || res;
        if (!w.address) throw new Error(res.message || 'Cüzdan içe aktarılamadı');
        V2.saveWallet({ ...w, mnemonic: isMnemonic ? secret : (w.mnemonic || ''), private_key: w.private_key || (!isMnemonic ? secret : '') }, true);
        V2.toast('Cüzdan başarıyla içe aktarıldı!');
        V2.navigate('wallet');
      } catch (err) {
        V2.toast(err.message || 'İçe aktarma başarısız', true);
      } finally {
        btn.disabled = false;
      }
    });

    await loadPreview();
  };

  /* ── 5. SPACE — SOSYAL AKIŞ (space) ── */
  P.space = async function renderSpace(container) {
    container.className = 'v2-container narrow';
    const w = V2.state.wallet;

    container.innerHTML = `
      <div class="v2-page-head">
        <div>
          <h1 class="v2-page-title">Space</h1>
          <p class="v2-page-sub">Zincir üstü, sansürsüz ve sade sosyal akış.</p>
        </div>
        <div class="v2-pills">
          <button type="button" class="v2-pill active" data-sp-tab="feed">Akış</button>
          <button type="button" class="v2-pill" data-sp-tab="tags">Trend</button>
          <button type="button" class="v2-pill" data-sp-tab="notifs">Bildirimler</button>
        </div>
      </div>

      ${w ? `
        <form class="v2-card v2-stack" id="v2-space-compose">
          <textarea class="v2-textarea" id="v2-space-text" maxlength="500" placeholder="Zincire kalıcı bir şey yazın... (#etiket kullanabilirsiniz)" style="min-height:76px;"></textarea>
          <div class="v2-row between">
            <span style="font-size:12px;color:var(--v2-text-muted);">${V2.esc(w.primary_bns || V2.shortAddr(w.address))}</span>
            <button type="submit" class="v2-btn v2-btn-primary sm" id="v2-space-post-btn">
              <span class="material-symbols-outlined" style="font-size:17px;">send</span>
              <span>Paylaş</span>
            </button>
          </div>
        </form>
      ` : ''}

      <div class="v2-stack" id="v2-space-content">
        <div class="v2-empty"><div class="v2-empty-desc">Space akışı yükleniyor...</div></div>
      </div>
    `;

    const contentEl = container.querySelector('#v2-space-content');

    const loadFeed = async (tagFilter = '') => {
      contentEl.innerHTML = V2.skeletonRows(4);
      try {
        const q = tagFilter ? ('?tag=' + encodeURIComponent(tagFilter)) : '';
        const res = await V2.apiGet('/api/v1/space/feed' + q);
        const posts = V2.unwrapList(res, 'posts');
        if (!posts.length) {
          contentEl.innerHTML = `
            <div class="v2-empty">
              <span class="material-symbols-outlined">forum</span>
              <div class="v2-empty-title">Henüz gönderi yok</div>
              <div class="v2-empty-desc">İlk gönderiyi paylaşarak Space akışını başlatabilirsiniz.</div>
            </div>
          `;
          return;
        }
        contentEl.innerHTML = posts.slice(0, 30).map((p) => {
          const author = p.author_bns || p.author_name || V2.shortAddr(p.author || p.address);
          const pid = p.id || p.post_id || '';
          const authorAddr = p.author || p.address || '';
          const avUrl = p.avatar_url || (p.author_avatar && p.author_avatar.image_url) || '';
          const avatarHtml = avUrl
            ? `<img src="${V2.esc(avUrl)}" alt="" loading="lazy">`
            : `<span>${V2.esc(String(author).slice(0, 2).toUpperCase())}</span>`;
          return `
            <article class="v2-post">
              <div class="v2-row between">
                <button type="button" class="v2-row" data-open-profile="${V2.esc(authorAddr)}" style="background:none;border:none;color:inherit;cursor:pointer;padding:0;text-align:left;">
                  <span class="v2-avatar">${avatarHtml}</span>
                  <div>
                    <div style="font-weight:600;font-size:14px;">${V2.esc(author)}</div>
                    <div style="font-size:12px;color:var(--v2-text-muted);">${V2.esc(V2.timeAgo(p.timestamp || p.created_at))}</div>
                  </div>
                </button>
              </div>
              <div class="v2-post-body">${V2.esc(p.content || p.text || '')}</div>
              <div class="v2-post-actions">
                <button type="button" class="v2-btn v2-btn-ghost xs" data-open-post="${V2.esc(pid)}">
                  <span class="material-symbols-outlined" style="font-size:16px;">chat_bubble</span>
                  <span>${V2.esc(p.comment_count ?? (p.comments ? p.comments.length : 0))}</span>
                </button>
                <span class="v2-btn v2-btn-ghost xs" style="cursor:default;">
                  <span class="material-symbols-outlined" style="font-size:16px;">favorite</span>
                  <span>${V2.esc(p.likes_count ?? p.likes ?? 0)}</span>
                </span>
              </div>
            </article>
          `;
        }).join('');
      } catch (_e) {
        contentEl.innerHTML = `<div class="v2-empty"><div class="v2-empty-desc">Space akışı şu an alınamadı.</div></div>`;
      }
    };

    const loadTags = async () => {
      try {
        const res = await V2.apiGet('/api/v1/space/trending_tags');
        const tags = V2.unwrapList(res, 'tags');
        if (!tags.length) {
          contentEl.innerHTML = `<div class="v2-empty"><span class="material-symbols-outlined">tag</span><div class="v2-empty-title">Henüz trend etiket yok</div></div>`;
          return;
        }
        contentEl.innerHTML = `<div class="v2-card v2-stack">${tags.map((t) => {
          const name = typeof t === 'string' ? t : (t.tag || t.name || '');
          const cnt = typeof t === 'object' ? (t.count ?? '') : '';
          return `
            <button type="button" class="v2-list-item clickable" data-filter-tag="${V2.esc(name)}" style="width:100%;">
              <span style="font-weight:600;color:var(--v2-primary);">#${V2.esc(name.replace(/^#/, ''))}</span>
              <span class="v2-chip">${V2.esc(cnt)} gönderi</span>
            </button>
          `;
        }).join('')}</div>`;
      } catch (_e) {
        contentEl.innerHTML = `<div class="v2-empty"><div class="v2-empty-desc">Trend etiketler alınamadı.</div></div>`;
      }
    };

    const loadNotifs = async () => {
      if (!w) {
        contentEl.innerHTML = `<div class="v2-empty"><span class="material-symbols-outlined">notifications_off</span><div class="v2-empty-title">Bildirimler için cüzdan bağlayın</div></div>`;
        return;
      }
      try {
        const res = await V2.apiGet('/api/v1/rooms/notifications/' + encodeURIComponent(w.address));
        const items = V2.unwrapList(res, 'notifications');
        if (!items.length) {
          contentEl.innerHTML = `<div class="v2-empty"><span class="material-symbols-outlined">notifications_none</span><div class="v2-empty-title">Yeni bildirim yok</div><div class="v2-empty-desc">Bahsedilmeler, yanıtlar ve etkileşimler burada görünür.</div></div>`;
          return;
        }
        contentEl.innerHTML = `<div class="v2-card v2-stack">${items.map((n) => `
          <div class="v2-list-item">
            <div>
              <div style="font-weight:600;font-size:14px;">${V2.esc(n.title || n.type || 'Bildirim')}</div>
              <div style="font-size:13px;color:var(--v2-text-secondary);">${V2.esc(n.message || n.body || '')}</div>
            </div>
            <span style="font-size:11px;color:var(--v2-text-muted);">${V2.esc(V2.timeAgo(n.timestamp || n.created_at))}</span>
          </div>
        `).join('')}</div>`;
      } catch (_e) {
        contentEl.innerHTML = `<div class="v2-empty"><div class="v2-empty-desc">Bildirimler alınamadı.</div></div>`;
      }
    };

    container.querySelectorAll('[data-sp-tab]').forEach((btn) => {
      btn.addEventListener('click', () => {
        container.querySelectorAll('[data-sp-tab]').forEach((b) => b.classList.toggle('active', b === btn));
        const t = btn.getAttribute('data-sp-tab');
        if (t === 'feed') loadFeed();
        else if (t === 'tags') loadTags();
        else loadNotifs();
      });
    });

    contentEl.addEventListener('click', (ev) => {
      const tagBtn = ev.target.closest('[data-filter-tag]');
      if (tagBtn) {
        container.querySelectorAll('[data-sp-tab]').forEach((b) => b.classList.toggle('active', b.getAttribute('data-sp-tab') === 'feed'));
        loadFeed(tagBtn.getAttribute('data-filter-tag'));
        return;
      }
      const postBtn = ev.target.closest('[data-open-post]');
      if (postBtn) {
        V2.openPostModal(postBtn.getAttribute('data-open-post'));
        return;
      }
      const profBtn = ev.target.closest('[data-open-profile]');
      if (profBtn) {
        V2.openProfileModal(profBtn.getAttribute('data-open-profile'));
      }
    });

    const composeForm = container.querySelector('#v2-space-compose');
    if (composeForm) {
      composeForm.addEventListener('submit', async (ev) => {
        ev.preventDefault();
        const text = container.querySelector('#v2-space-text').value.trim();
        if (!text) return;
        if (!w.private_key) {
          V2.toast('Paylaşım için cüzdanın özel anahtarı ile içe aktarılmış olması gerekir.', true);
          return;
        }
        const btn = container.querySelector('#v2-space-post-btn');
        btn.disabled = true;
        try {
          const res = await V2.apiPost('/api/v1/space/post', {
            author: w.address,
            content: text,
            private_key: w.private_key
          });
          if (res.success === false) throw new Error(res.message || 'Gönderi paylaşılamadı');
          container.querySelector('#v2-space-text').value = '';
          V2.toast('Gönderi Space akışında yayınlandı!');
          await loadFeed();
        } catch (err) {
          V2.toast(err.message || 'Gönderi paylaşılamadı', true);
        } finally {
          btn.disabled = false;
        }
      });
    }

    await loadFeed();
  };

  /* ── 6. ODALAR / TOPLULUKLAR (rooms) ── */
  P.rooms = async function renderRooms(container) {
    container.className = 'v2-container';
    container.innerHTML = `
      <div class="v2-page-head">
        <div>
          <h1 class="v2-page-title">Odalar</h1>
          <p class="v2-page-sub">Topluluk odaları ve zincir üstü tartışma konuları.</p>
        </div>
      </div>
      <div id="v2-rooms-body" class="v2-stack">
        <div class="v2-empty"><div class="v2-empty-desc">Odalar yükleniyor...</div></div>
      </div>
    `;

    const body = container.querySelector('#v2-rooms-body');

    const loadRoomList = async () => {
      body.innerHTML = V2.skeletonRows(4);
      try {
        const res = await V2.apiGet('/api/v1/rooms');
        const rooms = V2.unwrapList(res, 'rooms');
        if (!rooms.length) {
          body.innerHTML = `<div class="v2-empty"><span class="material-symbols-outlined">forum</span><div class="v2-empty-title">Henüz oda bulunmuyor</div><div class="v2-empty-desc">Yeni topluluk odaları açıldığında burada sade kartlar halinde görünür.</div></div>`;
          return;
        }
        body.innerHTML = `<div class="v2-grid-2">${rooms.map((r) => {
          const avUrl = (r.avatar && r.avatar.image_url) || r.avatar_url || '';
          return `
          <button type="button" class="v2-card clickable" data-room-id="${V2.esc(r.id || r.room_id)}" style="text-align:left;cursor:pointer;">
            <div class="v2-row between">
              <div class="v2-row">
                <span class="v2-avatar">${avUrl ? `<img src="${V2.esc(avUrl)}" alt="" loading="lazy">` : `<span class="material-symbols-outlined">tag</span>`}</span>
                <div>
                  <div style="font-weight:600;font-size:15px;">${V2.esc(r.name || r.title || 'Oda')}</div>
                  <div style="font-size:12px;color:var(--v2-text-muted);">${V2.esc(r.topic_count ?? 0)} konu · ${V2.esc(V2.timeAgo(r.last_activity || r.created_at))}</div>
                </div>
              </div>
              <span class="material-symbols-outlined" style="color:var(--v2-text-muted);">chevron_right</span>
            </div>
            ${r.description ? `<p style="margin:10px 0 0;font-size:13px;color:var(--v2-text-secondary);">${V2.esc(r.description)}</p>` : ''}
          </button>
        `;
        }).join('')}</div>`;
      } catch (_e) {
        body.innerHTML = `<div class="v2-empty"><div class="v2-empty-desc">Odalar şu an alınamadı.</div></div>`;
      }
    };

    const loadRoomDetail = async (roomId) => {
      body.innerHTML = `<div class="v2-empty"><div class="v2-empty-desc">Oda konuları yükleniyor...</div></div>`;
      try {
        const res = await V2.apiGet('/api/v1/rooms/' + encodeURIComponent(roomId));
        const d = res.data || res;
        const topics = d.topics || [];
        body.innerHTML = `
          <div>
            <button type="button" class="v2-btn v2-btn-secondary sm" id="v2-room-back">
              <span class="material-symbols-outlined">arrow_back</span>
              <span>Tüm Odalar</span>
            </button>
          </div>
          <section class="v2-card">
            <h2 class="v2-card-title" style="font-size:20px;">${V2.esc(d.name || d.title || 'Oda')}</h2>
            ${d.description ? `<p class="v2-page-sub">${V2.esc(d.description)}</p>` : ''}
          </section>
          <section class="v2-card v2-stack">
            <div class="v2-card-title">Konular (${topics.length})</div>
            ${!topics.length ? `<div class="v2-empty"><div class="v2-empty-title">Bu odada henüz konu yok</div></div>` : topics.map((t) => `
              <div class="v2-list-item">
                <div>
                  <div style="font-weight:600;font-size:14px;">${V2.esc(t.title || t.subject || 'Konu')}</div>
                  <div style="font-size:12px;color:var(--v2-text-muted);">${V2.esc(V2.shortAddr(t.author))} · ${V2.esc(V2.timeAgo(t.timestamp || t.created_at))}</div>
                </div>
                <span class="v2-chip">${V2.esc(t.reply_count ?? 0)} yanıt</span>
              </div>
            `).join('')}
          </section>
        `;
        body.querySelector('#v2-room-back').addEventListener('click', loadRoomList);
      } catch (_e) {
        body.innerHTML = `<div class="v2-empty"><div class="v2-empty-desc">Oda detayı alınamadı.</div></div>`;
      }
    };

    body.addEventListener('click', (ev) => {
      const card = ev.target.closest('[data-room-id]');
      if (card) loadRoomDetail(card.getAttribute('data-room-id'));
    });

    await loadRoomList();
  };
})(window);
