/* ==========================================================================
   LockTrace UI v2 — Core Pages (Full Non-Custodial Functionality + Ultra Simple)
   Pages: home, wallet, send, create-wallet, space (incl. Avatars), rooms
   Zero Mock Data: 100% live /api/v1/* data + client-side ECDSA signing.
   ========================================================================== */

(function (global) {
  'use strict';

  const V2 = global.LTv2;
  const P = (V2.pages = V2.pages || {});

  function trimAmount(n) {
    return Number(n).toFixed(8).replace(/\.?0+$/, '') || '0';
  }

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
              <div style="font-size:12px;color:var(--v2-text-muted);">İsim al, sat &amp; teklif ver</div>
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
        <div class="v2-stack" id="v2-home-txs">${V2.skeletonRows(4)}</div>
      </section>
    `;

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
              <span class="v2-card-label">Aktif Cüzdan Bakiyesi ${w.is_burned ? '· YAKILMIŞ' : ''}</span>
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
              <span class="v2-chip ok">Non-Custodial · Sade</span>
              <h2 class="v2-card-title" style="font-size:19px;margin-top:8px;">Henüz bir cüzdan bağlamadınız</h2>
              <p class="v2-page-sub" style="margin-top:4px;">12 kelimelik yeni cüzdanınızı cihazınızda güvenle oluşturun veya mevcut cüzdanınızı içe aktarın.</p>
            </div>
            <button type="button" class="v2-btn v2-btn-primary" data-nav="create-wallet">Cüzdan Oluştur / Bağla</button>
          </div>
        </section>
      `;
    }

    await V2.refreshNetwork();
    const st = V2.state.stats || {};
    const statsEl = container.querySelector('#v2-home-stats');
    if (statsEl) {
      const priceText = V2.state.priceUsd ? ('$' + Number(V2.state.priceUsd).toFixed(4)) : '—';
      statsEl.innerHTML = `
        <div class="v2-stat"><span class="v2-stat-lbl">Blok Yüksekliği</span><span class="v2-stat-val mono">${V2.esc(V2.fmtNum(st.total_blocks ?? 0, 0))}</span></div>
        <div class="v2-stat"><span class="v2-stat-lbl">BCT Fiyatı</span><span class="v2-stat-val mono" style="color:var(--v2-primary);">${V2.esc(priceText)}</span></div>
        <div class="v2-stat"><span class="v2-stat-lbl">Toplam Cüzdan</span><span class="v2-stat-val mono">${V2.esc(V2.fmtNum(st.total_wallets ?? 0, 0))}</span></div>
        <div class="v2-stat"><span class="v2-stat-lbl">Toplam İşlem</span><span class="v2-stat-val mono">${V2.esc(V2.fmtNum(st.total_transactions ?? 0, 0))}</span></div>
      `;
    }

    const txBox = container.querySelector('#v2-home-txs');
    try {
      const res = await V2.apiGet('/api/v1/transactions/latest?limit=5');
      const list = V2.unwrapList(res, 'transactions');
      if (!list.length) {
        txBox.innerHTML = `<div class="v2-empty"><span class="material-symbols-outlined">receipt_long</span><div class="v2-empty-title">Henüz işlem yok</div></div>`;
      } else {
        txBox.innerHTML = list.slice(0, 5).map((tx) => {
          const toAddr = tx.receiver || tx.recipient || tx.to || '';
          const tType = String(tx.tx_type || tx.type || 'transfer').toUpperCase();
          return `
            <button type="button" class="v2-list-item clickable" data-open-tx="${V2.esc(tx.tx_hash || tx.hash || '')}" style="width:100%;text-align:left;">
              <div class="v2-row" style="min-width:0;">
                <span class="v2-avatar"><span class="material-symbols-outlined">swap_horiz</span></span>
                <div style="min-width:0;">
                  <div class="mono" style="font-size:12.5px;font-weight:600;">${V2.esc(V2.shortAddr(tx.sender || tx.from))} → ${V2.esc(V2.shortAddr(toAddr))}</div>
                  <div style="font-size:11.5px;color:var(--v2-text-muted);">${V2.esc(tType)} · ${V2.esc(V2.timeAgo(tx.timestamp))}</div>
                </div>
              </div>
              <div class="mono" style="font-weight:600;color:var(--v2-primary);white-space:nowrap;">${V2.esc(V2.fmtBct(tx.amount || 0))}</div>
            </button>
          `;
        }).join('');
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
          <span class="v2-avatar" style="width:52px;height:52px;"><span class="material-symbols-outlined" style="font-size:26px;">account_balance_wallet</span></span>
          <h1 class="v2-page-title" style="margin-top:6px;">Cüzdanınız Hazır Değil</h1>
          <p class="v2-page-sub" style="max-width:360px;">BCT göndermek, almak, Space'de paylaşım yapmak ve BNS almak için bir cüzdan oluşturun veya içe aktarın.</p>
          <div class="v2-row wrap" style="margin-top:10px;justify-content:center;">
            <button type="button" class="v2-btn v2-btn-primary" data-nav="create-wallet">Yeni Cüzdan Oluştur</button>
            <button type="button" class="v2-btn v2-btn-secondary" data-nav="create-wallet" data-sub="import">12 Kelime ile İçe Aktar</button>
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
        <div id="v2-w-burn-badge" hidden><span class="v2-chip err">Bu cüzdan kalıcı olarak yakılmış</span></div>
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
        <div class="v2-stack" id="v2-w-txs">${V2.skeletonRows(3)}</div>
      </section>

      <details class="v2-details">
        <summary><span style="color:var(--v2-error);">Gelişmiş: Cüzdanı Kalıcı Olarak Yak (Burn)</span><span class="material-symbols-outlined">expand_more</span></summary>
        <div class="v2-details-body v2-stack">
          <p class="v2-page-sub" style="margin:0;">Bu işlem geri alınamaz. Cüzdan zincir üzerinde kalıcı olarak kapatılır ve bakiyesi yakılır.</p>
          <button type="button" class="v2-btn v2-btn-danger sm" id="v2-w-burn-btn">Cüzdanı Kalıcı Olarak Yak</button>
        </div>
      </details>
    `;

    const loadWalletData = async () => {
      await Promise.all([V2.refreshNetwork(), V2.refreshBalance(true)]);
      const balEl = container.querySelector('#v2-w-bal');
      const usdEl = container.querySelector('#v2-w-usd');
      const burnBadge = container.querySelector('#v2-w-burn-badge');
      if (balEl) balEl.textContent = V2.fmtBct(V2.state.balance ?? 0);
      if (usdEl) usdEl.textContent = V2.fmtUsd(V2.state.balance ?? 0) || 'Canlı zincir bakiyesi';
      if (burnBadge) burnBadge.hidden = !w.is_burned;

      const txEl = container.querySelector('#v2-w-txs');
      if (!txEl) return;
      try {
        const res = await V2.apiGet('/api/v1/transactions/' + encodeURIComponent(w.address), { force: true, ttl: 0 });
        const list = V2.unwrapList(res, 'transactions');
        if (!list.length) {
          txEl.innerHTML = `<div class="v2-empty"><span class="material-symbols-outlined">history</span><div class="v2-empty-title">Henüz işlem geçmişi yok</div></div>`;
        } else {
          txEl.innerHTML = list.slice(0, 20).map((tx) => {
            const isOut = String(tx.sender || tx.from || '').toLowerCase() === w.address.toLowerCase();
            const peer = isOut ? (tx.receiver || tx.recipient || tx.to) : (tx.sender || tx.from);
            const sign = isOut ? '-' : '+';
            const color = isOut ? 'var(--v2-text)' : 'var(--v2-primary)';
            const tType = String(tx.tx_type || tx.type || 'transfer').toUpperCase();
            return `
              <button type="button" class="v2-list-item clickable" data-open-tx="${V2.esc(tx.tx_hash || tx.hash || '')}" style="width:100%;text-align:left;">
                <div class="v2-row" style="min-width:0;">
                  <span class="v2-avatar"><span class="material-symbols-outlined" style="color:${color};">${isOut ? 'north_east' : 'south_west'}</span></span>
                  <div style="min-width:0;">
                    <div style="font-weight:600;font-size:13.5px;">${isOut ? 'Gönderildi' : 'Alındı'} · ${V2.esc(tType)}</div>
                    <div class="mono" style="font-size:11.5px;color:var(--v2-text-muted);">${V2.esc(V2.shortAddr(peer))} · ${V2.esc(V2.timeAgo(tx.timestamp))}</div>
                  </div>
                </div>
                <div class="mono" style="font-weight:600;color:${color};white-space:nowrap;">${sign}${V2.esc(V2.fmtBct(tx.amount || 0))}</div>
              </button>
            `;
          }).join('');
        }
      } catch (_e) {
        txEl.innerHTML = `<div class="v2-empty"><div class="v2-empty-desc">İşlem geçmişi yüklenemedi.</div></div>`;
      }
    };

    container.querySelector('#v2-w-refresh').addEventListener('click', loadWalletData);
    container.querySelector('#v2-w-burn-btn').addEventListener('click', async (ev) => {
      if (!global.confirm('Bu cüzdanı KALICI olarak yakmak istediğinize emin misiniz? Bu işlem geri alınamaz!')) return;
      const btn = ev.currentTarget;
      btn.disabled = true;
      try {
        const auth = await V2.signAction(`WALLET_BURN:${w.address}:PERMANENT_IRREVERSIBLE_DESTROY`, true);
        const r = await V2.apiPost('/api/v1/wallet/burn', { address: w.address, ...auth });
        if (r.success === false) throw new Error(r.message || 'Yakma işlemi başarısız');
        V2.toast('Cüzdan kalıcı olarak yakıldı.');
        await loadWalletData();
      } catch (err) {
        V2.toast(err.message || 'Yakma işlemi başarısız', true);
      } finally {
        btn.disabled = false;
      }
    });

    await loadWalletData();
  };

  /* ── 3. PARA GÖNDER (send — 100% Non-Custodial Signed TX) ── */
  P.send = async function renderSend(container) {
    container.className = 'v2-container narrow';
    const w = V2.state.wallet;
    if (w) await V2.refreshBalance();
    const avail = Number(V2.state.balance ?? 0);

    container.innerHTML = `
      <div class="v2-page-head">
        <div>
          <h1 class="v2-page-title">Para Gönder</h1>
          <p class="v2-page-sub">BCT adresi veya <span class="mono">.bct</span> BNS adıyla cihazda imzalayarak gönderin (Min: 3 BCT).</p>
        </div>
      </div>

      ${!w ? `
        <div class="v2-empty">
          <span class="material-symbols-outlined">lock</span>
          <div class="v2-empty-title">Gönderim için cüzdan gerekli</div>
          <button type="button" class="v2-btn v2-btn-primary sm" data-nav="create-wallet">Cüzdan Oluştur / İçe Aktar</button>
        </div>
      ` : `
        <form class="v2-card v2-stack" id="v2-send-form">
          <div class="v2-field">
            <div class="v2-row between">
              <label class="v2-label" for="v2-send-to">Alıcı (BCT Adresi veya isim.bct)</label>
              <button type="button" class="v2-btn v2-btn-secondary xs" id="v2-qr-scan-btn">
                <span class="material-symbols-outlined" style="font-size:15px;">qr_code_scanner</span>
                <span>QR Tara</span>
              </button>
            </div>
            <input class="v2-input mono" id="v2-send-to" type="text" placeholder="BCT... veya ornek.bct" required autocomplete="off">
            <div id="v2-send-resolved" style="font-size:12px;color:var(--v2-primary);" hidden></div>
            <div id="v2-qr-box" class="v2-card compact v2-stack" hidden>
              <div id="v2-qr-reader" style="width:100%;border-radius:12px;overflow:hidden;"></div>
              <button type="button" class="v2-btn v2-btn-ghost xs" id="v2-qr-stop-btn">Kamerayı Kapat</button>
            </div>
          </div>

          <div class="v2-field">
            <div class="v2-row between">
              <label class="v2-label" for="v2-send-amt">Tutar (BCT · Min 3)</label>
              <span class="mono" style="font-size:11.5px;color:var(--v2-text-muted);">Mevcut: ${V2.esc(V2.fmtBct(avail))}</span>
            </div>
            <input class="v2-input lg mono" id="v2-send-amt" type="number" step="any" min="3" placeholder="3.00" required>
            <div class="v2-row wrap" style="margin-top:4px;">
              <button type="button" class="v2-btn v2-btn-secondary xs" data-pct="0.25">%25</button>
              <button type="button" class="v2-btn v2-btn-secondary xs" data-pct="0.50">%50</button>
              <button type="button" class="v2-btn v2-btn-secondary xs" data-pct="0.75">%75</button>
              <button type="button" class="v2-btn v2-btn-secondary xs" data-pct="1">MAX</button>
            </div>
          </div>

          <div class="v2-list-item">
            <span style="font-size:12.5px;color:var(--v2-text-secondary);">İmza &amp; Güvenlik</span>
            <span class="v2-chip ok">Cihazda SECP256k1</span>
          </div>

          <button type="submit" class="v2-btn v2-btn-primary block" id="v2-send-submit">
            <span class="material-symbols-outlined">send</span>
            <span>Transferi İmzala ve Gönder</span>
          </button>
        </form>
      `}
    `;

    if (!w) return;

    const toInput = container.querySelector('#v2-send-to');
    const resolvedEl = container.querySelector('#v2-send-resolved');
    const amtInput = container.querySelector('#v2-send-amt');
    let resolvedAddr = '';
    let qrScanner = null;

    const stopQr = async () => {
      const box = container.querySelector('#v2-qr-box');
      if (qrScanner) {
        try { await qrScanner.stop(); } catch (_e) {}
        try { qrScanner.clear(); } catch (_e) {}
        qrScanner = null;
      }
      if (box) box.hidden = true;
    };

    const scanBtn = container.querySelector('#v2-qr-scan-btn');
    const stopBtn = container.querySelector('#v2-qr-stop-btn');
    if (stopBtn) stopBtn.addEventListener('click', stopQr);
    if (scanBtn) {
      scanBtn.addEventListener('click', async () => {
        const box = container.querySelector('#v2-qr-box');
        if (!box.hidden) { await stopQr(); return; }
        scanBtn.disabled = true;
        try {
          const Html5QrcodeCls = await V2.ensureHtml5Qrcode();
          box.hidden = false;
          qrScanner = new Html5QrcodeCls('v2-qr-reader');
          await qrScanner.start(
            { facingMode: 'environment' },
            { fps: 10, qrbox: { width: 210, height: 210 } },
            async (decoded) => {
              const raw = String(decoded || '').trim();
              let addr = raw;
              let reqAmt = '';
              if (/^locktrace:/i.test(raw)) {
                const body = raw.replace(/^locktrace:/i, '');
                const parts = body.split('?');
                addr = parts[0].trim();
                if (parts[1]) {
                  const sp = new URLSearchParams(parts[1]);
                  reqAmt = sp.get('amount') || '';
                }
              }
              toInput.value = addr;
              if (reqAmt && Number(reqAmt) > 0) amtInput.value = reqAmt;
              await stopQr();
              V2.toast('QR kod okundu!');
              resolveTarget().catch(() => {});
            },
            () => {}
          );
        } catch (err) {
          V2.toast(err.message || 'Kamera başlatılamadı', true);
          await stopQr();
        } finally {
          scanBtn.disabled = false;
        }
      });
    }

    const resolveTarget = async () => {
      const val = toInput.value.trim();
      resolvedAddr = '';
      resolvedEl.hidden = true;
      if (val.toLowerCase().endsWith('.bct')) {
        const res = await V2.apiGet('/api/v1/bns/lookup/' + encodeURIComponent(val));
        const owner = res.data?.owner || res.owner || res.address;
        if (!owner) throw new Error('BNS adı bulunamadı: ' + val);
        resolvedAddr = owner;
        resolvedEl.textContent = 'Çözümlendi: ' + owner;
        resolvedEl.hidden = false;
        return owner;
      }
      return val;
    };

    container.querySelectorAll('[data-pct]').forEach((btn) => {
      btn.addEventListener('click', () => {
        const pct = Number(btn.getAttribute('data-pct'));
        const val = Math.max(0, avail * pct);
        amtInput.value = val ? Number(val.toFixed(6)) : '';
      });
    });

    toInput.addEventListener('blur', () => { resolveTarget().catch(() => {}); });

    container.querySelector('#v2-send-form').addEventListener('submit', async (ev) => {
      ev.preventDefault();
      const amount = Number(amtInput.value);
      if (!Number.isFinite(amount) || amount < 3) {
        V2.toast('Minimum transfer tutarı 3.0 BCT olmalıdır.', true);
        return;
      }
      const btn = container.querySelector('#v2-send-submit');
      btn.disabled = true;
      try {
        const target = resolvedAddr || (await resolveTarget());
        if (!target) throw new Error('Geçerli bir alıcı adresi girin.');
        const amtStr = trimAmount(amount);
        const auth = await V2.signAction(`TX:mainnet:${w.address}:${target}:${amtStr}`, true);
        const res = await V2.apiPost('/api/v1/transaction', {
          sender: w.address,
          receiver: target,
          amount: Number(amtStr),
          ...auth
        });
        if (res.success === false) throw new Error(res.message || 'Transfer başarısız');
        V2.toast('Transfer imzalandı ve ağa iletildi!');
        ev.target.reset();
        resolvedAddr = '';
        resolvedEl.hidden = true;
        await V2.refreshBalance(true);
      } catch (err) {
        V2.toast(err.message || 'Transfer gönderilemedi', true);
      } finally {
        btn.disabled = false;
      }
    });
  };

  /* ── 4. CÜZDAN OLUŞTUR / İÇE AKTAR (100% Client-Side Non-Custodial + Human Challenge) ── */
  P['create-wallet'] = async function renderCreateWallet(container, opts) {
    container.className = 'v2-container narrow';
    const initialMode = (opts && opts.sub === 'import') ? 'import' : 'create';

    container.innerHTML = `
      <div class="v2-page-head">
        <div>
          <h1 class="v2-page-title">Cüzdan Yönetimi</h1>
          <p class="v2-page-sub">Anahtarlarınız yalnızca cihazınızda üretilir; sunucuya asla gönderilmez.</p>
        </div>
        <div class="v2-pills" role="tablist">
          <button type="button" class="v2-pill ${initialMode === 'create' ? 'active' : ''}" data-cw-tab="create">Yeni Cüzdan</button>
          <button type="button" class="v2-pill ${initialMode === 'import' ? 'active' : ''}" data-cw-tab="import">İçe Aktar</button>
        </div>
      </div>

      <section class="v2-card v2-stack" id="v2-cw-create" ${initialMode === 'import' ? 'hidden' : ''}>
        <div class="v2-card-title">12 Kelimelik Non-Custodial Cüzdan</div>
        <p class="v2-page-sub" style="margin:0;">Bu 12 kelime cihazınızda rastgele üretildi. Güvenli bir yere kaydedin.</p>
        <div class="v2-word-grid" id="v2-cw-words"></div>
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
          <span>Cüzdanı Ağa Kaydet ve Kullan</span>
        </button>
      </section>

      <form class="v2-card v2-stack" id="v2-cw-import" ${initialMode === 'create' ? 'hidden' : ''}>
        <div class="v2-card-title">Mevcut Cüzdanı İçe Aktar</div>
        <p class="v2-page-sub" style="margin:0;">12 kelimeniz veya özel anahtarınız cihazda çözümlenir; ağa sadece açık adresiniz bildirilir.</p>
        <div class="v2-field">
          <label class="v2-label" for="v2-imp-secret">12 Kelimelik Kurtarma İfadesi veya 64 Karakter Özel Anahtar</label>
          <textarea class="v2-textarea mono" id="v2-imp-secret" placeholder="kelime1 kelime2 kelime3 ..." required></textarea>
        </div>
        <button type="submit" class="v2-btn v2-btn-primary block" id="v2-imp-submit">
          <span class="material-symbols-outlined">login</span>
          <span>Cüzdanı İçe Aktar</span>
        </button>
      </form>
    `;

    let previewMnemonic = '';
    const genLocalWords = () => {
      const box = container.querySelector('#v2-cw-words');
      try {
        previewMnemonic = V2.generateMnemonic();
        const words = previewMnemonic.split(/\s+/).filter(Boolean);
        box.innerHTML = words.map((w, i) => `<div class="v2-word-pill"><span class="v2-word-num">${i + 1}.</span><span>${V2.esc(w)}</span></div>`).join('');
      } catch (err) {
        box.innerHTML = `<div class="v2-word-pill" style="grid-column:1/-1;">${V2.esc(err.message)}</div>`;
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
    container.querySelector('#v2-cw-regen').addEventListener('click', genLocalWords);

    container.querySelector('#v2-cw-confirm').addEventListener('click', async () => {
      const btn = container.querySelector('#v2-cw-confirm');
      btn.disabled = true;
      btn.textContent = 'Doğrulama hesaplanıyor…';
      try {
        const derived = V2.deriveWalletFromMnemonic(previewMnemonic);
        const chRes = await V2.apiGet('/api/v1/auth/human-challenge', { force: true, ttl: 0 });
        const ch = chRes.data || chRes;
        const humanNonce = await V2.solveHumanChallenge(ch);
        const res = await V2.apiPost('/api/v1/wallet/create', {
          address: derived.address,
          public_key: derived.public_key,
          human_challenge: {
            challenge_id: ch.challenge_id,
            salt: ch.salt,
            difficulty_bits: ch.difficulty_bits,
            expires_at: ch.expires_at,
            sig: ch.sig
          },
          human_nonce: humanNonce
        });
        if (res.success === false) throw new Error(res.message || 'Cüzdan oluşturulamadı');
        V2.saveWallet(derived, true);
        V2.toast('Yeni cüzdanınız güvenle oluşturuldu!');
        V2.navigate('wallet');
      } catch (err) {
        V2.toast(err.message || 'Cüzdan oluşturulamadı', true);
      } finally {
        btn.disabled = false;
        btn.innerHTML = '<span class="material-symbols-outlined">check_circle</span><span>Cüzdanı Ağa Kaydet ve Kullan</span>';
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
        const derived = isMnemonic
          ? V2.deriveWalletFromMnemonic(secret)
          : V2.deriveWalletFromPrivateKey(secret);
        const res = await V2.apiPost('/api/v1/wallet/import', {
          address: derived.address,
          public_key: derived.public_key
        });
        if (res.success === false) throw new Error(res.message || 'Cüzdan içe aktarılamadı');
        V2.saveWallet(derived, true);
        V2.toast('Cüzdan başarıyla içe aktarıldı!');
        V2.navigate('wallet');
      } catch (err) {
        V2.toast(err.message || 'İçe aktarma başarısız', true);
      } finally {
        btn.disabled = false;
      }
    });

    genLocalWords();
  };

  /* ── 5. SPACE — SOSYAL AKIŞ, BEĞENİ, AVATAR STÜDYO & BİLDİRİMLER ── */
  P.space = async function renderSpace(container) {
    container.className = 'v2-container narrow';
    const w = V2.state.wallet;

    container.innerHTML = `
      <div class="v2-page-head">
        <div>
          <h1 class="v2-page-title">Space</h1>
          <p class="v2-page-sub">Zincir üstü sosyal akış, avatar stüdyosu ve bildirimler.</p>
        </div>
        <div class="v2-pills">
          <button type="button" class="v2-pill active" data-sp-tab="feed">Akış</button>
          <button type="button" class="v2-pill" data-sp-tab="tags">Trend</button>
          <button type="button" class="v2-pill" data-sp-tab="avatars">Avatarlar</button>
          <button type="button" class="v2-pill" data-sp-tab="notifs">Bildirimler</button>
        </div>
      </div>

      ${w ? `
        <form class="v2-card v2-stack" id="v2-space-compose">
          <textarea class="v2-textarea" id="v2-space-text" maxlength="500" placeholder="Zincire kalıcı bir şey yazın... (#etiket kullanabilirsiniz)" style="min-height:72px;"></textarea>
          <div class="v2-row between">
            <span style="font-size:12px;color:var(--v2-text-muted);">${V2.esc(w.primary_bns || V2.shortAddr(w.address))}</span>
            <button type="submit" class="v2-btn v2-btn-primary sm" id="v2-space-post-btn">
              <span class="material-symbols-outlined" style="font-size:17px;">send</span>
              <span>Paylaş</span>
            </button>
          </div>
        </form>
      ` : ''}

      <div class="v2-stack" id="v2-space-content">${V2.skeletonRows(4)}</div>
    `;

    const contentEl = container.querySelector('#v2-space-content');

    const loadFeed = async (tagFilter = '') => {
      contentEl.innerHTML = V2.skeletonRows(4);
      try {
        const q = tagFilter ? ('?tag=' + encodeURIComponent(tagFilter)) : '';
        const res = await V2.apiGet('/api/v1/space/feed' + q);
        const posts = V2.unwrapList(res, 'posts');
        if (!posts.length) {
          contentEl.innerHTML = `<div class="v2-empty"><span class="material-symbols-outlined">forum</span><div class="v2-empty-title">Henüz gönderi yok</div></div>`;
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
                    <div style="font-size:11.5px;color:var(--v2-text-muted);">${V2.esc(V2.timeAgo(p.timestamp || p.created_at))}</div>
                  </div>
                </button>
              </div>
              <div class="v2-post-body">${V2.esc(p.content || p.text || '')}</div>
              <div class="v2-post-actions">
                <button type="button" class="v2-btn v2-btn-ghost xs" data-open-post="${V2.esc(pid)}">
                  <span class="material-symbols-outlined" style="font-size:16px;">chat_bubble</span>
                  <span>${V2.esc(p.comment_count ?? (p.comments ? p.comments.length : 0))}</span>
                </button>
                <button type="button" class="v2-btn v2-btn-ghost xs" data-like-post="${V2.esc(pid)}">
                  <span class="material-symbols-outlined" style="font-size:16px;">favorite</span>
                  <span>${V2.esc(p.likes_count ?? p.likes ?? 0)}</span>
                </button>
              </div>
            </article>
          `;
        }).join('');
      } catch (_e) {
        contentEl.innerHTML = `<div class="v2-empty"><div class="v2-empty-desc">Space akışı şu an alınamadı.</div></div>`;
      }
    };

    const loadTags = async () => {
      contentEl.innerHTML = V2.skeletonRows(3);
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

    const loadAvatars = async () => {
      contentEl.innerHTML = V2.skeletonRows(3);
      try {
        const q = w ? ('?address=' + encodeURIComponent(w.address)) : '';
        const res = await V2.apiGet('/api/v1/avatars/catalog' + q, { force: true, ttl: 0 });
        const d = res.data || res;
        const owned = Array.isArray(d.owned_avatars || d.owned) ? (d.owned_avatars || d.owned) : [];
        const items = Array.isArray(d.artworks || d.base_artworks || d.catalog) ? (d.artworks || d.base_artworks || d.catalog) : [];
        const eqId = d.equipped_variant_id || (d.equipped && d.equipped.variant_id) || '';

        contentEl.innerHTML = `
          ${owned.length ? `
            <section class="v2-card v2-stack">
              <div class="v2-card-title">Sahip Olduğum Avatarlar (${owned.length})</div>
              <div class="v2-grid-2">
                ${owned.map((a) => `
                  <div class="v2-list-item">
                    <div class="v2-row">
                      <span class="v2-avatar" style="background:${V2.esc(a.bg_color || '#2a2a2c')};">
                        ${a.image_url ? `<img src="${V2.esc(a.image_url)}" alt="">` : ''}
                      </span>
                      <div>
                        <div style="font-weight:600;font-size:13px;">${V2.esc(a.name_tr || a.name || a.base_id)}</div>
                        <div class="mono" style="font-size:10.5px;color:var(--v2-text-muted);">${V2.esc(a.variant_id || '')}</div>
                      </div>
                    </div>
                    <button type="button" class="v2-btn ${eqId === a.variant_id ? 'v2-btn-secondary' : 'v2-btn-primary'} xs" data-equip-avatar="${V2.esc(eqId === a.variant_id ? '' : a.variant_id)}">
                      ${eqId === a.variant_id ? 'Çıkar' : 'Kullan'}
                    </button>
                  </div>
                `).join('')}
              </div>
            </section>
          ` : ''}
          <section class="v2-card v2-stack">
            <div class="v2-card-title">Avatar Koleksiyonu (Soulbound Mint)</div>
            <div class="v2-grid-2">
              ${items.slice(0, 16).map((a) => `
                <div class="v2-list-item">
                  <div class="v2-row">
                    <span class="v2-avatar">${a.image_url ? `<img src="${V2.esc(a.image_url)}" alt="" loading="lazy">` : ''}</span>
                    <div>
                      <div style="font-weight:600;font-size:13px;">${V2.esc(a.name_tr || a.name || a.base_id)}</div>
                      <div class="mono" style="font-size:11px;color:var(--v2-primary);">${V2.esc(V2.fmtBct(a.current_price ?? a.base_price ?? 0.1))}</div>
                    </div>
                  </div>
                  <button type="button" class="v2-btn v2-btn-primary xs" data-mint-avatar="${V2.esc(a.base_id || a.id)}">Mint Et</button>
                </div>
              `).join('')}
            </div>
          </section>
        `;
      } catch (_e) {
        contentEl.innerHTML = `<div class="v2-empty"><div class="v2-empty-desc">Avatar kataloğu alınamadı.</div></div>`;
      }
    };

    const loadNotifs = async () => {
      if (!w) {
        contentEl.innerHTML = `<div class="v2-empty"><span class="material-symbols-outlined">notifications_off</span><div class="v2-empty-title">Bildirimler için cüzdan bağlayın</div></div>`;
        return;
      }
      contentEl.innerHTML = V2.skeletonRows(3);
      try {
        const res = await V2.apiGet('/api/v1/rooms/notifications/' + encodeURIComponent(w.address));
        const items = V2.unwrapList(res, 'notifications');
        if (!items.length) {
          contentEl.innerHTML = `<div class="v2-empty"><span class="material-symbols-outlined">notifications_none</span><div class="v2-empty-title">Yeni bildirim yok</div></div>`;
          return;
        }
        contentEl.innerHTML = `<div class="v2-card v2-stack">${items.map((n) => `
          <div class="v2-list-item">
            <div>
              <div style="font-weight:600;font-size:13.5px;">${V2.esc(n.title || n.type || 'Bildirim')}</div>
              <div style="font-size:12.5px;color:var(--v2-text-secondary);">${V2.esc(n.message || n.body || '')}</div>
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
        else if (t === 'avatars') loadAvatars();
        else loadNotifs();
      });
    });

    contentEl.addEventListener('click', async (ev) => {
      const tagBtn = ev.target.closest('[data-filter-tag]');
      if (tagBtn) {
        container.querySelectorAll('[data-sp-tab]').forEach((b) => b.classList.toggle('active', b.getAttribute('data-sp-tab') === 'feed'));
        loadFeed(tagBtn.getAttribute('data-filter-tag'));
        return;
      }
      const postBtn = ev.target.closest('[data-open-post]');
      if (postBtn) { V2.openPostModal(postBtn.getAttribute('data-open-post')); return; }

      const profBtn = ev.target.closest('[data-open-profile]');
      if (profBtn) { V2.openProfileModal(profBtn.getAttribute('data-open-profile')); return; }

      const likeBtn = ev.target.closest('[data-like-post]');
      if (likeBtn) {
        const pid = likeBtn.getAttribute('data-like-post');
        if (!V2.state.wallet) { V2.toast('Beğenmek için cüzdan bağlayın.', true); return; }
        likeBtn.disabled = true;
        try {
          const auth = await V2.signAction(`SPACE_LIKE:${V2.state.wallet.address}:${pid}`, true);
          const r = await V2.apiPost('/api/v1/space/like', { liker: V2.state.wallet.address, post_id: pid, ...auth });
          if (r.success === false) throw new Error(r.message || 'Beğenilemedi');
          V2.toast('Beğenildi!');
          loadFeed();
        } catch (err) { V2.toast(err.message || 'Beğenilemedi', true); }
        finally { likeBtn.disabled = false; }
        return;
      }

      const mintBtn = ev.target.closest('[data-mint-avatar]');
      if (mintBtn) {
        const baseId = String(mintBtn.getAttribute('data-mint-avatar') || '').toUpperCase();
        const bg = '#10B981';
        const variantId = `${baseId}-${bg.slice(1)}`;
        mintBtn.disabled = true;
        try {
          const activeW = V2.state.wallet;
          const auth = await V2.signAction(`AVATAR_MINT:${activeW.address}:${variantId}`, true);
          const r = await V2.apiPost('/api/v1/avatars/mint', { buyer: activeW.address, base_id: baseId, bg_color: bg, auto_equip: true, ...auth });
          if (r.success === false) throw new Error(r.message || 'Mint başarısız');
          V2.toast('Avatar mint edildi ve profilinize takıldı!');
          loadAvatars();
        } catch (err) { V2.toast(err.message || 'Mint başarısız', true); }
        finally { mintBtn.disabled = false; }
        return;
      }

      const eqBtn = ev.target.closest('[data-equip-avatar]');
      if (eqBtn) {
        const vid = String(eqBtn.getAttribute('data-equip-avatar') || '').toUpperCase();
        eqBtn.disabled = true;
        try {
          const activeW = V2.state.wallet;
          const auth = await V2.signAction(`AVATAR_EQUIP:${activeW.address}:${vid}`, true);
          const r = await V2.apiPost('/api/v1/avatars/equip', { owner: activeW.address, variant_id: vid, ...auth });
          if (r.success === false) throw new Error(r.message || 'Güncellenemedi');
          V2.toast(vid ? 'Avatar takıldı!' : 'Avatar çıkarıldı');
          loadAvatars();
        } catch (err) { V2.toast(err.message || 'İşlem başarısız', true); }
        finally { eqBtn.disabled = false; }
      }
    });

    const composeForm = container.querySelector('#v2-space-compose');
    if (composeForm) {
      composeForm.addEventListener('submit', async (ev) => {
        ev.preventDefault();
        const text = container.querySelector('#v2-space-text').value.trim();
        if (!text) return;
        const btn = container.querySelector('#v2-space-post-btn');
        btn.disabled = true;
        try {
          const auth = await V2.signAction(`SPACE_POST:${w.address}:${text}`, true);
          const res = await V2.apiPost('/api/v1/space/post', { author: w.address, content: text, ...auth });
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

  /* ── 6. ODALAR / TOPLULUKLAR (Create Room, Create Topic, Replies & Upvote) ── */
  P.rooms = async function renderRooms(container) {
    container.className = 'v2-container';
    container.innerHTML = `
      <div class="v2-page-head">
        <div>
          <h1 class="v2-page-title">Odalar</h1>
          <p class="v2-page-sub">Topluluk odaları, konular, yanıtlar ve oylamalar.</p>
        </div>
        <button type="button" class="v2-btn v2-btn-primary sm" id="v2-new-room-btn">
          <span class="material-symbols-outlined">add</span>
          <span>Yeni Oda</span>
        </button>
      </div>
      <div id="v2-rooms-body" class="v2-stack">${V2.skeletonRows(4)}</div>
    `;

    const body = container.querySelector('#v2-rooms-body');

    container.querySelector('#v2-new-room-btn').addEventListener('click', () => {
      V2.openModal('Yeni Oda Oluştur', `
        <form class="v2-stack" id="v2-create-room-form">
          <div class="v2-field">
            <label class="v2-label" for="v2-rm-name">Oda Adı</label>
            <input class="v2-input" id="v2-rm-name" type="text" maxlength="40" placeholder="Örn: LockTrace Geliştiriciler" required>
          </div>
          <div class="v2-field">
            <label class="v2-label" for="v2-rm-desc">Açıklama</label>
            <textarea class="v2-textarea" id="v2-rm-desc" maxlength="240" placeholder="Bu oda ne hakkında?" required></textarea>
          </div>
          <button type="submit" class="v2-btn v2-btn-primary block" id="v2-rm-submit">Odayı İmzala ve Oluştur</button>
        </form>
      `);
      const f = document.getElementById('v2-create-room-form');
      if (f) {
        f.addEventListener('submit', async (ev) => {
          ev.preventDefault();
          const name = document.getElementById('v2-rm-name').value.trim();
          const desc = document.getElementById('v2-rm-desc').value.trim();
          const btn = document.getElementById('v2-rm-submit');
          btn.disabled = true;
          try {
            const qRes = await V2.apiGet('/api/v1/rooms/quote?name=' + encodeURIComponent(name) + '&has_avatar=false', { force: true, ttl: 0 });
            const slug = (qRes.data && qRes.data.slug) || qRes.slug || name.toLowerCase().replace(/[^a-z0-9]+/g, '-');
            const w = V2.state.wallet;
            const auth = await V2.signAction(`ROOM_CREATE:${w.address}:${slug}:${desc}:NONE`, true);
            const r = await V2.apiPost('/api/v1/rooms', { creator: w.address, name, description: desc, ...auth });
            if (r.success === false) throw new Error(r.message || 'Oda oluşturulamadı');
            V2.toast('Yeni oda oluşturuldu!');
            V2.closeModal();
            loadRoomList();
          } catch (err) { V2.toast(err.message || 'Oda oluşturulamadı', true); }
          finally { btn.disabled = false; }
        });
      }
    });

    const loadRoomList = async () => {
      body.innerHTML = V2.skeletonRows(4);
      try {
        const res = await V2.apiGet('/api/v1/rooms');
        const rooms = V2.unwrapList(res, 'rooms');
        if (!rooms.length) {
          body.innerHTML = `<div class="v2-empty"><span class="material-symbols-outlined">forum</span><div class="v2-empty-title">Henüz oda bulunmuyor</div></div>`;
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
                    <div style="font-weight:600;font-size:14.5px;">${V2.esc(r.name || r.title || 'Oda')}</div>
                    <div style="font-size:11.5px;color:var(--v2-text-muted);">${V2.esc(r.topic_count ?? 0)} konu · ${V2.esc(V2.timeAgo(r.last_activity || r.created_at))}</div>
                  </div>
                </div>
                <span class="material-symbols-outlined" style="color:var(--v2-text-muted);">chevron_right</span>
              </div>
              ${r.description ? `<p style="margin:8px 0 0;font-size:12.5px;color:var(--v2-text-secondary);">${V2.esc(r.description)}</p>` : ''}
            </button>
          `;
        }).join('')}</div>`;
      } catch (_e) {
        body.innerHTML = `<div class="v2-empty"><div class="v2-empty-desc">Odalar şu an alınamadı.</div></div>`;
      }
    };

    const loadTopicDetail = async (roomId, topicId) => {
      body.innerHTML = V2.skeletonRows(3);
      try {
        const res = await V2.apiGet('/api/v1/rooms/topics/' + encodeURIComponent(topicId), { force: true, ttl: 0 });
        const t = res.data || res;
        const replies = Array.isArray(t.replies) ? t.replies : [];
        const tid = String(t.id || t.topic_id || topicId).trim();
        body.innerHTML = `
          <div>
            <button type="button" class="v2-btn v2-btn-secondary sm" id="v2-topic-back">
              <span class="material-symbols-outlined">arrow_back</span>
              <span>Odaya Dön</span>
            </button>
          </div>
          <section class="v2-card v2-stack">
            <div class="v2-row between wrap">
              <h2 class="v2-card-title" style="font-size:18px;">${V2.esc(t.title || 'Konu')}</h2>
              <button type="button" class="v2-btn v2-btn-secondary xs" id="v2-topic-upvote">
                <span class="material-symbols-outlined" style="font-size:16px;">thumb_up</span>
                <span>${V2.esc(t.upvotes_count ?? t.upvotes ?? 0)}</span>
              </button>
            </div>
            <div class="v2-post-body">${V2.esc(t.content || '')}</div>
          </section>
          ${V2.state.wallet ? `
            <form class="v2-card v2-row" id="v2-topic-reply-form">
              <input class="v2-input" id="v2-topic-reply-input" type="text" placeholder="Yanıt yazın..." required style="flex:1;">
              <button type="submit" class="v2-btn v2-btn-primary sm" id="v2-topic-reply-btn">Yanıtla</button>
            </form>
          ` : ''}
          <section class="v2-card v2-stack">
            <div class="v2-card-title">Yanıtlar (${replies.length})</div>
            ${!replies.length ? `<div class="v2-empty"><div class="v2-empty-desc">Henüz yanıt yok.</div></div>` : replies.map((rp) => `
              <div class="v2-list-item" style="align-items:flex-start;">
                <div>
                  <div style="font-weight:600;font-size:13px;">${V2.esc(rp.author_bns || V2.shortAddr(rp.author))}</div>
                  <div style="font-size:13px;color:var(--v2-text-secondary);margin-top:2px;">${V2.esc(rp.content || '')}</div>
                </div>
                <span style="font-size:11px;color:var(--v2-text-muted);">${V2.esc(V2.timeAgo(rp.timestamp || rp.created_at))}</span>
              </div>
            `).join('')}
          </section>
        `;
        body.querySelector('#v2-topic-back').addEventListener('click', () => loadRoomDetail(roomId));
        body.querySelector('#v2-topic-upvote').addEventListener('click', async (ev) => {
          const btn = ev.currentTarget;
          btn.disabled = true;
          try {
            const w = V2.state.wallet;
            const auth = await V2.signAction(`ROOM_UPVOTE:${w.address}:${tid}`, true);
            const r = await V2.apiPost('/api/v1/rooms/topics/' + encodeURIComponent(tid) + '/upvote', { voter: w.address, ...auth });
            if (r.success === false) throw new Error(r.message || 'Oylama başarısız');
            V2.toast('Konu beğenildi!');
            loadTopicDetail(roomId, tid);
          } catch (err) { V2.toast(err.message || 'Oylama başarısız', true); }
          finally { btn.disabled = false; }
        });
        const rf = body.querySelector('#v2-topic-reply-form');
        if (rf) {
          rf.addEventListener('submit', async (ev) => {
            ev.preventDefault();
            const txt = body.querySelector('#v2-topic-reply-input').value.trim();
            if (!txt) return;
            const rBtn = body.querySelector('#v2-topic-reply-btn');
            rBtn.disabled = true;
            try {
              const w = V2.state.wallet;
              const auth = await V2.signAction(`ROOM_REPLY:${w.address}:${tid}:${txt}`, true);
              const r = await V2.apiPost('/api/v1/rooms/topics/' + encodeURIComponent(tid) + '/replies', { author: w.address, content: txt, ...auth });
              if (r.success === false) throw new Error(r.message || 'Yanıt gönderilemedi');
              V2.toast('Yanıt eklendi!');
              loadTopicDetail(roomId, tid);
            } catch (err) { V2.toast(err.message || 'Yanıt başarısız', true); }
            finally { rBtn.disabled = false; }
          });
        }
      } catch (_e) {
        body.innerHTML = `<div class="v2-empty"><div class="v2-empty-desc">Konu detayı alınamadı.</div></div>`;
      }
    };

    const loadRoomDetail = async (roomId) => {
      body.innerHTML = V2.skeletonRows(3);
      try {
        const res = await V2.apiGet('/api/v1/rooms/' + encodeURIComponent(roomId), { force: true, ttl: 0 });
        const d = res.data || res;
        const rid = String(d.room_id || d.id || roomId).trim().toUpperCase().slice(0, 32);
        const topics = d.topics || [];
        body.innerHTML = `
          <div class="v2-row between wrap">
            <button type="button" class="v2-btn v2-btn-secondary sm" id="v2-room-back">
              <span class="material-symbols-outlined">arrow_back</span>
              <span>Tüm Odalar</span>
            </button>
          </div>
          <section class="v2-card">
            <h2 class="v2-card-title" style="font-size:19px;">${V2.esc(d.name || d.title || 'Oda')}</h2>
            ${d.description ? `<p class="v2-page-sub">${V2.esc(d.description)}</p>` : ''}
          </section>
          ${V2.state.wallet ? `
            <form class="v2-card v2-stack" id="v2-new-topic-form">
              <div class="v2-card-title">Yeni Konu Aç</div>
              <input class="v2-input" id="v2-tp-title" type="text" maxlength="100" placeholder="Konu başlığı" required>
              <textarea class="v2-textarea" id="v2-tp-content" maxlength="600" placeholder="İçerik..." style="min-height:68px;" required></textarea>
              <button type="submit" class="v2-btn v2-btn-primary sm" id="v2-tp-submit">Konuyu Yayınla</button>
            </form>
          ` : ''}
          <section class="v2-card v2-stack">
            <div class="v2-card-title">Konular (${topics.length})</div>
            ${!topics.length ? `<div class="v2-empty"><div class="v2-empty-title">Bu odada henüz konu yok</div></div>` : topics.map((t) => `
              <button type="button" class="v2-list-item clickable" data-open-topic="${V2.esc(t.id || t.topic_id)}" data-topic-room="${V2.esc(rid)}" style="width:100%;text-align:left;">
                <div>
                  <div style="font-weight:600;font-size:14px;">${V2.esc(t.title || t.subject || 'Konu')}</div>
                  <div style="font-size:11.5px;color:var(--v2-text-muted);">${V2.esc(V2.shortAddr(t.author))} · ${V2.esc(V2.timeAgo(t.timestamp || t.created_at))}</div>
                </div>
                <span class="v2-chip">${V2.esc(t.reply_count ?? 0)} yanıt</span>
              </button>
            `).join('')}
          </section>
        `;
        body.querySelector('#v2-room-back').addEventListener('click', loadRoomList);
        const tf = body.querySelector('#v2-new-topic-form');
        if (tf) {
          tf.addEventListener('submit', async (ev) => {
            ev.preventDefault();
            const title = body.querySelector('#v2-tp-title').value.trim();
            const content = body.querySelector('#v2-tp-content').value.trim();
            const btn = body.querySelector('#v2-tp-submit');
            btn.disabled = true;
            try {
              const w = V2.state.wallet;
              const auth = await V2.signAction(`ROOM_TOPIC:${w.address}:${rid}:${title}:${content}`, true);
              const r = await V2.apiPost('/api/v1/rooms/' + encodeURIComponent(rid) + '/topics', { author: w.address, title, content, ...auth });
              if (r.success === false) throw new Error(r.message || 'Konu açılamadı');
              V2.toast('Yeni konu açıldı!');
              loadRoomDetail(rid);
            } catch (err) { V2.toast(err.message || 'Konu açılamadı', true); }
            finally { btn.disabled = false; }
          });
        }
      } catch (_e) {
        body.innerHTML = `<div class="v2-empty"><div class="v2-empty-desc">Oda detayı alınamadı.</div></div>`;
      }
    };

    body.addEventListener('click', (ev) => {
      const topicBtn = ev.target.closest('[data-open-topic]');
      if (topicBtn) {
        loadTopicDetail(topicBtn.getAttribute('data-topic-room'), topicBtn.getAttribute('data-open-topic'));
        return;
      }
      const card = ev.target.closest('[data-room-id]');
      if (card) loadRoomDetail(card.getAttribute('data-room-id'));
    });

    await loadRoomList();
  };
})(window);
