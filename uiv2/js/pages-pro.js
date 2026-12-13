/* ==========================================================================
   LockTrace UI v2 — Pro Pages (Ultra-Simple Redesign)
   Pages: bns, explorer, nodes, bridge, system-wallets, api-docs, settings
   Goal: Every complex Pro tool distilled into calm, scannable Stitch v2 cards.
   ========================================================================== */

(function (global) {
  'use strict';

  const V2 = global.LTv2;
  const P = (V2.pages = V2.pages || {});

  /* ── 7. BNS (.bct İSİMLER — TAM ÖZELLİKLİ & ULTRA SADE) ── */
  P.bns = async function renderBns(container) {
    container.className = 'v2-container';
    container.innerHTML = `
      <div class="v2-page-head">
        <div>
          <h1 class="v2-page-title">BNS İsimler (.bct)</h1>
          <p class="v2-page-sub">Yeni <span class="mono">.bct</span> adı alın, pazarda işlem yapın veya mevcut isimlere teklif verin.</p>
        </div>
        <div class="v2-pills" role="tablist">
          <button type="button" class="v2-pill active" data-bns-tab="search">Ara &amp; Kayıt</button>
          <button type="button" class="v2-pill" data-bns-tab="market">Pazar &amp; Teklif</button>
          <button type="button" class="v2-pill" data-bns-tab="mine">İsimlerim</button>
        </div>
      </div>

      <!-- TAB 1: ARA & KAYIT -->
      <div id="v2-bns-pane-search" class="v2-stack">
        <form class="v2-card v2-row wrap" id="v2-bns-search-form">
          <input class="v2-input mono" id="v2-bns-query" type="text" placeholder="İsim ara: örn. lodos (3–24 karakter)" style="flex:1;min-width:190px;" autocomplete="off">
          <button type="submit" class="v2-btn v2-btn-primary">
            <span class="material-symbols-outlined">search</span>
            <span>Sorgula</span>
          </button>
        </form>

        <div id="v2-bns-result"></div>

        <details class="v2-details">
          <summary><span>BNS Fiyatlandırma &amp; Nasıl Çalışır?</span><span class="material-symbols-outlined">expand_more</span></summary>
          <div class="v2-details-body v2-stack" style="font-size:13px;color:var(--v2-text-secondary);">
            <div>• <strong>Kalıcı Sahiplik:</strong> Kayıt edilen <span class="mono">.bct</span> adları yenileme ücreti olmadan tamamen sizin cüzdanınıza aittir.</div>
            <div>• <strong>Teklif &amp; Pazar:</strong> Alınmış herhangi bir isme BCT ile zincir üstü teklif verebilir, kendi isimlerinizi pazarda satışa çıkarabilirsiniz.</div>
            <div>• <strong>Ekonomi:</strong> Kayıt ücretinin %80'i Protokol Hazinesine, %20'si doğrulayıcı/madenci havuzuna aktarılır.</div>
          </div>
        </details>
      </div>

      <!-- TAB 2: PAZAR & TEKLİF -->
      <div id="v2-bns-pane-market" class="v2-stack" hidden>
        <div class="v2-row between wrap">
          <div class="v2-pills">
            <button type="button" class="v2-pill active" data-bns-mfilter="sale">Satılık İsimler</button>
            <button type="button" class="v2-pill" data-bns-mfilter="all">Tüm İsimler (Teklif Ver)</button>
          </div>
          <span class="v2-chip" id="v2-bns-count">—</span>
        </div>
        <div class="v2-stack" id="v2-bns-market-list">
          ${V2.skeletonRows(4)}
        </div>
      </div>

      <!-- TAB 3: İSİMLERİM & TEKLİFLER -->
      <div id="v2-bns-pane-mine" class="v2-stack" hidden>
        <section class="v2-card v2-stack">
          <div class="v2-card-head">
            <h2 class="v2-card-title">Sahip Olduğum İsimler</h2>
          </div>
          <div class="v2-stack" id="v2-bns-my-names">
            ${V2.skeletonRows(2)}
          </div>
        </section>

        <section class="v2-card v2-stack">
          <div class="v2-card-head">
            <h2 class="v2-card-title">Gelen &amp; Giden Tekliflerim</h2>
          </div>
          <div class="v2-stack" id="v2-bns-my-offers">
            ${V2.skeletonRows(2)}
          </div>
        </section>
      </div>
    `;

    const resEl = container.querySelector('#v2-bns-result');
    const marketListEl = container.querySelector('#v2-bns-market-list');
    const countEl = container.querySelector('#v2-bns-count');
    let marketFilter = 'sale';

    /* ── Helper: Open Clean Offer Modal for Any Existing Name ── */
    const openOfferModal = (name) => {
      const full = name.endsWith('.bct') ? name : name + '.bct';
      V2.openModal('Teklif Ver — ' + full, `
        <form class="v2-stack" id="v2-bns-offer-form">
          <p class="v2-page-sub" style="margin:0;">Teklif tutarı emanet (escrow) olarak kilitlenir; kabul edilmezse istediğiniz an iptal edebilirsiniz.</p>
          <div class="v2-field">
            <label class="v2-label" for="v2-offer-amt">Teklif Tutarı (BCT · En az 0.10)</label>
            <input class="v2-input lg mono" id="v2-offer-amt" type="number" step="any" min="0.1" placeholder="10.0" required>
          </div>
          <button type="submit" class="v2-btn v2-btn-primary block" id="v2-offer-submit">Teklifi İmzala ve Gönder</button>
        </form>
      `);
      const f = document.getElementById('v2-bns-offer-form');
      if (f) {
        f.addEventListener('submit', async (ev) => {
          ev.preventDefault();
          const amt = Number(document.getElementById('v2-offer-amt').value);
          if (!Number.isFinite(amt) || amt < 0.1) {
            V2.toast('En az 0.10 BCT teklif girmelisiniz.', true);
            return;
          }
          const btn = document.getElementById('v2-offer-submit');
          btn.disabled = true;
          try {
            const w = V2.state.wallet;
            const rounded = Math.round(amt * 10000) / 10000;
            const auth = await V2.signAction(`BNS_OFFER:${full}:${w.address}:${rounded}`);
            const r = await V2.apiPost('/api/v1/bns/offer', { name: full, bidder: w.address, amount: rounded, ...auth });
            if (r.success === false) throw new Error(r.message || 'Teklif gönderilemedi');
            V2.toast(full + ' için teklifiniz iletildi!');
            V2.closeModal();
          } catch (err) {
            V2.toast(err.message || 'Teklif başarısız', true);
          } finally {
            btn.disabled = false;
          }
        });
      }
    };

    /* ── Helper: Open List-for-Sale Modal ── */
    const openListModal = (name) => {
      const full = name.endsWith('.bct') ? name : name + '.bct';
      V2.openModal('Satışa Çıkar — ' + full, `
        <form class="v2-stack" id="v2-bns-list-form">
          <div class="v2-field">
            <label class="v2-label" for="v2-list-price">Satış Fiyatı (BCT · Kaldırmak için 0 girin)</label>
            <input class="v2-input lg mono" id="v2-list-price" type="number" step="any" min="0" placeholder="25" required>
          </div>
          <button type="submit" class="v2-btn v2-btn-primary block" id="v2-list-submit">Pazar İlanını Kaydet</button>
        </form>
      `);
      const f = document.getElementById('v2-bns-list-form');
      if (f) {
        f.addEventListener('submit', async (ev) => {
          ev.preventDefault();
          const price = Number(document.getElementById('v2-list-price').value);
          const btn = document.getElementById('v2-list-submit');
          btn.disabled = true;
          try {
            const w = V2.state.wallet;
            const auth = await V2.signAction(`BNS_LIST:${full}:${w.address}:${price}`);
            const r = await V2.apiPost('/api/v1/bns/market/list', { name: full, owner: w.address, price, ...auth });
            if (r.success === false) throw new Error(r.message || 'İlan güncellenemedi');
            V2.toast(price > 0 ? (full + ' satışa çıkarıldı!') : (full + ' satıştan kaldırıldı'));
            V2.closeModal();
            loadMine();
          } catch (err) {
            V2.toast(err.message || 'İşlem başarısız', true);
          } finally {
            btn.disabled = false;
          }
        });
      }
    };

    /* ── Helper: Open Transfer Modal ── */
    const openTransferModal = (name) => {
      const full = name.endsWith('.bct') ? name : name + '.bct';
      V2.openModal('İsim Transfer Et — ' + full, `
        <form class="v2-stack" id="v2-bns-tr-form">
          <div class="v2-field">
            <label class="v2-label" for="v2-tr-to">Yeni Sahip (BCT Adresi)</label>
            <input class="v2-input mono" id="v2-tr-to" type="text" placeholder="BCT..." required>
          </div>
          <button type="submit" class="v2-btn v2-btn-primary block" id="v2-tr-submit">Transferi Onayla</button>
        </form>
      `);
      const f = document.getElementById('v2-bns-tr-form');
      if (f) {
        f.addEventListener('submit', async (ev) => {
          ev.preventDefault();
          const toAddr = document.getElementById('v2-tr-to').value.trim();
          const btn = document.getElementById('v2-tr-submit');
          btn.disabled = true;
          try {
            const w = V2.state.wallet;
            const auth = await V2.signAction(`BNS_TRANSFER:${full}:${w.address}:${toAddr}`);
            const r = await V2.apiPost('/api/v1/bns/transfer', { name: full, from_address: w.address, to_address: toAddr, ...auth });
            if (r.success === false) throw new Error(r.message || 'Transfer başarısız');
            V2.toast(full + ' transfer edildi!');
            V2.closeModal();
            loadMine();
          } catch (err) {
            V2.toast(err.message || 'Transfer başarısız', true);
          } finally {
            btn.disabled = false;
          }
        });
      }
    };

    /* ── Search & Register / Offer Handler ── */
    container.querySelector('#v2-bns-search-form').addEventListener('submit', async (ev) => {
      ev.preventDefault();
      const raw = container.querySelector('#v2-bns-query').value.trim().toLowerCase().replace(/\.bct$/, '');
      if (!raw) return;
      resEl.innerHTML = V2.skeletonRows(1);
      try {
        const res = await V2.apiGet('/api/v1/bns/check/' + encodeURIComponent(raw), { force: true, ttl: 0 });
        const d = res.data || res;
        const full = d.name || (raw + '.bct');
        const available = Boolean(d.available);
        const cost = Number(d.cost ?? d.fee ?? d.price ?? 0);
        const tier = d.tier || '';

        if (available) {
          resEl.innerHTML = `
            <div class="v2-card hero v2-stack">
              <div class="v2-row between wrap">
                <div>
                  <div class="mono" style="font-size:20px;font-weight:700;">${V2.esc(full)}</div>
                  <div style="font-size:13px;color:var(--v2-text-secondary);margin-top:3px;">${tier ? V2.esc(tier) + ' · ' : ''}Kayıt Ücreti: <strong class="mono" style="color:var(--v2-primary);">${V2.esc(V2.fmtBct(cost))}</strong></div>
                </div>
                <span class="v2-chip ok">Müsait</span>
              </div>
              <button type="button" class="v2-btn v2-btn-primary block" id="v2-bns-reg-btn">
                <span class="material-symbols-outlined">verified</span>
                <span>${V2.esc(full)} Adını Kayıt Et (${V2.esc(V2.fmtBct(cost))})</span>
              </button>
            </div>
          `;
          resEl.querySelector('#v2-bns-reg-btn').addEventListener('click', async (e) => {
            const btn = e.currentTarget;
            btn.disabled = true;
            try {
              const w = V2.state.wallet;
              const auth = await V2.signAction(`BNS_REGISTER:${full}:${w.address}:${cost}`);
              const r = await V2.apiPost('/api/v1/bns/register', { name: full, owner: w.address, ...auth });
              if (r.success === false) throw new Error(r.message || 'Kayıt başarısız');
              V2.toast(full + ' başarıyla kaydedildi!');
              await V2.refreshBalance(true);
            } catch (err) {
              V2.toast(err.message || 'Kayıt başarısız', true);
            } finally {
              btn.disabled = false;
            }
          });
        } else {
          const owner = d.owner || d.address || '';
          const salePrice = Number(d.sale_price || d.list_price || 0);
          resEl.innerHTML = `
            <div class="v2-card v2-stack">
              <div class="v2-row between wrap">
                <div>
                  <div class="mono" style="font-size:19px;font-weight:700;">${V2.esc(full)}</div>
                  <div class="mono" style="font-size:12px;color:var(--v2-text-muted);margin-top:3px;">Sahip: ${V2.esc(V2.shortAddr(owner, 10, 8))}</div>
                </div>
                <span class="v2-chip ${salePrice > 0 ? 'ok' : 'warn'}">${salePrice > 0 ? ('Satılık · ' + V2.fmtBct(salePrice)) : 'Kayıtlı'}</span>
              </div>
              <div class="v2-row wrap">
                ${salePrice > 0 ? `<button type="button" class="v2-btn v2-btn-primary sm" data-bns-buy="${V2.esc(full)}" data-bns-price="${salePrice}">Hemen Satın Al (${V2.esc(V2.fmtBct(salePrice))})</button>` : ''}
                <button type="button" class="v2-btn v2-btn-secondary sm" data-bns-offer="${V2.esc(full)}">
                  <span class="material-symbols-outlined" style="font-size:17px;">gavel</span>
                  <span>Üzerine Teklif Ver</span>
                </button>
              </div>
            </div>
          `;
        }
      } catch (err) {
        resEl.innerHTML = `<div class="v2-card"><span style="color:var(--v2-error);">${V2.esc(err.message || 'Sorgu başarısız')}</span></div>`;
      }
    });

    /* ── Marketplace Loader ── */
    const loadMarket = async () => {
      marketListEl.innerHTML = V2.skeletonRows(4);
      try {
        const q = marketFilter === 'sale' ? '?for_sale=true&limit=50' : '?limit=50';
        const res = await V2.apiGet('/api/v1/bns/names' + q);
        const names = V2.unwrapList(res, 'names');
        countEl.textContent = names.length + ' isim';
        if (!names.length) {
          marketListEl.innerHTML = `
            <div class="v2-empty">
              <span class="material-symbols-outlined">storefront</span>
              <div class="v2-empty-title">${marketFilter === 'sale' ? 'Şu an satılık ilan yok' : 'Kayıtlı isim bulunamadı'}</div>
              <div class="v2-empty-desc">${marketFilter === 'sale' ? 'Tüm İsimler sekmesinden mevcut herhangi bir isme doğrudan teklif verebilirsiniz.' : ''}</div>
            </div>
          `;
          return;
        }
        marketListEl.innerHTML = names.map((item) => {
          const nm = item.name || item.domain || '';
          const full = nm.endsWith('.bct') ? nm : nm + '.bct';
          const salePrice = Number(item.sale_price || item.price || 0);
          const isForSale = Boolean(item.for_sale || salePrice > 0);
          return `
            <div class="v2-list-item">
              <div style="min-width:0;">
                <div class="mono" style="font-weight:700;font-size:14px;">${V2.esc(full)}</div>
                <div class="mono" style="font-size:11.5px;color:var(--v2-text-muted);">Sahip: ${V2.esc(V2.shortAddr(item.owner))}</div>
              </div>
              <div class="v2-row wrap" style="justify-content:flex-end;">
                ${isForSale ? `<button type="button" class="v2-btn v2-btn-primary xs" data-bns-buy="${V2.esc(full)}" data-bns-price="${salePrice}">Al · ${V2.esc(V2.fmtBct(salePrice))}</button>` : ''}
                <button type="button" class="v2-btn v2-btn-secondary xs" data-bns-offer="${V2.esc(full)}">Teklif Ver</button>
              </div>
            </div>
          `;
        }).join('');
      } catch (_e) {
        marketListEl.innerHTML = `<div class="v2-empty"><div class="v2-empty-desc">BNS pazarı alınamadı.</div></div>`;
      }
    };

    /* ── My Names & My Offers Loader ── */
    const loadMine = async () => {
      const namesBox = container.querySelector('#v2-bns-my-names');
      const offersBox = container.querySelector('#v2-bns-my-offers');
      const w = V2.state.wallet;
      if (!w) {
        namesBox.innerHTML = `<div class="v2-empty"><div class="v2-empty-title">Cüzdan bağlayın</div><div class="v2-empty-desc">Sahip olduğunuz isimleri ve teklifleri görmek için cüzdan bağlayın.</div></div>`;
        offersBox.innerHTML = '';
        return;
      }
      namesBox.innerHTML = V2.skeletonRows(2);
      offersBox.innerHTML = V2.skeletonRows(2);

      const [allRes, offRes] = await Promise.all([
        V2.apiGet('/api/v1/bns/names?limit=100').catch(() => null),
        V2.apiGet('/api/v1/bns/my-offers/' + encodeURIComponent(w.address), { force: true, ttl: 0 }).catch(() => null)
      ]);

      const myNames = V2.unwrapList(allRes, 'names').filter((n) => String(n.owner || '').toLowerCase() === w.address.toLowerCase());
      namesBox.innerHTML = !myNames.length
        ? `<div class="v2-empty"><span class="material-symbols-outlined">badge</span><div class="v2-empty-title">Henüz .bct isminiz yok</div><div class="v2-empty-desc">Ara &amp; Kayıt sekmesinden ilk isminizi alabilirsiniz.</div></div>`
        : myNames.map((n) => {
            const full = (n.name || '').endsWith('.bct') ? n.name : (n.name + '.bct');
            return `
              <div class="v2-list-item">
                <div>
                  <div class="mono" style="font-weight:700;">${V2.esc(full)}</div>
                  <div style="font-size:11.5px;color:var(--v2-text-muted);">${n.for_sale ? ('Satışta · ' + V2.fmtBct(n.sale_price || 0)) : 'Kişisel'}</div>
                </div>
                <div class="v2-row wrap" style="justify-content:flex-end;">
                  <button type="button" class="v2-btn v2-btn-secondary xs" data-bns-primary="${V2.esc(full)}">Birincil</button>
                  <button type="button" class="v2-btn v2-btn-secondary xs" data-bns-list="${V2.esc(full)}">Satışa Çıkar</button>
                  <button type="button" class="v2-btn v2-btn-ghost xs" data-bns-transfer="${V2.esc(full)}">Transfer</button>
                </div>
              </div>
            `;
          }).join('');

      const offData = (offRes && (offRes.data || offRes)) || {};
      const incoming = Array.isArray(offData.received_offers || offData.incoming) ? (offData.received_offers || offData.incoming) : [];
      const outgoing = Array.isArray(offData.sent_offers || offData.outgoing) ? (offData.sent_offers || offData.outgoing) : [];
      const combined = [
        ...incoming.map((o) => ({ ...o, _dir: 'in' })),
        ...outgoing.map((o) => ({ ...o, _dir: 'out' }))
      ];

      offersBox.innerHTML = !combined.length
        ? `<div class="v2-empty"><span class="material-symbols-outlined">gavel</span><div class="v2-empty-title">Aktif teklifiniz yok</div></div>`
        : combined.map((o) => `
            <div class="v2-list-item">
              <div>
                <div class="mono" style="font-weight:600;">${V2.esc(o.name)} · <span style="color:var(--v2-primary);">${V2.esc(V2.fmtBct(o.amount || o.amount_bct || 0))}</span></div>
                <div style="font-size:11.5px;color:var(--v2-text-muted);">${o._dir === 'in' ? 'Gelen Teklif' : 'Verdiğim Teklif'} · ${V2.esc(o.status || 'OPEN')}</div>
              </div>
              <div class="v2-row">
                ${o._dir === 'in' && String(o.status || 'OPEN').toUpperCase() === 'OPEN'
                  ? `<button type="button" class="v2-btn v2-btn-primary xs" data-offer-accept="${V2.esc(o.offer_id || o.id)}" data-offer-name="${V2.esc(o.name)}">Kabul Et</button>`
                  : ''}
                ${o._dir === 'out' && String(o.status || 'OPEN').toUpperCase() === 'OPEN'
                  ? `<button type="button" class="v2-btn v2-btn-danger xs" data-offer-cancel="${V2.esc(o.offer_id || o.id)}" data-offer-name="${V2.esc(o.name)}">İptal</button>`
                  : ''}
              </div>
            </div>
          `).join('');
    };

    /* ── Tab & Delegated Actions ── */
    container.querySelectorAll('[data-bns-tab]').forEach((btn) => {
      btn.addEventListener('click', () => {
        const t = btn.getAttribute('data-bns-tab');
        container.querySelectorAll('[data-bns-tab]').forEach((b) => b.classList.toggle('active', b === btn));
        container.querySelector('#v2-bns-pane-search').hidden = t !== 'search';
        container.querySelector('#v2-bns-pane-market').hidden = t !== 'market';
        container.querySelector('#v2-bns-pane-mine').hidden = t !== 'mine';
        if (t === 'market') loadMarket();
        if (t === 'mine') loadMine();
      });
    });

    container.querySelectorAll('[data-bns-mfilter]').forEach((btn) => {
      btn.addEventListener('click', () => {
        marketFilter = btn.getAttribute('data-bns-mfilter');
        container.querySelectorAll('[data-bns-mfilter]').forEach((b) => b.classList.toggle('active', b === btn));
        loadMarket();
      });
    });

    container.addEventListener('click', async (ev) => {
      const offerBtn = ev.target.closest('[data-bns-offer]');
      if (offerBtn) { openOfferModal(offerBtn.getAttribute('data-bns-offer')); return; }

      const listBtn = ev.target.closest('[data-bns-list]');
      if (listBtn) { openListModal(listBtn.getAttribute('data-bns-list')); return; }

      const trBtn = ev.target.closest('[data-bns-transfer]');
      if (trBtn) { openTransferModal(trBtn.getAttribute('data-bns-transfer')); return; }

      const buyBtn = ev.target.closest('[data-bns-buy]');
      if (buyBtn) {
        const nm = buyBtn.getAttribute('data-bns-buy');
        const price = Number(buyBtn.getAttribute('data-bns-price') || 0);
        buyBtn.disabled = true;
        try {
          const w = V2.state.wallet;
          const auth = await V2.signAction(`BNS_BUY:${nm}:${w.address}:${price}`);
          const r = await V2.apiPost('/api/v1/bns/market/buy', { name: nm, buyer: w.address, ...auth });
          if (r.success === false) throw new Error(r.message || 'Satın alma başarısız');
          V2.toast(nm + ' satın alındı!');
          loadMarket();
        } catch (err) { V2.toast(err.message || 'Satın alma başarısız', true); }
        finally { buyBtn.disabled = false; }
        return;
      }

      const primBtn = ev.target.closest('[data-bns-primary]');
      if (primBtn) {
        const nm = primBtn.getAttribute('data-bns-primary');
        primBtn.disabled = true;
        try {
          const w = V2.state.wallet;
          const auth = await V2.signAction(`BNS_SET_PRIMARY:${nm}:${w.address}`);
          const r = await V2.apiPost('/api/v1/bns/set-primary', { name: nm, owner: w.address, ...auth });
          if (r.success === false) throw new Error(r.message || 'Güncellenemedi');
          V2.toast(nm + ' birincil adınız oldu!');
          await V2.refreshBalance(true);
        } catch (err) { V2.toast(err.message || 'İşlem başarısız', true); }
        finally { primBtn.disabled = false; }
        return;
      }

      const accBtn = ev.target.closest('[data-offer-accept]');
      if (accBtn) {
        const oid = accBtn.getAttribute('data-offer-accept');
        accBtn.disabled = true;
        try {
          const w = V2.state.wallet;
          const auth = await V2.signAction(`BNS_OFFER_ACCEPT:${oid}:${w.address}`);
          const r = await V2.apiPost('/api/v1/bns/offer/accept', { offer_id: oid, owner: w.address, ...auth });
          if (r.success === false) throw new Error(r.message || 'Kabul edilemedi');
          V2.toast('Teklif kabul edildi!');
          loadMine();
        } catch (err) { V2.toast(err.message || 'İşlem başarısız', true); }
        finally { accBtn.disabled = false; }
        return;
      }

      const canBtn = ev.target.closest('[data-offer-cancel]');
      if (canBtn) {
        const oid = canBtn.getAttribute('data-offer-cancel');
        canBtn.disabled = true;
        try {
          const w = V2.state.wallet;
          const auth = await V2.signAction(`BNS_OFFER_CANCEL:${oid}:${w.address}`);
          const r = await V2.apiPost('/api/v1/bns/offer/cancel', { offer_id: oid, bidder: w.address, ...auth });
          if (r.success === false) throw new Error(r.message || 'İptal edilemedi');
          V2.toast('Teklif iptal edildi, BCT iade edildi.');
          loadMine();
        } catch (err) { V2.toast(err.message || 'İşlem başarısız', true); }
        finally { canBtn.disabled = false; }
      }
    });
  };

  /* ── 8. AĞ & EXPLORER (explorer) ── */
  P.explorer = async function renderExplorer(container) {
    container.className = 'v2-container';
    container.innerHTML = `
      <div class="v2-page-head">
        <div>
          <h1 class="v2-page-title">Ağ &amp; Explorer</h1>
          <p class="v2-page-sub">Blok, işlem hash'i, cüzdan adresi veya <span class="mono">.bct</span> adını tek kutudan arayın.</p>
        </div>
        <div class="v2-pills">
          <button type="button" class="v2-pill active" data-ex-tab="blocks">Bloklar</button>
          <button type="button" class="v2-pill" data-ex-tab="txs">İşlemler</button>
          <button type="button" class="v2-pill" data-ex-tab="holders">Zenginler</button>
        </div>
      </div>

      <form class="v2-card v2-row wrap" id="v2-ex-search-form">
        <input class="v2-input mono" id="v2-ex-query" type="text" placeholder="Blok #, Tx Hash, BCT Adresi veya isim.bct" style="flex:1;min-width:220px;" autocomplete="off">
        <button type="submit" class="v2-btn v2-btn-primary">
          <span class="material-symbols-outlined">search</span>
          <span>Ara</span>
        </button>
      </form>

      <div id="v2-ex-search-result"></div>

      <div class="v2-grid-4" id="v2-ex-stats"></div>

      <section class="v2-card">
        <div class="v2-card-head">
          <h2 class="v2-card-title" id="v2-ex-list-title">Son Bloklar</h2>
        </div>
        <div class="v2-stack" id="v2-ex-list">
          <div class="v2-empty"><div class="v2-empty-desc">Zincir verisi yükleniyor...</div></div>
        </div>
      </section>
    `;

    await V2.refreshNetwork();
    const st = V2.state.stats || {};
    container.querySelector('#v2-ex-stats').innerHTML = `
      <div class="v2-stat"><span class="v2-stat-lbl">Bloklar</span><span class="v2-stat-val mono">${V2.esc(V2.fmtNum(st.total_blocks ?? st.blocks ?? 0, 0))}</span></div>
      <div class="v2-stat"><span class="v2-stat-lbl">Zorluk</span><span class="v2-stat-val mono">${V2.esc(st.difficulty ?? '—')}</span></div>
      <div class="v2-stat"><span class="v2-stat-lbl">İşlemler</span><span class="v2-stat-val mono">${V2.esc(V2.fmtNum(st.total_transactions ?? st.transactions ?? 0, 0))}</span></div>
      <div class="v2-stat"><span class="v2-stat-lbl">Dolaşım</span><span class="v2-stat-val mono">${V2.esc(V2.fmtNum(st.circulating_supply ?? st.total_supply ?? 0, 0))}</span></div>
    `;

    const listEl = container.querySelector('#v2-ex-list');
    const titleEl = container.querySelector('#v2-ex-list-title');
    const searchRes = container.querySelector('#v2-ex-search-result');

    container.querySelector('#v2-ex-search-form').addEventListener('submit', async (ev) => {
      ev.preventDefault();
      const q = container.querySelector('#v2-ex-query').value.trim();
      if (!q) return;
      searchRes.innerHTML = `<div class="v2-card">Aranıyor...</div>`;
      try {
        const res = await V2.apiGet('/api/v1/explorer/search?q=' + encodeURIComponent(q));
        searchRes.innerHTML = `
          <div class="v2-card v2-stack">
            <div class="v2-row between">
              <span class="v2-card-title">Arama Sonucu</span>
              <span class="v2-chip ok">${V2.esc(res.type || res.data?.type || 'Bulundu')}</span>
            </div>
            <pre class="v2-code">${V2.esc(JSON.stringify(res.data || res, null, 2))}</pre>
          </div>
        `;
      } catch (err) {
        searchRes.innerHTML = `<div class="v2-card"><span style="color:var(--v2-error);">${V2.esc(err.message || 'Sonuç bulunamadı')}</span></div>`;
      }
    });

    const loadBlocks = async () => {
      titleEl.textContent = 'Son Bloklar';
      listEl.innerHTML = V2.skeletonRows(5);
      try {
        const res = await V2.apiGet('/api/v1/blocks/latest?limit=15');
        const blocks = V2.unwrapList(res, 'blocks');
        if (!blocks.length) {
          listEl.innerHTML = `<div class="v2-empty"><div class="v2-empty-title">Blok verisi yok</div></div>`;
          return;
        }
        listEl.innerHTML = blocks.slice(0, 15).map((b) => `
          <button type="button" class="v2-list-item clickable" data-open-block="${V2.esc(b.index ?? b.height ?? 0)}" style="width:100%;text-align:left;">
            <div class="v2-row">
              <span class="v2-chip ok mono">#${V2.esc(b.index ?? b.height ?? 0)}</span>
              <div>
                <div class="mono" style="font-size:12.5px;font-weight:600;">${V2.esc(V2.shortAddr(b.hash, 12, 10))}</div>
                <div style="font-size:11.5px;color:var(--v2-text-muted);">${V2.esc(b.transaction_count ?? (b.transactions || []).length)} işlem · ${V2.esc(V2.timeAgo(b.timestamp))}</div>
              </div>
            </div>
            <span class="mono" style="font-size:11.5px;color:var(--v2-text-secondary);">${V2.esc(V2.shortAddr(b.miner || b.validator || ''))}</span>
          </button>
        `).join('');
      } catch (_e) {
        listEl.innerHTML = `<div class="v2-empty"><div class="v2-empty-desc">Bloklar yüklenemedi.</div></div>`;
      }
    };

    const loadTxs = async () => {
      titleEl.textContent = 'Son İşlemler';
      listEl.innerHTML = V2.skeletonRows(5);
      try {
        const res = await V2.apiGet('/api/v1/transactions/latest?limit=20');
        const txs = V2.unwrapList(res, 'transactions');
        if (!txs.length) {
          listEl.innerHTML = `<div class="v2-empty"><div class="v2-empty-title">İşlem bulunamadı</div></div>`;
          return;
        }
        listEl.innerHTML = txs.slice(0, 20).map((tx) => {
          const toAddr = tx.receiver || tx.recipient || tx.to || '';
          const tType = String(tx.tx_type || tx.type || 'transfer').toUpperCase();
          return `
            <button type="button" class="v2-list-item clickable" data-open-tx="${V2.esc(tx.tx_hash || tx.hash || '')}" style="width:100%;text-align:left;">
              <div>
                <div class="mono" style="font-size:12.5px;font-weight:600;">${V2.esc(V2.shortAddr(tx.sender || tx.from))} → ${V2.esc(V2.shortAddr(toAddr))}</div>
                <div style="font-size:11.5px;color:var(--v2-text-muted);">${V2.esc(tType)} · ${V2.esc(V2.timeAgo(tx.timestamp))}</div>
              </div>
              <span class="mono" style="font-weight:600;color:var(--v2-primary);">${V2.esc(V2.fmtBct(tx.amount || 0))}</span>
            </button>
          `;
        }).join('');
      } catch (_e) {
        listEl.innerHTML = `<div class="v2-empty"><div class="v2-empty-desc">İşlemler yüklenemedi.</div></div>`;
      }
    };

    listEl.addEventListener('click', async (ev) => {
      const blkBtn = ev.target.closest('[data-open-block]');
      if (blkBtn) {
        const q = blkBtn.getAttribute('data-open-block');
        V2.openModal('Blok #' + q, V2.skeletonRows(2));
        try {
          const r = await V2.apiGet('/api/v1/explorer/block/' + encodeURIComponent(q));
          const b = r.data || r;
          document.getElementById('v2-modal-body').innerHTML = `
            <div class="v2-stack">
              <div class="v2-grid-2">
                <div class="v2-stat"><span class="v2-stat-lbl">İşlem Sayısı</span><span class="v2-stat-val mono">${V2.esc(b.transaction_count ?? 0)}</span></div>
                <div class="v2-stat"><span class="v2-stat-lbl">Finalite</span><span class="v2-stat-val mono">${b.finalized ? 'Kesinleşti' : 'Onaylı'}</span></div>
              </div>
              <div class="v2-list-item"><span style="font-size:12px;color:var(--v2-text-muted);">Hash</span><span class="mono" style="font-size:11.5px;word-break:break-all;">${V2.esc(b.hash)}</span></div>
              <div class="v2-list-item"><span style="font-size:12px;color:var(--v2-text-muted);">Merkle Root</span><span class="mono" style="font-size:11.5px;word-break:break-all;">${V2.esc(b.merkle_root)}</span></div>
              <div class="v2-list-item"><span style="font-size:12px;color:var(--v2-text-muted);">Madenci</span><span class="mono" style="font-size:11.5px;">${V2.esc(b.miner || '—')}</span></div>
            </div>
          `;
        } catch (_e) { document.getElementById('v2-modal-body').innerHTML = '<div class="v2-empty">Blok detayı alınamadı.</div>'; }
        return;
      }

      const txBtn = ev.target.closest('[data-open-tx]');
      if (txBtn) {
        const hash = txBtn.getAttribute('data-open-tx');
        if (!hash) return;
        V2.openModal('İşlem Detayı', V2.skeletonRows(2));
        try {
          const r = await V2.apiGet('/api/v1/explorer/tx/' + encodeURIComponent(hash));
          const t = r.data || r;
          document.getElementById('v2-modal-body').innerHTML = `
            <div class="v2-stack">
              <div class="v2-row between">
                <span class="v2-chip ok">${V2.esc(String(t.tx_type || 'transfer').toUpperCase())}</span>
                <span class="v2-chip">${V2.esc(t.status || 'confirmed')} · ${V2.esc(t.confirmations ?? 0)} onay</span>
              </div>
              <div class="v2-list-item"><span style="font-size:12px;color:var(--v2-text-muted);">Tutar</span><span class="mono" style="font-weight:700;color:var(--v2-primary);">${V2.esc(V2.fmtBct(t.amount || 0))}</span></div>
              <div class="v2-list-item"><span style="font-size:12px;color:var(--v2-text-muted);">Gönderen</span><span class="mono" style="font-size:11.5px;">${V2.esc(V2.shortAddr(t.sender, 10, 8))}</span></div>
              <div class="v2-list-item"><span style="font-size:12px;color:var(--v2-text-muted);">Alıcı</span><span class="mono" style="font-size:11.5px;">${V2.esc(V2.shortAddr(t.receiver, 10, 8))}</span></div>
              <div class="v2-list-item"><span style="font-size:12px;color:var(--v2-text-muted);">Tx Hash</span><span class="mono" style="font-size:11px;word-break:break-all;">${V2.esc(t.tx_hash || hash)}</span></div>
              <button type="button" class="v2-btn v2-btn-secondary sm block" id="v2-verify-merkle-btn">
                <span class="material-symbols-outlined">verified</span>
                <span>SPV Merkle Kanıtını Doğrula</span>
              </button>
              <div id="v2-merkle-out" hidden></div>
            </div>
          `;
          document.getElementById('v2-verify-merkle-btn').addEventListener('click', async (mev) => {
            const mb = mev.currentTarget;
            mb.disabled = true;
            const out = document.getElementById('v2-merkle-out');
            try {
              const mr = await V2.apiGet('/api/v1/explorer/merkle-proof/' + encodeURIComponent(hash));
              const md = mr.data || mr;
              out.hidden = false;
              out.innerHTML = `<div class="v2-list-item"><span style="font-size:12px;">Merkle Doğrulama</span><span class="v2-chip ${md.verified ? 'ok' : 'err'}">${md.verified ? 'GEÇERLİ (Blok #' + md.block_index + ')' : 'GEÇERSİZ'}</span></div>`;
            } catch (merr) {
              out.hidden = false;
              out.innerHTML = `<div class="v2-list-item"><span style="color:var(--v2-error);font-size:12px;">${V2.esc(merr.message || 'Kanıt alınamadı')}</span></div>`;
            } finally { mb.disabled = false; }
          });
        } catch (_e) { document.getElementById('v2-modal-body').innerHTML = '<div class="v2-empty">İşlem detayı alınamadı.</div>'; }
      }
    });

    const loadHolders = async () => {
      titleEl.textContent = 'En Büyük Cüzdanlar';
      listEl.innerHTML = V2.skeletonRows(5);
      try {
        const res = await V2.apiGet('/api/v1/explorer/holders?limit=20');
        const holders = V2.unwrapList(res, 'holders');
        if (!holders.length) {
          listEl.innerHTML = `<div class="v2-empty"><div class="v2-empty-title">Veri yok</div></div>`;
          return;
        }
        listEl.innerHTML = holders.slice(0, 20).map((h, idx) => `
          <div class="v2-list-item">
            <div class="v2-row">
              <span class="v2-chip mono">#${idx + 1}</span>
              <span class="mono" style="font-size:13px;font-weight:600;">${V2.esc(h.primary_bns || V2.shortAddr(h.address, 10, 8))}</span>
            </div>
            <span class="mono" style="font-weight:600;color:var(--v2-primary);">${V2.esc(V2.fmtBct(h.balance || 0))}</span>
          </div>
        `).join('');
      } catch (_e) {
        listEl.innerHTML = `<div class="v2-empty"><div class="v2-empty-desc">Zenginler listesi alınamadı.</div></div>`;
      }
    };

    container.querySelectorAll('[data-ex-tab]').forEach((btn) => {
      btn.addEventListener('click', () => {
        container.querySelectorAll('[data-ex-tab]').forEach((b) => b.classList.toggle('active', b === btn));
        const t = btn.getAttribute('data-ex-tab');
        if (t === 'blocks') loadBlocks();
        else if (t === 'txs') loadTxs();
        else loadHolders();
      });
    });

    await loadBlocks();
  };

  /* ── 9. DÜĞÜM & STAKING (Canlı Stake / Unstake + Düğümler) ── */
  P.nodes = async function renderNodes(container) {
    container.className = 'v2-container';
    const w = V2.state.wallet;
    container.innerHTML = `
      <div class="v2-page-head">
        <div>
          <h1 class="v2-page-title">Düğüm &amp; Staking</h1>
          <p class="v2-page-sub">BCT kilitleyerek Gözlemci (100+ BCT) veya Doğrulayıcı (1.000+ BCT) olun.</p>
        </div>
        <a href="/node_runner.py" download class="v2-btn v2-btn-primary sm">
          <span class="material-symbols-outlined">download</span>
          <span>node_runner.py İndir</span>
        </a>
      </div>

      ${w ? `
        <section class="v2-card hero v2-stack" id="v2-my-stake-card">
          <div class="v2-row between wrap">
            <div>
              <span class="v2-card-label">Kişisel Stake Durumum</span>
              <div class="mono" id="v2-my-staked-val" style="font-size:24px;font-weight:700;margin-top:2px;">Yükleniyor…</div>
            </div>
            <span class="v2-chip" id="v2-my-stake-tier">—</span>
          </div>
          <div class="v2-grid-2">
            <form class="v2-row" id="v2-stake-form">
              <input class="v2-input mono" id="v2-stake-amt" type="number" step="any" min="1" placeholder="Stake BCT (İlk: 100+)" required style="flex:1;">
              <button type="submit" class="v2-btn v2-btn-primary sm" id="v2-stake-btn">Stake Et</button>
            </form>
            <form class="v2-row" id="v2-unstake-form">
              <input class="v2-input mono" id="v2-unstake-amt" type="number" step="any" min="1" placeholder="Çekilecek BCT" required style="flex:1;">
              <button type="submit" class="v2-btn v2-btn-secondary sm" id="v2-unstake-btn">Unstake</button>
            </form>
          </div>
        </section>
      ` : ''}

      <div class="v2-grid-2">
        <section class="v2-card v2-stack">
          <div class="v2-card-head">
            <h2 class="v2-card-title">Aktif Düğümler</h2>
            <span class="v2-chip ok" id="v2-nodes-count">—</span>
          </div>
          <div class="v2-stack" id="v2-nodes-list">${V2.skeletonRows(3)}</div>
        </section>

        <section class="v2-card v2-stack">
          <div class="v2-card-head">
            <h2 class="v2-card-title">Staking Katılımcıları</h2>
            <span class="v2-chip" id="v2-stakes-count">—</span>
          </div>
          <div class="v2-stack" id="v2-stakes-list">${V2.skeletonRows(3)}</div>
        </section>
      </div>
    `;

    const refreshMyStake = async () => {
      if (!w) return;
      try {
        const res = await V2.apiGet('/api/v1/validator/stake/' + encodeURIComponent(w.address), { force: true, ttl: 0 });
        const d = res.data || res;
        const amt = Number(d.staked_amount || 0);
        container.querySelector('#v2-my-staked-val').textContent = V2.fmtBct(amt);
        const tierEl = container.querySelector('#v2-my-stake-tier');
        if (d.is_eligible_validator) { tierEl.textContent = 'Validator (1000+ BCT)'; tierEl.className = 'v2-chip ok'; }
        else if (d.is_eligible_observer) { tierEl.textContent = 'Gözlemci (100+ BCT)'; tierEl.className = 'v2-chip info'; }
        else { tierEl.textContent = 'Stake Yok'; tierEl.className = 'v2-chip'; }
      } catch (_e) { /* ignore */ }
    };

    if (w) {
      container.querySelector('#v2-stake-form').addEventListener('submit', async (ev) => {
        ev.preventDefault();
        const amt = Number(container.querySelector('#v2-stake-amt').value);
        const btn = container.querySelector('#v2-stake-btn');
        btn.disabled = true;
        try {
          const auth = await V2.signAction(`VALIDATOR_STAKE:${w.address}:${amt}`, true);
          const r = await V2.apiPost('/api/v1/validator/stake', { sender: w.address, amount: amt, ...auth });
          if (r.success === false) throw new Error(r.message || 'Stake başarısız');
          V2.toast(V2.fmtBct(amt) + ' stake edildi!');
          ev.target.reset();
          await Promise.all([refreshMyStake(), V2.refreshBalance(true)]);
        } catch (err) { V2.toast(err.message || 'Stake başarısız', true); }
        finally { btn.disabled = false; }
      });

      container.querySelector('#v2-unstake-form').addEventListener('submit', async (ev) => {
        ev.preventDefault();
        const amt = Number(container.querySelector('#v2-unstake-amt').value);
        const btn = container.querySelector('#v2-unstake-btn');
        btn.disabled = true;
        try {
          const auth = await V2.signAction(`VALIDATOR_UNSTAKE:${w.address}:${amt}`, true);
          const r = await V2.apiPost('/api/v1/validator/unstake', { sender: w.address, amount: amt, ...auth });
          if (r.success === false) throw new Error(r.message || 'Unstake başarısız');
          V2.toast(V2.fmtBct(amt) + ' kilidi açıldı!');
          ev.target.reset();
          await Promise.all([refreshMyStake(), V2.refreshBalance(true)]);
        } catch (err) { V2.toast(err.message || 'Unstake başarısız', true); }
        finally { btn.disabled = false; }
      });

      refreshMyStake();
    }

    const [nodesRes, stakesRes] = await Promise.all([
      V2.apiGet('/api/v1/nodes').catch(() => null),
      V2.apiGet('/api/v1/staking/participants').catch(() => null)
    ]);

    const nodes = V2.unwrapList(nodesRes, 'nodes');
    container.querySelector('#v2-nodes-count').textContent = nodes.length + ' düğüm';
    container.querySelector('#v2-nodes-list').innerHTML = !nodes.length
      ? `<div class="v2-empty"><span class="material-symbols-outlined">dns</span><div class="v2-empty-title">Kayıtlı aktif düğüm yok</div></div>`
      : nodes.slice(0, 15).map((n) => `
          <div class="v2-list-item">
            <div>
              <div style="font-weight:600;font-size:13px;">${V2.esc(n.name || n.node_id || V2.shortAddr(n.wallet_address || n.address))}</div>
              <div style="font-size:12px;color:var(--v2-text-muted);">${V2.esc(n.location || n.role || 'NODE')} · v${V2.esc(n.version || '')} · #${V2.esc(n.block_height ?? '—')}</div>
            </div>
            <span class="v2-chip ${n.status === 'online' ? 'ok' : ''}">${V2.esc(n.status === 'online' ? 'Çevrimiçi' : (n.status || 'Pasif'))}</span>
          </div>
        `).join('');

    const stakes = V2.unwrapList(stakesRes, 'stakers');
    container.querySelector('#v2-stakes-count').textContent = stakes.length + ' katılımcı';
    container.querySelector('#v2-stakes-list').innerHTML = !stakes.length
      ? `<div class="v2-empty"><span class="material-symbols-outlined">verified_user</span><div class="v2-empty-title">Aktif stake kaydı yok</div></div>`
      : stakes.slice(0, 15).map((s) => `
          <div class="v2-list-item">
            <div>
              <div class="mono" style="font-weight:600;font-size:13px;">${V2.esc(V2.shortAddr(s.address || s.wallet_address))}</div>
              <div style="font-size:12px;color:var(--v2-text-muted);">${V2.esc(s.role || (s.is_active_validator ? 'Aktif Validator' : 'Stake Katılımcısı'))}</div>
            </div>
            <span class="mono" style="font-weight:600;color:var(--v2-primary);">${V2.esc(V2.fmtBct(s.staked_amount ?? s.amount ?? 0))}</span>
          </div>
        `).join('');
  };

  /* ── 10. KÖPRÜ / BRIDGE (TAM ÖZELLİKLİ & ULTRA SADE) ── */
  P.bridge = async function renderBridge(container) {
    container.className = 'v2-container narrow';
    const w = V2.state.wallet;

    container.innerHTML = `
      <div class="v2-page-head">
        <div>
          <h1 class="v2-page-title">Köprü (Bridge)</h1>
          <p class="v2-page-sub">LockTrace (BCT) ile Base ağı (wBCT) arasında 1:1 geçiş yapın.</p>
        </div>
        <div class="v2-pills" role="tablist">
          <button type="button" class="v2-pill active" data-br-dir="l1_to_evm">BCT → Base</button>
          <button type="button" class="v2-pill" data-br-dir="evm_to_l1">Base → BCT</button>
        </div>
      </div>

      <!-- BCT -> Base (wBCT) Form -->
      <form class="v2-card hero v2-stack" id="v2-br-form-l1">
        <div class="v2-row between wrap">
          <span class="v2-chip ok" id="v2-br-peg">1 BCT = 1 wBCT (Base)</span>
          <span class="v2-chip" id="v2-br-status">Kontrol ediliyor…</span>
        </div>

        <div class="v2-field">
          <div class="v2-row between">
            <label class="v2-label" for="v2-br-amt">Köprülenecek Tutar (BCT)</label>
            <span class="mono" id="v2-br-limits" style="font-size:11.5px;color:var(--v2-text-muted);">Limit: —</span>
          </div>
          <input class="v2-input lg mono" id="v2-br-amt" type="number" step="any" placeholder="15.0" required>
        </div>

        <div class="v2-field">
          <label class="v2-label" for="v2-br-evm">Base Alıcı Adresi (0x...)</label>
          <input class="v2-input mono" id="v2-br-evm" type="text" placeholder="0x..." required autocomplete="off">
        </div>

        <div class="v2-list-item">
          <span style="font-size:12.5px;color:var(--v2-text-secondary);">Tahmini Net Alınacak</span>
          <span class="mono" id="v2-br-net" style="font-weight:700;color:var(--v2-primary);">— wBCT</span>
        </div>

        <button type="submit" class="v2-btn v2-btn-primary block" id="v2-br-submit">
          <span class="material-symbols-outlined">sync_alt</span>
          <span>Köprü Emri Oluştur</span>
        </button>
      </form>

      <!-- Active Order Confirmation Box (shown after creating order) -->
      <div id="v2-br-active-order" hidden></div>

      <!-- Base (wBCT) -> BCT Burn Claim Form -->
      <form class="v2-card hero v2-stack" id="v2-br-form-evm" hidden>
        <div class="v2-card-title">Base wBCT Yakımını BCT'ye Çevir</div>
        <p class="v2-page-sub" style="margin:0;">Base ağında <span class="mono">burnToBridge</span> işlemini yaptıktan sonra işlem hash'ini aşağıya girin.</p>
        <div class="v2-field">
          <label class="v2-label" for="v2-br-burn-tx">Base Yakım İşlem Hash'i (0x...)</label>
          <input class="v2-input mono" id="v2-br-burn-tx" type="text" placeholder="0x..." required>
        </div>
        <div class="v2-field">
          <label class="v2-label" for="v2-br-bct-dest">Alıcı LockTrace (BCT) Adresi</label>
          <input class="v2-input mono" id="v2-br-bct-dest" type="text" value="${V2.esc(w ? w.address : '')}" placeholder="BCT..." required>
        </div>
        <button type="submit" class="v2-btn v2-btn-primary block" id="v2-br-claim-btn">
          <span class="material-symbols-outlined">lock_open</span>
          <span>BCT Kilidini Aç (Claim)</span>
        </button>
      </form>

      <!-- Collapsible Vault & Relayer Info -->
      <details class="v2-details">
        <summary><span>Köprü Kasası &amp; Base Relayer Bilgileri</span><span class="material-symbols-outlined">expand_more</span></summary>
        <div class="v2-details-body v2-stack" id="v2-bridge-config">
          ${V2.skeletonRows(2)}
        </div>
      </details>

      <section class="v2-card v2-stack">
        <div class="v2-card-head">
          <h2 class="v2-card-title">Köprü Geçmişim</h2>
        </div>
        <div class="v2-stack" id="v2-bridge-history">
          ${V2.skeletonRows(2)}
        </div>
      </section>
    `;

    let bridgeCfg = { min_amount: 15, max_amount: 50, fee_rate: 0.002, bridge_vault_address: '' };

    const updateNetPreview = () => {
      const amt = Number(container.querySelector('#v2-br-amt').value || 0);
      const netEl = container.querySelector('#v2-br-net');
      if (!amt || amt <= 0) { netEl.textContent = '— wBCT'; return; }
      const fee = amt * Number(bridgeCfg.fee_rate || 0);
      const net = Math.max(0, amt - fee);
      netEl.textContent = V2.fmtNum(net, 4) + ' wBCT (Ücret: ' + V2.fmtNum(fee, 4) + ' BCT)';
    };

    container.querySelector('#v2-br-amt').addEventListener('input', updateNetPreview);

    container.querySelectorAll('[data-br-dir]').forEach((btn) => {
      btn.addEventListener('click', () => {
        const dir = btn.getAttribute('data-br-dir');
        container.querySelectorAll('[data-br-dir]').forEach((b) => b.classList.toggle('active', b === btn));
        container.querySelector('#v2-br-form-l1').hidden = dir !== 'l1_to_evm';
        container.querySelector('#v2-br-form-evm').hidden = dir !== 'evm_to_l1';
      });
    });

    // Load live bridge config
    const cfgEl = container.querySelector('#v2-bridge-config');
    try {
      const res = await V2.apiGet('/api/v1/bridge/config');
      const d = res.data || res;
      bridgeCfg = d;
      const isOp = d.operational !== false && d.enabled !== false;
      const feePct = d.fee_rate != null ? ('%' + (Number(d.fee_rate) * 100).toFixed(2).replace(/\.00$/, '')) : '%0.2';
      container.querySelector('#v2-br-peg').textContent = d.conversion_ratio || '1 BCT = 1 wBCT';
      const stChip = container.querySelector('#v2-br-status');
      stChip.textContent = isOp ? 'Aktif' : 'Bakımda';
      stChip.className = 'v2-chip ' + (isOp ? 'ok' : 'warn');
      container.querySelector('#v2-br-limits').textContent = `Min ${d.min_amount ?? 15} · Max ${d.max_amount ?? 50} BCT`;

      const vaultAddr = d.bridge_vault_address || d.vault_address || '';
      cfgEl.innerHTML = `
        <div class="v2-grid-2">
          <div class="v2-stat"><span class="v2-stat-lbl">Köprü Ücreti</span><span class="v2-stat-val mono">${V2.esc(feePct)}</span></div>
          <div class="v2-stat"><span class="v2-stat-lbl">Base Relayer Gazı</span><span class="v2-stat-val mono">${V2.esc(d.relayer?.balance_formatted || '—')}</span></div>
        </div>
        ${vaultAddr ? `
          <div class="v2-list-item">
            <div style="min-width:0;">
              <div style="font-size:11.5px;color:var(--v2-text-muted);">Köprü Kasası (Vault)</div>
              <div class="mono" style="font-size:11.5px;word-break:break-all;">${V2.esc(vaultAddr)}</div>
            </div>
            <button type="button" class="v2-btn v2-btn-secondary xs" data-copy="${V2.esc(vaultAddr)}">Kopyala</button>
          </div>
        ` : ''}
      `;
    } catch (_e) {
      cfgEl.innerHTML = `<div class="v2-empty"><div class="v2-empty-desc">Köprü yapılandırması alınamadı.</div></div>`;
    }

    // Submit L1 -> Base Order
    container.querySelector('#v2-br-form-l1').addEventListener('submit', async (ev) => {
      ev.preventDefault();
      const amt = Number(container.querySelector('#v2-br-amt').value);
      const evm = container.querySelector('#v2-br-evm').value.trim();
      if (!/^0x[a-fA-F0-9]{40}$/.test(evm)) {
        V2.toast('Geçerli bir Base (0x...) adresi girin.', true);
        return;
      }
      if (!Number.isFinite(amt) || amt < Number(bridgeCfg.min_amount || 1) || amt > Number(bridgeCfg.max_amount || 1000000)) {
        V2.toast(`Tutar ${bridgeCfg.min_amount ?? 15} ile ${bridgeCfg.max_amount ?? 50} BCT arasında olmalıdır.`, true);
        return;
      }
      const btn = container.querySelector('#v2-br-submit');
      btn.disabled = true;
      try {
        const activeW = V2.state.wallet;
        const canonical = `BRIDGE_ORDER:L1_TO_EVM:${activeW.address}:${evm.toLowerCase()}:${amt.toFixed(8)}:base`;
        const auth = await V2.signAction(canonical);
        const r = await V2.apiPost('/api/v1/bridge/order', {
          direction: 'L1_TO_EVM',
          bct_address: activeW.address,
          evm_address: evm,
          amount: amt,
          chain: 'base',
          ...auth
        });
        if (r.success === false) throw new Error(r.message || 'Köprü emri oluşturulamadı');
        const ord = r.data || r;
        const bid = ord.bridge_id || ord.id || '';
        const vault = bridgeCfg.bridge_vault_address || ord.vault_address || '';
        V2.toast('Köprü emri oluşturuldu! Şimdi BCT kilitleyip onaylayın.');
        const actBox = container.querySelector('#v2-br-active-order');
        actBox.hidden = false;
        actBox.innerHTML = `
          <form class="v2-card v2-stack" id="v2-br-confirm-form">
            <div class="v2-row between"><span class="v2-card-title">2. Adım: Kilidi Onayla</span><span class="v2-chip ok mono">${V2.esc(bid)}</span></div>
            <p class="v2-page-sub" style="margin:0;"><strong>${V2.esc(V2.fmtBct(amt))}</strong> tutarını köprü kasasına (<span class="mono">${V2.esc(V2.shortAddr(vault, 12, 8))}</span>) gönderdikten sonra L1 işlem hash'ini girin.</p>
            <input class="v2-input mono" id="v2-br-l1-tx" type="text" placeholder="64 karakterlik L1 Tx Hash" required>
            <button type="submit" class="v2-btn v2-btn-primary sm">Kilidi Doğrula ve wBCT Gönder</button>
          </form>
        `;
        actBox.querySelector('#v2-br-confirm-form').addEventListener('submit', async (cev) => {
          cev.preventDefault();
          const txHash = actBox.querySelector('#v2-br-l1-tx').value.trim().toLowerCase();
          try {
            const cAuth = await V2.signAction(`BRIDGE_CONFIRM:${bid}:${txHash}`, false);
            const cr = await V2.apiPost('/api/v1/bridge/confirm', { bridge_id: bid, tx_hash: txHash, ...cAuth });
            if (cr.success === false) throw new Error(cr.message || 'Doğrulama başarısız');
            V2.toast('Kilit doğrulandı! Base wBCT transferi işleme alındı.');
            actBox.hidden = true;
          } catch (cerr) { V2.toast(cerr.message || 'Doğrulama başarısız', true); }
        });
      } catch (err) {
        V2.toast(err.message || 'Köprü emri oluşturulamadı', true);
      } finally {
        btn.disabled = false;
      }
    });

    // Submit Base -> L1 Burn Claim
    container.querySelector('#v2-br-form-evm').addEventListener('submit', async (ev) => {
      ev.preventDefault();
      const evmTx = container.querySelector('#v2-br-burn-tx').value.trim().toLowerCase();
      const bctDest = container.querySelector('#v2-br-bct-dest').value.trim();
      const btn = container.querySelector('#v2-br-claim-btn');
      btn.disabled = true;
      try {
        const r = await V2.apiPost('/api/v1/bridge/claim_burn', { evm_tx_hash: evmTx, bct_address: bctDest });
        if (r.success === false) throw new Error(r.message || 'Kilit açılamadı');
        V2.toast('Base yakımı doğrulandı! BCT cüzdanınıza aktarıldı.');
        container.querySelector('#v2-br-form-evm').reset();
      } catch (err) {
        V2.toast(err.message || 'Claim başarısız', true);
      } finally {
        btn.disabled = false;
      }
    });

    // Bridge History
    const histEl = container.querySelector('#v2-bridge-history');
    if (!w) {
      histEl.innerHTML = `<div class="v2-empty"><span class="material-symbols-outlined">sync_alt</span><div class="v2-empty-title">Geçmiş için cüzdan bağlayın</div></div>`;
      return;
    }
    try {
      const res = await V2.apiGet('/api/v1/bridge/history/' + encodeURIComponent(w.address));
      const items = V2.unwrapList(res, 'orders').length ? V2.unwrapList(res, 'orders') : V2.unwrapList(res, 'history');
      if (!items.length) {
        histEl.innerHTML = `<div class="v2-empty"><span class="material-symbols-outlined">history</span><div class="v2-empty-title">Henüz köprü işleminiz yok</div></div>`;
      } else {
        histEl.innerHTML = items.slice(0, 15).map((o) => `
          <div class="v2-list-item">
            <div>
              <div style="font-weight:600;font-size:13.5px;">${V2.esc(o.direction || 'BCT ↔ wBCT')}</div>
              <div style="font-size:11.5px;color:var(--v2-text-muted);">${V2.esc(V2.timeAgo(o.created_at || o.timestamp))}</div>
            </div>
            <div style="text-align:right;">
              <div class="mono" style="font-weight:600;color:var(--v2-primary);">${V2.esc(V2.fmtBct(o.amount_bct ?? o.amount ?? 0))}</div>
              <span class="v2-chip">${V2.esc(o.status || 'Bekliyor')}</span>
            </div>
          </div>
        `).join('');
      }
    } catch (_e) {
      histEl.innerHTML = `<div class="v2-empty"><div class="v2-empty-desc">Köprü geçmişi alınamadı.</div></div>`;
    }
  };

  /* ── 11. SİSTEM & BOT CÜZDANLARI (L1 Protokol Kasaları + Base Botlar) ── */
  P['system-wallets'] = async function renderSystemWallets(container) {
    container.className = 'v2-container';
    container.innerHTML = `
      <div class="v2-page-head">
        <div>
          <h1 class="v2-page-title">Sistem Cüzdanları</h1>
          <p class="v2-page-sub">L1 protokol kasaları ve Base Mainnet piyasa/relayer cüzdanları canlı şeffaflık görünümü.</p>
        </div>
      </div>

      <section class="v2-card v2-stack">
        <div class="v2-card-title">LockTrace L1 Protokol Kasaları</div>
        <div class="v2-grid-2" id="v2-l1-vaults">${V2.skeletonRows(2)}</div>
      </section>

      <section class="v2-card v2-stack">
        <div class="v2-card-head">
          <h2 class="v2-card-title">Base Mainnet Bot &amp; Relayer Cüzdanları</h2>
          <span class="v2-chip info" id="v2-bot-ver">Base</span>
        </div>
        <div class="v2-grid-2" id="v2-sysw-list">${V2.skeletonRows(2)}</div>
      </section>
    `;

    const [st, botRes] = await Promise.all([
      V2.refreshNetwork(),
      V2.apiGet('/api/v1/market/bot-wallets').catch(() => null)
    ]);

    const s = st || {};
    const vaults = [
      { name: 'Protokol Hazinesi', val: (s.treasury_formatted || V2.fmtNum(s.treasury_balance || 0)) + ' BCT', addr: 'BCT_HAZINE_0000000000000000000000000000000000000000', tag: 'L1 Hazine' },
      { name: 'Köprü Kasası (Bridge Vault)', val: (s.bridge_vault_formatted || V2.fmtNum(s.bridge_vault_locked || 0)) + ' BCT', addr: 'BCT_BRIDGE_VAULT_000000000000000000000000000000000', tag: '1:1 Kilit' },
      { name: 'Validator Stake Kasası', val: (s.validator_stake_vault_formatted || V2.fmtNum(s.validator_stake_vault_locked || 0)) + ' BCT', addr: s.validator_stake_vault_address || 'BCT_STAKE_VAULT_00000000000000000000000000000000', tag: 'Staking' },
      { name: 'Yakım Adresi (Burn)', val: (s.burn_address_formatted || V2.fmtNum(s.burn_address_balance || 0)) + ' BCT', addr: 'BCT0000000000000000000000000000000000000000', tag: 'Yakılan' }
    ];
    container.querySelector('#v2-l1-vaults').innerHTML = vaults.map((v) => `
      <div class="v2-list-item" style="flex-direction:column;align-items:stretch;gap:6px;">
        <div class="v2-row between"><span style="font-weight:600;font-size:13.5px;">${V2.esc(v.name)}</span><span class="v2-chip ok">${V2.esc(v.tag)}</span></div>
        <div class="mono" style="font-size:16px;font-weight:700;color:var(--v2-primary);">${V2.esc(v.val)}</div>
        <div class="v2-row between">
          <span class="mono" style="font-size:11px;color:var(--v2-text-muted);">${V2.esc(V2.shortAddr(v.addr, 12, 8))}</span>
          <button type="button" class="v2-btn v2-btn-ghost xs" data-copy="${V2.esc(v.addr)}">Kopyala</button>
        </div>
      </div>
    `).join('');

    const box = container.querySelector('#v2-sysw-list');
    const bd = botRes && (botRes.data || botRes);
    if (bd && bd.engine_version) container.querySelector('#v2-bot-ver').textContent = bd.engine_version;
    const bots = V2.unwrapList(botRes, 'wallets');
    const relayer = bd && bd.relayer;
    const cards = bots.map((b) => `
      <div class="v2-list-item" style="flex-direction:column;align-items:stretch;gap:6px;">
        <div class="v2-row between">
          <span style="font-weight:600;font-size:13.5px;">${V2.esc(b.name || 'Bot Cüzdanı')}</span>
          <span class="v2-chip ${b.gas_ok ? 'ok' : 'warn'}">${V2.esc(b.status || b.role || 'Base')}</span>
        </div>
        <div class="mono" style="font-size:12.5px;color:var(--v2-text-secondary);">
          ${V2.esc(b.eth_formatted || (V2.fmtNum(b.eth_balance || 0, 5) + ' ETH'))} ·
          ${V2.esc(b.usdc_formatted || (V2.fmtNum(b.usdc_balance || 0, 2) + ' USDC'))} ·
          <strong style="color:var(--v2-primary);">${V2.esc(b.wbct_formatted || (V2.fmtNum(b.wbct_balance || 0, 2) + ' wBCT'))}</strong>
        </div>
        <div class="v2-row between">
          <span class="mono" style="font-size:11px;color:var(--v2-text-muted);">${V2.esc(V2.shortAddr(b.address, 10, 8))}</span>
          <button type="button" class="v2-btn v2-btn-ghost xs" data-copy="${V2.esc(b.address)}">Kopyala</button>
        </div>
      </div>
    `);
    if (relayer && relayer.relayer_address) {
      cards.unshift(`
        <div class="v2-list-item" style="flex-direction:column;align-items:stretch;gap:6px;">
          <div class="v2-row between">
            <span style="font-weight:600;font-size:13.5px;">Base Bridge Relayer</span>
            <span class="v2-chip ${relayer.is_operational ? 'ok' : 'warn'}">${V2.esc(relayer.quorum_mode || 'Aktif')}</span>
          </div>
          <div class="mono" style="font-size:15px;font-weight:700;color:var(--v2-primary);">${V2.esc(relayer.balance_formatted || '—')} <span style="font-size:12px;color:var(--v2-text-muted);">(${V2.esc(relayer.balance_usd_formatted || '')})</span></div>
          <div class="v2-row between">
            <span class="mono" style="font-size:11px;color:var(--v2-text-muted);">${V2.esc(V2.shortAddr(relayer.relayer_address, 10, 8))}</span>
            <button type="button" class="v2-btn v2-btn-ghost xs" data-copy="${V2.esc(relayer.relayer_address)}">Kopyala</button>
          </div>
        </div>
      `);
    }
    box.innerHTML = cards.length ? cards.join('') : `<div class="v2-empty"><div class="v2-empty-desc">Bot cüzdan verisi alınamadı.</div></div>`;
  };

  /* ── 12. API & GELİŞTİRİCİ (api-docs) ── */
  P['api-docs'] = async function renderApiDocs(container) {
    container.className = 'v2-container';
    const endpoints = [
      { method: 'GET', path: '/api/v1/health', desc: 'Sunucu sağlık ve protokol sürümü' },
      { method: 'GET', path: '/api/v1/stats', desc: 'Canlı zincir, blok ve arz istatistikleri' },
      { method: 'GET', path: '/api/v1/market/price', desc: 'Anlık BCT/USD piyasa fiyatı' },
      { method: 'GET', path: '/api/v1/blocks/latest?limit=5', desc: 'Son onaylanan bloklar' },
      { method: 'GET', path: '/api/v1/transactions/latest?limit=5', desc: 'Son ağ işlemleri' },
      { method: 'GET', path: '/api/v1/bns/names', desc: 'Kayıtlı .bct BNS isimleri' },
      { method: 'GET', path: '/api/v1/space/feed', desc: 'Space sosyal akış gönderileri' },
      { method: 'GET', path: '/api/v1/nodes', desc: 'Aktif doğrulayıcı ve gözlemci düğümler' }
    ];

    container.innerHTML = `
      <div class="v2-page-head">
        <div>
          <h1 class="v2-page-title">API &amp; Geliştirici</h1>
          <p class="v2-page-sub">Temel REST API uç noktalarını tek tıkla canlı olarak test edin.</p>
        </div>
      </div>

      <section class="v2-card v2-stack" id="v2-api-list">
        ${endpoints.map((ep) => `
          <div class="v2-list-item">
            <div style="min-width:0;">
              <div class="v2-row">
                <span class="v2-chip ok mono">${ep.method}</span>
                <span class="mono" style="font-size:13px;font-weight:600;word-break:break-all;">${V2.esc(ep.path)}</span>
              </div>
              <div style="font-size:12px;color:var(--v2-text-muted);margin-top:4px;">${V2.esc(ep.desc)}</div>
            </div>
            <button type="button" class="v2-btn v2-btn-secondary xs" data-test-api="${V2.esc(ep.path)}">Test Et</button>
          </div>
        `).join('')}
      </section>

      <section class="v2-card v2-stack" id="v2-api-output-card" hidden>
        <div class="v2-row between">
          <span class="v2-card-title mono" id="v2-api-output-title">Yanıt</span>
          <span class="v2-chip ok" id="v2-api-output-status">200 OK</span>
        </div>
        <pre class="v2-code" id="v2-api-output"></pre>
      </section>
    `;

    container.querySelector('#v2-api-list').addEventListener('click', async (ev) => {
      const btn = ev.target.closest('[data-test-api]');
      if (!btn) return;
      const path = btn.getAttribute('data-test-api');
      const card = container.querySelector('#v2-api-output-card');
      const title = container.querySelector('#v2-api-output-title');
      const stChip = container.querySelector('#v2-api-output-status');
      const pre = container.querySelector('#v2-api-output');
      card.hidden = false;
      title.textContent = path;
      stChip.textContent = '…';
      stChip.className = 'v2-chip';
      pre.textContent = 'İstek gönderiliyor...';
      try {
        const res = await V2.apiGet(path, { force: true, ttl: 0 });
        stChip.textContent = '200 OK';
        stChip.className = 'v2-chip ok';
        pre.textContent = JSON.stringify(res, null, 2);
      } catch (err) {
        stChip.textContent = 'HATA';
        stChip.className = 'v2-chip err';
        pre.textContent = 'Hata: ' + (err.message || err);
      }
    });
  };

  /* ── 13. GÜVENLİK & AYARLAR (settings) ── */
  P.settings = async function renderSettings(container) {
    container.className = 'v2-container narrow';
    const currentTheme = document.documentElement.getAttribute('data-theme') || 'dark';

    container.innerHTML = `
      <div class="v2-page-head">
        <div>
          <h1 class="v2-page-title">Güvenlik &amp; Ayarlar</h1>
          <p class="v2-page-sub">Görünüm, PWA kurulumu, bütünlük doğrulaması ve belgeler.</p>
        </div>
      </div>

      <section class="v2-card v2-stack">
        <div class="v2-card-title">Kasa &amp; İmzalama Güvenliği</div>
        <div class="v2-list-item">
          <div>
            <div style="font-weight:600;font-size:13.5px;">Yerel Şifreleme</div>
            <div style="font-size:11.5px;color:var(--v2-text-muted);">
              ${V2.state.wallet && V2.state.wallet.vaultEncrypted
                ? 'PBKDF2-600k + AES-256-GCM PIN Kasası aktif'
                : 'IndexedDB AES-256-GCM (v4) cihaz şifrelemesi aktif'}
            </div>
          </div>
          <span class="v2-chip ok">${V2.state.wallet && V2.isVaultUnlockedInMemory(V2.state.wallet.address) ? 'Oturum Açık' : 'Korumalı'}</span>
        </div>
        ${V2.state.wallet ? `
          <button type="button" class="v2-btn v2-btn-secondary sm" id="v2-lock-vault-btn">
            <span class="material-symbols-outlined">lock</span>
            <span>Oturum Anahtarlarını Kilitle</span>
          </button>
        ` : ''}
      </section>

      <section class="v2-card v2-stack">
        <div class="v2-card-title">Görünüm</div>
        <div class="v2-list-item">
          <div>
            <div style="font-weight:600;font-size:14px;">Tema Modu</div>
            <div style="font-size:12px;color:var(--v2-text-muted);">Obsidian Koyu (Stitch v2) veya Açık Tema</div>
          </div>
          <div class="v2-pills">
            <button type="button" class="v2-pill ${currentTheme === 'dark' ? 'active' : ''}" data-set-theme="dark">Koyu</button>
            <button type="button" class="v2-pill ${currentTheme === 'light' ? 'active' : ''}" data-set-theme="light">Açık</button>
          </div>
        </div>
      </section>

      <section class="v2-card v2-stack">
        <div class="v2-card-title">Uygulama Olarak Yükle (PWA — Web, Android, iOS)</div>
        <p class="v2-page-sub" style="margin:0;">LockTrace v2'yi telefonunuzun veya bilgisayarınızın ana ekranına ekleyip uygulama gibi kullanabilirsiniz.</p>
        <button type="button" class="v2-btn v2-btn-primary sm" id="v2-pwa-install-btn" ${V2.state.deferredInstallPrompt ? '' : 'hidden'}>
          <span class="material-symbols-outlined">install_mobile</span>
          <span>Cihaza Yükle (PWA)</span>
        </button>
        <details class="v2-details">
          <summary><span>iOS (Safari) ve Android Kurulum Adımları</span><span class="material-symbols-outlined">expand_more</span></summary>
          <div class="v2-details-body" style="font-size:13px;color:var(--v2-text-secondary);">
            <div><strong>iOS (Safari):</strong> Alt menüden <em>Paylaş</em> simgesine dokunun → <em>Ana Ekrana Ekle</em> seçin.</div>
            <div style="margin-top:6px;"><strong>Android (Chrome):</strong> Sağ üst menüden <em>Uygulamayı Yükle</em> veya <em>Ana Ekrana Ekle</em> seçin.</div>
          </div>
        </details>
      </section>

      <section class="v2-card v2-stack">
        <div class="v2-card-title">Ağ Sağlığı &amp; Bütünlük</div>
        <div class="v2-list-item" id="v2-health-row">
          <span style="font-size:13px;color:var(--v2-text-secondary);">Sunucu sağlık durumu kontrol ediliyor...</span>
        </div>
        <div class="v2-list-item" id="v2-integrity-row">
          <span style="font-size:13px;color:var(--v2-text-secondary);">Ön yüz bütünlük durumu kontrol ediliyor...</span>
        </div>
        <div class="v2-row wrap">
          <a href="/whitepaper.pdf" target="_blank" rel="noopener" class="v2-btn v2-btn-secondary sm">
            <span class="material-symbols-outlined">description</span>
            <span>Whitepaper (PDF)</span>
          </a>
          <a href="/" class="v2-btn v2-btn-ghost sm">
            <span class="material-symbols-outlined">undo</span>
            <span>Klasik Arayüze Geç</span>
          </a>
        </div>
      </section>

      ${V2.state.wallet ? `
        <form class="v2-card v2-stack" id="v2-notif-prefs-form">
          <div class="v2-card-title">Bildirim Tercihleri</div>
          <div class="v2-grid-2" id="v2-notif-prefs-grid">
            ${[
              ['likes', 'Beğeniler'],
              ['comments', 'Yorumlar'],
              ['follows', 'Takipçiler'],
              ['transfers', 'Transferler'],
              ['staking', 'Staking'],
              ['system', 'Sistem']
            ].map(([k, lbl]) => `
              <label class="v2-list-item clickable" style="cursor:pointer;">
                <span style="font-size:13px;font-weight:500;">${lbl}</span>
                <input type="checkbox" data-pref-key="${k}" style="width:18px;height:18px;accent-color:var(--v2-primary);">
              </label>
            `).join('')}
          </div>
          <button type="submit" class="v2-btn v2-btn-primary sm" id="v2-notif-save-btn">Tercihleri İmzala ve Kaydet</button>
        </form>
      ` : ''}
    `;

    const lockBtn = container.querySelector('#v2-lock-vault-btn');
    if (lockBtn) {
      lockBtn.addEventListener('click', () => {
        V2.lockSessionVault();
        V2.navigate('settings');
      });
    }

    container.querySelectorAll('[data-set-theme]').forEach((btn) => {
      btn.addEventListener('click', () => {
        const t = btn.getAttribute('data-set-theme');
        document.documentElement.setAttribute('data-theme', t);
        try { localStorage.setItem('locktrace_uiv2_theme', t); } catch (_e) { /* ignore */ }
        container.querySelectorAll('[data-set-theme]').forEach((b) => b.classList.toggle('active', b === btn));
        V2.toast(t === 'dark' ? 'Koyu tema aktif' : 'Açık tema aktif');
      });
    });

    const installBtn = container.querySelector('#v2-pwa-install-btn');
    if (installBtn && V2.state.deferredInstallPrompt) {
      installBtn.addEventListener('click', async () => {
        V2.state.deferredInstallPrompt.prompt();
        await V2.state.deferredInstallPrompt.userChoice;
        V2.state.deferredInstallPrompt = null;
        installBtn.hidden = true;
      });
    }

    const healthRow = container.querySelector('#v2-health-row');
    try {
      const hRes = await V2.apiGet('/api/v1/health', { force: true, ttl: 0 });
      const hd = hRes.data || hRes;
      healthRow.innerHTML = `
        <div>
          <div style="font-weight:600;font-size:13.5px;">Protokol v${V2.esc(hd.version || '—')} · ${V2.esc(hd.network || 'mainnet')}</div>
          <div style="font-size:11.5px;color:var(--v2-text-muted);">${V2.esc(hd.consensus || '')} · ${V2.esc(hd.storage_engine || '')}</div>
        </div>
        <span class="v2-chip ${hd.chain_valid !== false ? 'ok' : 'err'}">${hd.status === 'healthy' ? 'Sağlıklı' : V2.esc(hd.status || 'Aktif')}</span>
      `;
    } catch (_e) {
      healthRow.innerHTML = `<span style="font-size:13px;color:var(--v2-text-muted);">Sağlık bilgisi alınamadı.</span>`;
    }

    const prefForm = container.querySelector('#v2-notif-prefs-form');
    if (prefForm && V2.state.wallet) {
      const w = V2.state.wallet;
      V2.apiGet('/api/v1/notifications/preferences?wallet=' + encodeURIComponent(w.address), { force: true, ttl: 0 })
        .then((pr) => {
          const prefs = (pr.data && pr.data.preferences) || pr.preferences || {};
          prefForm.querySelectorAll('[data-pref-key]').forEach((cb) => {
            cb.checked = Boolean(prefs[cb.getAttribute('data-pref-key')]);
          });
        }).catch(() => {});

      prefForm.addEventListener('submit', async (ev) => {
        ev.preventDefault();
        const btn = container.querySelector('#v2-notif-save-btn');
        btn.disabled = true;
        try {
          const ordered = {};
          ['comments', 'follows', 'likes', 'staking', 'system', 'transfers'].forEach((k) => {
            const cb = prefForm.querySelector(`[data-pref-key="${k}"]`);
            ordered[k] = Boolean(cb && cb.checked);
          });
          const pHash = global.ethers.sha256(global.ethers.toUtf8Bytes(JSON.stringify(ordered))).replace(/^0x/, '').slice(0, 16);
          const auth = await V2.signAction(`LOCKTRACE_PUSH_PREFS:${w.address}:${pHash}`, false);
          const r = await V2.apiPost('/api/v1/notifications/preferences', { wallet_address: w.address, preferences: ordered, ...auth });
          if (r.success === false) throw new Error(r.message || 'Kaydedilemedi');
          V2.toast('Bildirim tercihleri kaydedildi!');
        } catch (err) { V2.toast(err.message || 'Tercihler kaydedilemedi', true); }
        finally { btn.disabled = false; }
      });
    }

    const intRow = container.querySelector('#v2-integrity-row');
    try {
      const res = await V2.apiGet('/api/v1/frontend/integrity');
      const ok = Boolean(res.verified || res.data?.verified);
      intRow.innerHTML = `
        <div>
          <div style="font-weight:600;font-size:14px;">Kriptografik Bütünlük</div>
          <div style="font-size:12px;color:var(--v2-text-muted);">Strict CSP (script-src-attr 'none') aktif</div>
        </div>
        <span class="v2-chip ${ok ? 'ok' : 'warn'}">${ok ? 'Doğrulandı' : 'Geliştirme'}</span>
      `;
    } catch (_e) {
      intRow.innerHTML = `<span style="font-size:13px;color:var(--v2-text-muted);">Bütünlük bilgisi alınamadı.</span>`;
    }
  };
})(window);
