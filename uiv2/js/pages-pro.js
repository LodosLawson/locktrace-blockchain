/* ==========================================================================
   LockTrace UI v2 — Pro Pages (English · Full Non-Custodial Functionality)
   Pages: bns, explorer, nodes, bridge, system-wallets, api-docs, settings
   ========================================================================== */

(function (global) {
  'use strict';

  const V2 = global.LTv2;
  const P = (V2.pages = V2.pages || {});

  /* Immutable canonical protocol endpoints/contracts (never trust mutated API bridge targets) */
  const CANONICAL_BRIDGE_VAULT = 'BCT_BRIDGE_VAULT_000000000000000000000000000000000';
  const CANONICAL_WBCT_CONTRACT = '0xCa6152Ae0E785F90ED65cd706B386E5B83D0EB28';
  const CANONICAL_BRIDGE_FREEZE = Object.freeze({
    BRIDGE_VAULT: CANONICAL_BRIDGE_VAULT,
    WBCT_CONTRACT: CANONICAL_WBCT_CONTRACT
  });
  if (!Object.prototype.hasOwnProperty.call(V2, 'CANONICAL_BRIDGE')) {
    Object.defineProperty(V2, 'CANONICAL_BRIDGE', {
      value: CANONICAL_BRIDGE_FREEZE,
      writable: false,
      configurable: false,
      enumerable: true
    });
  }

  function verifyBridgePayloadAddresses(payload) {
    if (!payload || typeof payload !== 'object') {
      return { ok: true, mismatches: [] };
    }
    const mismatches = [];
    const checkVal = (label, raw, canonical) => {
      const s = String(raw || '').trim();
      if (s && s.toLowerCase() !== canonical.toLowerCase()) {
        mismatches.push(`${label} mismatch (reported: ${s}, expected: ${canonical})`);
      }
    };
    checkVal('Bridge Vault', payload.bridge_vault_address, CANONICAL_BRIDGE_VAULT);
    checkVal('Bridge Vault', payload.vault_address, CANONICAL_BRIDGE_VAULT);
    checkVal('wBCT Contract', payload.wbct_contract_address, CANONICAL_WBCT_CONTRACT);
    checkVal('wBCT Contract', payload.contract_address, CANONICAL_WBCT_CONTRACT);
    if (payload.supported_chains && payload.supported_chains.base) {
      checkVal('Base wBCT Contract', payload.supported_chains.base.contract_address, CANONICAL_WBCT_CONTRACT);
    }
    if (payload.supported_chains && payload.supported_chains['base-sepolia']) {
      checkVal('Base Sepolia wBCT Contract', payload.supported_chains['base-sepolia'].contract_address, CANONICAL_WBCT_CONTRACT);
    }
    return { ok: mismatches.length === 0, mismatches };
  }

  /* ── 7. BNS (.bct DOMAINS) ── */
  P.bns = async function renderBns(container) {
    container.className = 'v2-container';
    container.innerHTML = `
      <div class="v2-page-head">
        <div>
          <h1 class="v2-page-title">BNS Domains (.bct)</h1>
          <p class="v2-page-sub">Register permanent <span class="mono">.bct</span> handles, browse the marketplace, or bid on existing names.</p>
        </div>
        <div class="v2-pills v2-morph-tabs" role="tablist">
          <button type="button" class="v2-icon-pill active" data-bns-tab="search" aria-label="Register" title="Search & Register">
            <span class="material-symbols-outlined">search</span>
            <span class="v2-ip-lbl">Register</span>
          </button>
          <button type="button" class="v2-icon-pill" data-bns-tab="market" aria-label="Marketplace" title="Marketplace">
            <span class="material-symbols-outlined">storefront</span>
            <span class="v2-ip-lbl">Marketplace</span>
          </button>
          <button type="button" class="v2-icon-pill" data-bns-tab="mine" aria-label="My Domains" title="My Domains">
            <span class="material-symbols-outlined">badge</span>
            <span class="v2-ip-lbl">My Domains</span>
          </button>
        </div>
      </div>

      <div id="v2-bns-pane-search" class="v2-stack">
        <div class="v2-grid-3">
          <div class="v2-stat"><span class="v2-stat-lbl">3 Characters (Premium)</span><span class="v2-stat-val mono" style="color:var(--v2-primary);font-size:17px;">100 BCT</span></div>
          <div class="v2-stat"><span class="v2-stat-lbl">4 Characters (Standard)</span><span class="v2-stat-val mono" style="color:var(--v2-primary);font-size:17px;">50 BCT</span></div>
          <div class="v2-stat"><span class="v2-stat-lbl">5+ Characters (General)</span><span class="v2-stat-val mono" style="color:var(--v2-primary);font-size:17px;">10 BCT</span></div>
        </div>
        <form class="v2-card v2-row wrap" id="v2-bns-search-form">
          <input class="v2-input mono" id="v2-bns-query" type="text" placeholder="Search handle: e.g. satoshi (3–24 chars)" style="flex:1;min-width:190px;" autocomplete="off">
          <button type="submit" class="v2-btn v2-btn-primary">
            <span class="material-symbols-outlined">search</span>
            <span>Check</span>
          </button>
        </form>
        <div id="v2-bns-result"></div>
        <details class="v2-details">
          <summary><span>BNS Pricing &amp; How It Works</span><span class="material-symbols-outlined">expand_more</span></summary>
          <div class="v2-details-body v2-stack" style="font-size:13px;color:var(--v2-text-secondary);">
            <div>• <strong>Permanent Ownership:</strong> Registered <span class="mono">.bct</span> handles require zero renewal fees.</div>
            <div>• <strong>Offers &amp; Marketplace:</strong> Make escrowed BCT offers on any registered name or list your handles for sale.</div>
            <div>• <strong>Tokenomics:</strong> 80% of registration fees return to the Protocol Treasury and 20% go to validators/miners.</div>
          </div>
        </details>
      </div>

      <div id="v2-bns-pane-market" class="v2-stack" hidden>
        <div class="v2-row between wrap">
          <div class="v2-pills v2-morph-tabs" role="tablist">
            <button type="button" class="v2-icon-pill active" data-bns-mfilter="sale" aria-label="For Sale" title="For Sale">
              <span class="material-symbols-outlined">sell</span>
              <span class="v2-ip-lbl">For Sale</span>
            </button>
            <button type="button" class="v2-icon-pill" data-bns-mfilter="all" aria-label="All Registered (Bid)" title="All Registered (Make Offer)">
              <span class="material-symbols-outlined">gavel</span>
              <span class="v2-ip-lbl">All (Bid)</span>
            </button>
          </div>
          <span class="v2-chip" id="v2-bns-count">—</span>
        </div>
        <div class="v2-stack" id="v2-bns-market-list">${V2.skeletonRows(4)}</div>
      </div>

      <div id="v2-bns-pane-mine" class="v2-stack" hidden>
        <section class="v2-card v2-stack">
          <div class="v2-card-title">Owned Handles</div>
          <div class="v2-stack" id="v2-bns-my-names">${V2.skeletonRows(2)}</div>
        </section>
        <section class="v2-card v2-stack">
          <div class="v2-card-title">Incoming &amp; Outgoing Offers</div>
          <div class="v2-stack" id="v2-bns-my-offers">${V2.skeletonRows(2)}</div>
        </section>
      </div>
    `;

    const resEl = container.querySelector('#v2-bns-result');
    const marketListEl = container.querySelector('#v2-bns-market-list');
    const countEl = container.querySelector('#v2-bns-count');
    let marketFilter = 'sale';

    const openOfferModal = (name) => {
      V2.openBnsOfferModal(name, { onSuccess: loadMine });
    };

    const openListModal = (name) => {
      const full = name.endsWith('.bct') ? name : name + '.bct';
      V2.openModal('List for Sale — ' + full, `
        <form class="v2-stack" id="v2-bns-list-form">
          <div class="v2-field">
            <label class="v2-label" for="v2-list-price">Sale Price (BCT · Enter 0 to delist)</label>
            <input class="v2-input lg mono" id="v2-list-price" type="number" step="any" min="0" placeholder="25" required>
          </div>
          <button type="submit" class="v2-btn v2-btn-primary block" id="v2-list-submit">Save Listing</button>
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
            const auth = await V2.signAction(`BNS_LIST:${full}:${w.address}:${price}`, true);
            const r = await V2.apiPost('/api/v1/bns/market/list', { name: full, owner: w.address, price, ...auth });
            if (r.success === false) throw new Error(r.message || 'Listing failed');
            V2.toast(price > 0 ? (full + ' listed for sale!') : (full + ' delisted'));
            V2.closeModal();
            loadMine();
          } catch (err) { V2.toast(err.message || 'Listing failed', true); }
          finally { btn.disabled = false; }
        });
      }
    };

    const openTransferModal = (name) => {
      const full = name.endsWith('.bct') ? name : name + '.bct';
      V2.openModal('Transfer Handle — ' + full, `
        <form class="v2-stack" id="v2-bns-tr-form">
          <div class="v2-field">
            <label class="v2-label" for="v2-tr-to">New Owner (BCT Address)</label>
            <input class="v2-input mono" id="v2-tr-to" type="text" placeholder="BCT..." required>
          </div>
          <button type="submit" class="v2-btn v2-btn-primary block" id="v2-tr-submit">Confirm Transfer</button>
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
            const auth = await V2.signAction(`BNS_TRANSFER:${full}:${w.address}:${toAddr}`, true);
            const r = await V2.apiPost('/api/v1/bns/transfer', { name: full, from_address: w.address, to_address: toAddr, ...auth });
            if (r.success === false) throw new Error(r.message || 'Transfer failed');
            V2.toast(full + ' transferred!');
            V2.closeModal();
            loadMine();
          } catch (err) { V2.toast(err.message || 'Transfer failed', true); }
          finally { btn.disabled = false; }
        });
      }
    };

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
                  <div style="font-size:13px;color:var(--v2-text-secondary);margin-top:3px;">${tier ? V2.esc(tier) + ' · ' : ''}Registration Fee: <strong class="mono" style="color:var(--v2-primary);">${V2.esc(V2.fmtBct(cost))}</strong></div>
                </div>
                <span class="v2-chip ok">Available</span>
              </div>
              <button type="button" class="v2-btn v2-btn-primary block" id="v2-bns-reg-btn">
                <span class="material-symbols-outlined">verified</span>
                <span>Register ${V2.esc(full)} (${V2.esc(V2.fmtBct(cost))})</span>
              </button>
            </div>
          `;
          resEl.querySelector('#v2-bns-reg-btn').addEventListener('click', async (e) => {
            const btn = e.currentTarget;
            btn.disabled = true;
            try {
              const w = V2.state.wallet;
              const auth = await V2.signAction(`BNS_REGISTER:${full}:${w.address}:${cost}`, true);
              const r = await V2.apiPost('/api/v1/bns/register', { name: full, owner: w.address, ...auth });
              if (r.success === false) throw new Error(r.message || 'Registration failed');
              V2.toast(full + ' registered!');
              await V2.refreshBalance(true);
            } catch (err) { V2.toast(err.message || 'Registration failed', true); }
            finally { btn.disabled = false; }
          });
        } else {
          const owner = d.owner || d.address || '';
          const salePrice = Number(d.sale_price || d.list_price || 0);
          resEl.innerHTML = `
            <div class="v2-card v2-stack">
              <div class="v2-row between wrap">
                <div>
                  <div class="mono" style="font-size:19px;font-weight:700;">${V2.esc(full)}</div>
                  <div class="mono" style="font-size:12px;color:var(--v2-text-muted);margin-top:3px;">Owner: ${V2.esc(V2.shortAddr(owner, 10, 8))}</div>
                </div>
                <span class="v2-chip ${salePrice > 0 ? 'ok' : 'warn'}">${salePrice > 0 ? ('For Sale · ' + V2.fmtBct(salePrice)) : 'Registered'}</span>
              </div>
              <div class="v2-row wrap">
                ${salePrice > 0 ? `<button type="button" class="v2-btn v2-btn-primary sm" data-bns-buy="${V2.esc(full)}" data-bns-price="${salePrice}" data-bns-seller="${V2.esc(owner)}">Buy Now (${V2.esc(V2.fmtBct(salePrice))})</button>` : ''}
                <button type="button" class="v2-btn v2-btn-secondary sm" data-bns-offer="${V2.esc(full)}">
                  <span class="material-symbols-outlined" style="font-size:17px;">gavel</span>
                  <span>Make Offer</span>
                </button>
              </div>
            </div>
          `;
        }
      } catch (err) {
        resEl.innerHTML = `<div class="v2-card"><span style="color:var(--v2-error);">${V2.esc(err.message || 'Lookup failed')}</span></div>`;
      }
    });

    const loadMarket = async () => {
      marketListEl.innerHTML = V2.skeletonRows(4);
      try {
        const q = marketFilter === 'sale' ? '?for_sale=true&limit=50' : '?limit=50';
        const res = await V2.apiGet('/api/v1/bns/names' + q);
        const names = V2.unwrapList(res, 'names');
        countEl.textContent = names.length + ' handles';
        if (!names.length) {
          marketListEl.innerHTML = `<div class="v2-empty"><span class="material-symbols-outlined">storefront</span><div class="v2-empty-title">${marketFilter === 'sale' ? 'No active listings' : 'No registered handles'}</div><div class="v2-empty-desc">${marketFilter === 'sale' ? 'Switch to All Registered to bid on any existing .bct handle.' : ''}</div></div>`;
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
                <div class="mono" style="font-size:11.5px;color:var(--v2-text-muted);">Owner: ${V2.esc(V2.shortAddr(item.owner))}</div>
              </div>
              <div class="v2-row wrap" style="justify-content:flex-end;">
                ${isForSale ? `<button type="button" class="v2-btn v2-btn-primary xs" data-bns-buy="${V2.esc(full)}" data-bns-price="${salePrice}" data-bns-seller="${V2.esc(item.owner || '')}">Buy · ${V2.esc(V2.fmtBct(salePrice))}</button>` : ''}
                <button type="button" class="v2-btn v2-btn-secondary xs" data-bns-offer="${V2.esc(full)}">Make Offer</button>
              </div>
            </div>
          `;
        }).join('');
      } catch (_e) {
        marketListEl.innerHTML = `<div class="v2-empty"><div class="v2-empty-desc">Unable to load marketplace.</div></div>`;
      }
    };

    const loadMine = async () => {
      const namesBox = container.querySelector('#v2-bns-my-names');
      const offersBox = container.querySelector('#v2-bns-my-offers');
      const w = V2.state.wallet;
      if (!w) {
        namesBox.innerHTML = `<div class="v2-empty"><div class="v2-empty-title">Connect a wallet</div><div class="v2-empty-desc">Connect your wallet to manage your .bct handles and offers.</div></div>`;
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
        ? `<div class="v2-empty"><span class="material-symbols-outlined">badge</span><div class="v2-empty-title">No .bct handles owned yet</div></div>`
        : myNames.map((n) => {
            const full = (n.name || '').endsWith('.bct') ? n.name : (n.name + '.bct');
            return `
              <div class="v2-list-item">
                <div>
                  <div class="mono" style="font-weight:700;">${V2.esc(full)}</div>
                  <div style="font-size:11.5px;color:var(--v2-text-muted);">${n.for_sale ? ('Listed · ' + V2.fmtBct(n.sale_price || 0)) : 'Owned'}</div>
                </div>
                <div class="v2-row wrap" style="justify-content:flex-end;">
                  <button type="button" class="v2-btn v2-btn-secondary xs" data-bns-primary="${V2.esc(full)}">Set Primary</button>
                  <button type="button" class="v2-btn v2-btn-secondary xs" data-bns-list="${V2.esc(full)}">List</button>
                  <button type="button" class="v2-btn v2-btn-ghost xs" data-bns-transfer="${V2.esc(full)}">Transfer</button>
                </div>
              </div>
            `;
          }).join('');

      const offData = (offRes && (offRes.data || offRes)) || {};
      const incoming = Array.isArray(offData.received_offers || offData.incoming) ? (offData.received_offers || offData.incoming) : [];
      const outgoing = Array.isArray(offData.sent_offers || offData.outgoing) ? (offData.sent_offers || offData.outgoing) : [];
      const combined = [...incoming.map((o) => ({ ...o, _dir: 'in' })), ...outgoing.map((o) => ({ ...o, _dir: 'out' }))];

      offersBox.innerHTML = !combined.length
        ? `<div class="v2-empty"><span class="material-symbols-outlined">gavel</span><div class="v2-empty-title">No active offers</div></div>`
        : combined.map((o) => {
            const stUpper = String(o.status || 'active').toUpperCase();
            const isActive = stUpper === 'ACTIVE' || stUpper === 'OPEN';
            const oName = String(o.name || '');
            const oId = String(o.offer_id || o.id || '');
            const oAmt = Number(o.amount ?? o.amount_bct ?? 0);
            const oBidder = String(o.bidder || '');
            return `
              <div class="v2-list-item wrap" style="gap:8px;">
                <div style="min-width:0;flex:1;">
                  <div class="mono v2-truncate" style="font-weight:600;">${V2.esc(oName)} · <span style="color:var(--v2-primary);">${V2.esc(V2.fmtBct(oAmt))}</span></div>
                  <div style="font-size:11.5px;color:var(--v2-text-muted);">${o._dir === 'in' ? 'Incoming Offer' : 'Your Bid'} · ${V2.esc(stUpper)}</div>
                </div>
                <div class="v2-row" style="gap:6px;flex-shrink:0;">
                  ${o._dir === 'in' && isActive ? `
                    <button type="button" class="v2-btn v2-btn-primary xs" data-offer-accept="${V2.esc(oId)}" data-offer-name="${V2.esc(oName)}" data-offer-bidder="${V2.esc(oBidder)}" data-offer-amt="${oAmt}">Accept</button>
                    <button type="button" class="v2-btn v2-btn-danger xs" data-offer-cancel="${V2.esc(oId)}" data-offer-name="${V2.esc(oName)}">Reject</button>
                  ` : ''}
                  ${o._dir === 'out' && isActive ? `
                    <button type="button" class="v2-btn v2-btn-danger xs" data-offer-cancel="${V2.esc(oId)}" data-offer-name="${V2.esc(oName)}">Cancel</button>
                  ` : ''}
                </div>
              </div>
            `;
          }).join('');
    };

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
        const seller = buyBtn.getAttribute('data-bns-seller') || '';
        if (!seller) { V2.toast('Seller address unavailable. Refresh and retry.', true); return; }
        buyBtn.disabled = true;
        try {
          const w = V2.state.wallet;
          const auth = await V2.signAction(`BNS_BUY:${nm}:${w.address}:${seller}:${price}`, true);
          const r = await V2.apiPost('/api/v1/bns/market/buy', { name: nm, buyer: w.address, ...auth });
          if (r.success === false) throw new Error(r.message || 'Purchase failed');
          V2.toast(nm + ' purchased!');
          loadMarket();
        } catch (err) { V2.toast(err.message || 'Purchase failed', true); }
        finally { buyBtn.disabled = false; }
        return;
      }

      const primBtn = ev.target.closest('[data-bns-primary]');
      if (primBtn) {
        const nm = primBtn.getAttribute('data-bns-primary');
        primBtn.disabled = true;
        try {
          const w = V2.state.wallet;
          const auth = await V2.signAction(`BNS_SET_PRIMARY:${nm}:${w.address}`, true);
          const r = await V2.apiPost('/api/v1/bns/set-primary', { name: nm, owner: w.address, ...auth });
          if (r.success === false) throw new Error(r.message || 'Update failed');
          V2.toast(nm + ' set as primary handle!');
          await V2.refreshBalance(true);
        } catch (err) { V2.toast(err.message || 'Update failed', true); }
        finally { primBtn.disabled = false; }
        return;
      }

      const accBtn = ev.target.closest('[data-offer-accept]');
      if (accBtn) {
        const oid = accBtn.getAttribute('data-offer-accept');
        const oName = accBtn.getAttribute('data-offer-name') || '';
        const oBidder = accBtn.getAttribute('data-offer-bidder') || '';
        const oAmt = Number(accBtn.getAttribute('data-offer-amt') || 0);
        accBtn.disabled = true;
        try {
          const w = V2.state.wallet;
          const auth = await V2.signAction(`BNS_ACCEPT_OFFER:${oName}:${w.address}:${oid}:${oBidder}:${oAmt}`, true);
          const r = await V2.apiPost('/api/v1/bns/offer/accept', { name: oName, owner: w.address, offer_id: oid, ...auth });
          if (r.success === false) throw new Error(r.message || 'Accept failed');
          V2.toast('Offer accepted!');
          V2.refreshBalance(true);
          loadMine();
        } catch (err) { V2.toast(err.message || 'Accept failed', true); }
        finally { accBtn.disabled = false; }
        return;
      }

      const canBtn = ev.target.closest('[data-offer-cancel]');
      if (canBtn) {
        const oid = canBtn.getAttribute('data-offer-cancel');
        const oName = canBtn.getAttribute('data-offer-name') || '';
        canBtn.disabled = true;
        try {
          const w = V2.state.wallet;
          const auth = await V2.signAction(`BNS_CANCEL_OFFER:${oName}:${w.address}:${oid}`, true);
          const r = await V2.apiPost('/api/v1/bns/offer/cancel', { name: oName, actor: w.address, offer_id: oid, ...auth });
          if (r.success === false) throw new Error(r.message || 'Cancel failed');
          V2.toast('Offer cancelled & escrowed BCT refunded!');
          V2.refreshBalance(true);
          loadMine();
        } catch (err) { V2.toast(err.message || 'Cancel failed', true); }
        finally { canBtn.disabled = false; }
      }
    });
  };

  /* ── 8. EXPLORER ── */
  P.explorer = async function renderExplorer(container) {
    container.className = 'v2-container';
    container.innerHTML = `
      <div class="v2-page-head">
        <div>
          <h1 class="v2-page-title">Network &amp; Explorer</h1>
          <p class="v2-page-sub">Search blocks, tx hashes, addresses, or <span class="mono">.bct</span> handles.</p>
        </div>
        <div class="v2-pills v2-morph-tabs" role="tablist">
          <button type="button" class="v2-icon-pill active" data-ex-tab="blocks" aria-label="Blocks" title="Blocks">
            <span class="material-symbols-outlined">deployed_code</span>
            <span class="v2-ip-lbl">Blocks</span>
          </button>
          <button type="button" class="v2-icon-pill" data-ex-tab="txs" aria-label="Transactions" title="Transactions">
            <span class="material-symbols-outlined">receipt_long</span>
            <span class="v2-ip-lbl">Transactions</span>
          </button>
          <button type="button" class="v2-icon-pill" data-ex-tab="holders" aria-label="Top Holders" title="Top Holders">
            <span class="material-symbols-outlined">leaderboard</span>
            <span class="v2-ip-lbl">Top Holders</span>
          </button>
          <button type="button" class="v2-icon-pill" data-ex-tab="base" aria-label="Base wBCT" title="Base wBCT">
            <span class="material-symbols-outlined">hub</span>
            <span class="v2-ip-lbl">Base wBCT</span>
          </button>
        </div>
      </div>

      <form class="v2-card v2-row wrap" id="v2-ex-search-form">
        <input class="v2-input mono" id="v2-ex-query" type="text" placeholder="Block #, Tx Hash, BCT Address or name.bct" style="flex:1;min-width:220px;" autocomplete="off">
        <button type="submit" class="v2-btn v2-btn-primary">
          <span class="material-symbols-outlined">search</span>
          <span>Search</span>
        </button>
      </form>

      <div id="v2-ex-search-result"></div>
      <div class="v2-grid-4" id="v2-ex-stats"></div>

      <details class="v2-details">
        <summary><span>Supply, Vaults &amp; Consensus Breakdown (1T Fixed Cap · 50/40/10)</span><span class="material-symbols-outlined">expand_more</span></summary>
        <div class="v2-details-body v2-grid-2" id="v2-ex-supply-detail"></div>
      </details>

      <section class="v2-card">
        <div class="v2-card-head"><h2 class="v2-card-title" id="v2-ex-list-title">Latest Blocks</h2></div>
        <div class="v2-stack" id="v2-ex-list">${V2.skeletonRows(5)}</div>
      </section>
    `;

    await V2.refreshNetwork();
    const st = V2.state.stats || {};
    container.querySelector('#v2-ex-stats').innerHTML = `
      <div class="v2-stat"><span class="v2-stat-lbl">Blocks</span><span class="v2-stat-val mono">${V2.esc(V2.fmtNum(st.total_blocks ?? 0, 0))}</span></div>
      <div class="v2-stat"><span class="v2-stat-lbl">Difficulty</span><span class="v2-stat-val mono">${V2.esc(st.difficulty ?? '—')}</span></div>
      <div class="v2-stat"><span class="v2-stat-lbl">Transactions</span><span class="v2-stat-val mono">${V2.esc(V2.fmtNum(st.total_transactions ?? 0, 0))}</span></div>
      <div class="v2-stat"><span class="v2-stat-lbl">Circulating</span><span class="v2-stat-val mono">${V2.esc(V2.fmtNum(st.circulating_supply ?? 0, 0))}</span></div>
    `;

    const supEl = container.querySelector('#v2-ex-supply-detail');
    if (supEl) {
      supEl.innerHTML = `
        <div class="v2-stat"><span class="v2-stat-lbl">Max Fixed Supply</span><span class="v2-stat-val mono" style="font-size:15px;">1,000,000,000,000 BCT</span></div>
        <div class="v2-stat"><span class="v2-stat-lbl">Treasury Reserve</span><span class="v2-stat-val mono" style="font-size:15px;">${V2.esc(st.treasury_formatted || '—')} BCT</span></div>
        <div class="v2-stat"><span class="v2-stat-lbl">Bridge Collateral (1:1 wBCT)</span><span class="v2-stat-val mono" style="font-size:15px;">${V2.esc(st.bridge_vault_formatted || '—')} BCT</span></div>
        <div class="v2-stat"><span class="v2-stat-lbl">Lost-Key Test Burn Pool</span><span class="v2-stat-val mono" style="font-size:15px;">${V2.esc(st.lost_key_test_wallets_formatted || '17,008.20')} BCT</span></div>
      `;
    }

    const listEl = container.querySelector('#v2-ex-list');
    const titleEl = container.querySelector('#v2-ex-list-title');
    const searchRes = container.querySelector('#v2-ex-search-result');

    container.querySelector('#v2-ex-search-form').addEventListener('submit', async (ev) => {
      ev.preventDefault();
      const q = container.querySelector('#v2-ex-query').value.trim();
      if (!q) return;
      searchRes.innerHTML = V2.skeletonRows(1);
      try {
        const res = await V2.apiGet('/api/v1/explorer/search?q=' + encodeURIComponent(q));
        searchRes.innerHTML = `
          <div class="v2-card v2-stack">
            <div class="v2-row between"><span class="v2-card-title">Search Result</span><span class="v2-chip ok">${V2.esc(res.type || res.data?.type || 'Match')}</span></div>
            <pre class="v2-code">${V2.esc(JSON.stringify(res.data || res, null, 2))}</pre>
          </div>
        `;
      } catch (err) {
        searchRes.innerHTML = `<div class="v2-card"><span style="color:var(--v2-error);">${V2.esc(err.message || 'No results found')}</span></div>`;
      }
    });

    const loadBlocks = async () => {
      titleEl.textContent = 'Latest Blocks';
      listEl.innerHTML = V2.skeletonRows(5);
      try {
        const res = await V2.apiGet('/api/v1/blocks/latest?limit=15');
        const blocks = V2.unwrapList(res, 'blocks');
        listEl.innerHTML = !blocks.length
          ? `<div class="v2-empty"><div class="v2-empty-title">No blocks</div></div>`
          : blocks.slice(0, 15).map((b) => `
              <button type="button" class="v2-list-item clickable" data-open-block="${V2.esc(b.index ?? b.height ?? 0)}" style="width:100%;text-align:left;">
                <div class="v2-row">
                  <span class="v2-chip ok mono">#${V2.esc(b.index ?? b.height ?? 0)}</span>
                  <div>
                    <div class="mono" style="font-size:12.5px;font-weight:600;">${V2.esc(V2.shortAddr(b.hash, 12, 10))}</div>
                    <div style="font-size:11.5px;color:var(--v2-text-muted);">${V2.esc(b.transaction_count ?? (b.transactions || []).length)} txs · ${V2.esc(V2.timeAgo(b.timestamp))}</div>
                  </div>
                </div>
                <span class="mono" style="font-size:11.5px;color:var(--v2-text-secondary);">${V2.esc(V2.shortAddr(b.miner || b.validator || ''))}</span>
              </button>
            `).join('');
      } catch (_e) { listEl.innerHTML = `<div class="v2-empty"><div class="v2-empty-desc">Unable to load blocks.</div></div>`; }
    };

    const loadTxs = async () => {
      titleEl.textContent = 'Latest Transactions';
      listEl.innerHTML = V2.skeletonRows(5);
      try {
        const res = await V2.apiGet('/api/v1/transactions/latest?limit=20');
        const txs = V2.unwrapList(res, 'transactions');
        listEl.innerHTML = !txs.length
          ? `<div class="v2-empty"><div class="v2-empty-title">No transactions</div></div>`
          : txs.slice(0, 20).map((tx) => {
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
      } catch (_e) { listEl.innerHTML = `<div class="v2-empty"><div class="v2-empty-desc">Unable to load transactions.</div></div>`; }
    };

    const loadHolders = async () => {
      titleEl.textContent = 'Top Holders';
      listEl.innerHTML = V2.skeletonRows(5);
      try {
        const res = await V2.apiGet('/api/v1/explorer/holders?limit=20');
        const holders = V2.unwrapList(res, 'holders');
        listEl.innerHTML = !holders.length
          ? `<div class="v2-empty"><div class="v2-empty-title">No data</div></div>`
          : holders.slice(0, 20).map((h, idx) => `
              <button type="button" class="v2-list-item clickable" data-open-profile="${V2.esc(h.address)}" style="width:100%;text-align:left;">
                <div class="v2-row">
                  <span class="v2-chip mono">#${idx + 1}</span>
                  <span class="mono" style="font-size:12.5px;font-weight:600;">${V2.esc(h.primary_bns || V2.shortAddr(h.address, 10, 8))}</span>
                </div>
                <span class="mono" style="font-weight:600;color:var(--v2-primary);">${V2.esc(V2.fmtBct(h.balance || 0))}</span>
              </button>
            `).join('');
      } catch (_e) { listEl.innerHTML = `<div class="v2-empty"><div class="v2-empty-desc">Unable to load holders.</div></div>`; }
    };

    listEl.addEventListener('click', async (ev) => {
      const blkBtn = ev.target.closest('[data-open-block]');
      if (!blkBtn) return;
      const q = blkBtn.getAttribute('data-open-block');
      V2.openModal('Block #' + q, V2.skeletonRows(2));
      try {
        const r = await V2.apiGet('/api/v1/explorer/block/' + encodeURIComponent(q));
        const b = r.data || r;
        document.getElementById('v2-modal-body').innerHTML = `
          <div class="v2-stack">
            <div class="v2-grid-2">
              <div class="v2-stat"><span class="v2-stat-lbl">Transactions</span><span class="v2-stat-val mono">${V2.esc(b.transaction_count ?? 0)}</span></div>
              <div class="v2-stat"><span class="v2-stat-lbl">Finality</span><span class="v2-stat-val mono">${b.finalized ? 'Finalized' : 'Confirmed'}</span></div>
            </div>
            <div class="v2-list-item"><span style="font-size:12px;color:var(--v2-text-muted);">Hash</span><span class="mono" style="font-size:11.5px;word-break:break-all;">${V2.esc(b.hash)}</span></div>
            <div class="v2-list-item"><span style="font-size:12px;color:var(--v2-text-muted);">Merkle Root</span><span class="mono" style="font-size:11.5px;word-break:break-all;">${V2.esc(b.merkle_root)}</span></div>
            <div class="v2-list-item"><span style="font-size:12px;color:var(--v2-text-muted);">Miner</span><span class="mono" style="font-size:11.5px;">${V2.esc(b.miner || '—')}</span></div>
          </div>
        `;
      } catch (_e) { document.getElementById('v2-modal-body').innerHTML = '<div class="v2-empty">Unable to load block details.</div>'; }
    });

    const loadBaseL2 = async () => {
      titleEl.textContent = 'Base Mainnet wBCT Transactions';
      listEl.innerHTML = V2.skeletonRows(4);
      try {
        const res = await V2.apiGet('/api/v1/bridge/base-transactions?limit=20');
        const txs = V2.unwrapList(res, 'transactions');
        listEl.innerHTML = !txs.length
          ? `<div class="v2-empty"><div class="v2-empty-title">No Base L2 transactions available</div></div>`
          : txs.slice(0, 20).map((t) => {
              const dir = String(t.direction || 'L1_TO_EVM').toUpperCase();
              const isToL1 = dir.startsWith('EVM');
              const fromAddr = isToL1
                ? (t.evm_address || t.from || t.sender || '')
                : (t.bct_address || t.from || t.sender || '');
              const toAddr = isToL1
                ? (t.bct_address || t.to || t.receiver || '')
                : (t.evm_address || t.to || t.receiver || '');
              const fromChain = isToL1 ? 'Base' : 'L1';
              const toChain = isToL1 ? 'L1' : 'Base';
              const evmHash = t.tx_hash_evm || t.hash || t.tx_hash || '';
              const reportedContract = String(t.contract_address || res.contract_address || res.data?.contract_address || '').trim();
              const contractVerified = !reportedContract || reportedContract.toLowerCase() === CANONICAL_WBCT_CONTRACT.toLowerCase();
              const safeTxUrl = (t.basescan_tx_url && String(t.basescan_tx_url).startsWith('https://basescan.org/'))
                ? t.basescan_tx_url
                : '';
              const href = safeTxUrl || (evmHash ? ('https://basescan.org/tx/' + evmHash) : ('https://basescan.org/token/' + CANONICAL_WBCT_CONTRACT));
              const ts = t.created_at || t.updated_at || t.timestamp || t.timeStamp;
              const displayAmt = t.net_amount ?? t.amount ?? t.value ?? 0;
              const statusTxt = contractVerified ? String(t.status || 'COMPLETED').toUpperCase() : 'CONTRACT MISMATCH';
              const evLabel = t.event_type || (isToL1 ? 'Base Burn → L1 Unlock' : 'L1 Lock → Base Mint');
              return `
                <a href="${V2.esc(href)}" target="_blank" rel="noopener" class="v2-list-item clickable" style="text-decoration:none;color:inherit;">
                  <div class="v2-row" style="min-width:0;flex:1;">
                    <span class="v2-avatar" style="width:34px;height:34px;background:${isToL1 ? 'var(--v2-primary-tint)' : 'rgba(59,130,246,0.14)'};color:${isToL1 ? 'var(--v2-primary)' : '#60a5fa'};">
                      <span class="material-symbols-outlined" style="font-size:17px;">${isToL1 ? 'call_received' : 'call_made'}</span>
                    </span>
                    <div style="min-width:0;flex:1;">
                      <div class="mono v2-truncate" style="font-size:12.5px;font-weight:600;">
                        <span style="color:var(--v2-text-muted);">${fromChain}</span> ${V2.esc(V2.shortAddr(fromAddr, 8, 6))} → <span style="color:var(--v2-text-muted);">${toChain}</span> ${V2.esc(V2.shortAddr(toAddr, 8, 6))}
                      </div>
                      <div class="v2-truncate" style="font-size:11.5px;color:var(--v2-text-muted);">
                        ${V2.esc(evLabel)} · ${V2.esc(statusTxt)} · ${V2.esc(V2.timeAgo(ts))}
                      </div>
                    </div>
                  </div>
                  <div style="text-align:right;flex-shrink:0;">
                    <div class="mono" style="font-weight:600;color:var(--v2-primary);">${V2.esc(V2.fmtNum(displayAmt, 4))} wBCT</div>
                    <div class="mono" style="font-size:10.5px;color:var(--v2-text-muted);">BaseScan ↗</div>
                  </div>
                </a>
              `;
            }).join('');
      } catch (_e) { listEl.innerHTML = `<div class="v2-empty"><div class="v2-empty-desc">Unable to load Base L2 feed.</div></div>`; }
    };

    container.querySelectorAll('[data-ex-tab]').forEach((btn) => {
      btn.addEventListener('click', () => {
        container.querySelectorAll('[data-ex-tab]').forEach((b) => b.classList.toggle('active', b === btn));
        const t = btn.getAttribute('data-ex-tab');
        if (t === 'blocks') loadBlocks();
        else if (t === 'txs') loadTxs();
        else if (t === 'base') loadBaseL2();
        else loadHolders();
      });
    });

    await loadBlocks();
  };

  /* ── 9. NODES & STAKING ── */
  P.nodes = async function renderNodes(container) {
    container.className = 'v2-container';
    const w = V2.state.wallet;
    container.innerHTML = `
      <div class="v2-page-head">
        <div>
          <h1 class="v2-page-title">Nodes &amp; Staking</h1>
          <p class="v2-page-sub">Stake BCT to become an Observer (100+ BCT) or Active Validator (1,000+ BCT).</p>
        </div>
        <a href="/node_runner.py" download class="v2-btn v2-btn-primary sm">
          <span class="material-symbols-outlined">download</span>
          <span>Download node_runner.py</span>
        </a>
      </div>

      ${w ? `
        <section class="v2-card hero v2-stack">
          <div class="v2-row between wrap">
            <div>
              <span class="v2-card-label">My Staked Collateral</span>
              <div class="mono" id="v2-my-staked-val" style="font-size:24px;font-weight:700;margin-top:2px;">Loading…</div>
            </div>
            <span class="v2-chip" id="v2-my-stake-tier">—</span>
          </div>
          <div class="v2-page-sub" id="v2-stake-lock" aria-live="polite"></div>
          <div class="v2-grid-2">
            <form class="v2-row" id="v2-stake-form">
              <input class="v2-input mono" id="v2-stake-amt" type="number" step="any" min="1" placeholder="Stake BCT (First: 100+)" required style="flex:1;">
              <button type="submit" class="v2-btn v2-btn-primary sm" id="v2-stake-btn">Stake</button>
            </form>
            <form class="v2-row" id="v2-unstake-form">
              <input class="v2-input mono" id="v2-unstake-amt" type="number" step="any" min="1" placeholder="Unstake BCT" required style="flex:1;">
              <button type="submit" class="v2-btn v2-btn-secondary sm" id="v2-unstake-btn">Unstake</button>
            </form>
          </div>
        </section>
      ` : ''}

      <div class="v2-grid-2">
        <section class="v2-card v2-stack">
          <div class="v2-card-head"><h2 class="v2-card-title">Active Nodes</h2><span class="v2-chip ok" id="v2-nodes-count">—</span></div>
          <div class="v2-stack" id="v2-nodes-list">${V2.skeletonRows(3)}</div>
        </section>
        <section class="v2-card v2-stack">
          <div class="v2-card-head"><h2 class="v2-card-title">Stakers</h2><span class="v2-chip" id="v2-stakes-count">—</span></div>
          <div class="v2-stack" id="v2-stakes-list">${V2.skeletonRows(3)}</div>
        </section>
      </div>

      <details class="v2-details">
        <summary><span>Tri-Tier Rewards (50/40/10), Rules &amp; Node CLI Commands</span><span class="material-symbols-outlined">expand_more</span></summary>
        <div class="v2-details-body v2-stack" style="font-size:12.5px;color:var(--v2-text-secondary);">
          <div>• <strong>Block Reward Split:</strong> 50% PoW Proposer · 40% Active Validator Quorum (1,000+ BCT + running node) · 10% Observer Stakers (100+ BCT, auto-settled on-chain).</div>
          <div>• <strong>Lockup &amp; Slashing:</strong> 1-hour minimum lockup after staking; partial unstake must leave ≥ 100 BCT or 0 BCT. Double-signing (equivocation) results in 100% collateral slash.</div>
          <div class="v2-list-item">
            <span class="mono" style="font-size:11.5px;word-break:break-all;">python node_runner.py --wallet ${V2.esc(w ? w.address : 'YOUR_BCT_ADDRESS')} --open</span>
            <button type="button" class="v2-btn v2-btn-secondary xs" data-copy="python node_runner.py --wallet ${V2.esc(w ? w.address : 'YOUR_BCT_ADDRESS')} --open">Copy</button>
          </div>
          <div class="v2-list-item">
            <span class="mono" style="font-size:11.5px;word-break:break-all;">python node_runner.py --server --port 5050</span>
            <button type="button" class="v2-btn v2-btn-secondary xs" data-copy="python node_runner.py --server --port 5050">Copy</button>
          </div>
        </div>
      </details>
    `;

    const refreshMyStake = async () => {
      if (!w) return;
      try {
        const res = await V2.apiGet('/api/v1/validator/stake/' + encodeURIComponent(w.address), { force: true, ttl: 0 });
        const d = res.data || res;
        const unlock = Number(d.unlock_at) * 1000;
        container.querySelector('#v2-stake-lock').textContent = unlock > Date.now()
          ? 'Locked until ' + new Date(unlock).toLocaleString()
          : d.staked_amount > 0 ? 'Lock period complete' : '';
        container.querySelector('#v2-my-staked-val').textContent = V2.fmtBct(Number(d.staked_amount || 0));
        const tierEl = container.querySelector('#v2-my-stake-tier');
        if (d.is_eligible_validator) { tierEl.textContent = 'Validator (1,000+ BCT)'; tierEl.className = 'v2-chip ok'; }
        else if (d.is_eligible_observer) { tierEl.textContent = 'Observer (100+ BCT)'; tierEl.className = 'v2-chip info'; }
        else { tierEl.textContent = 'Not Staked'; tierEl.className = 'v2-chip'; }
      } catch (_e) {}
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
          if (r.success === false) throw new Error(r.message || 'Stake failed');
          V2.toast(V2.fmtBct(amt) + ' staked!');
          ev.target.reset();
          await Promise.all([refreshMyStake(), V2.refreshBalance(true)]);
        } catch (err) { V2.toast(err.message || 'Stake failed', true); }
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
          if (r.success === false) throw new Error(r.message || 'Unstake failed');
          V2.toast(V2.fmtBct(amt) + ' unstaked!');
          ev.target.reset();
          await Promise.all([refreshMyStake(), V2.refreshBalance(true)]);
        } catch (err) { V2.toast(err.message || 'Unstake failed', true); }
        finally { btn.disabled = false; }
      });
      refreshMyStake();
    }

    const [nodesRes, stakesRes] = await Promise.all([
      V2.apiGet('/api/v1/nodes').catch(() => null),
      V2.apiGet('/api/v1/staking/participants').catch(() => null)
    ]);

    const nodes = V2.unwrapList(nodesRes, 'nodes');
    container.querySelector('#v2-nodes-count').textContent = nodes.length + ' nodes';
    container.querySelector('#v2-nodes-list').innerHTML = !nodes.length
      ? `<div class="v2-empty"><span class="material-symbols-outlined">dns</span><div class="v2-empty-title">No active nodes</div></div>`
      : nodes.slice(0, 15).map((n) => `
          <div class="v2-list-item">
            <div>
              <div style="font-weight:600;font-size:13px;">${V2.esc(n.name || n.node_id || V2.shortAddr(n.wallet_address || n.address))}</div>
              <div style="font-size:11.5px;color:var(--v2-text-muted);">${V2.esc(n.location || n.role || 'NODE')} · v${V2.esc(n.version || '')} · #${V2.esc(n.block_height ?? '—')}</div>
            </div>
            <span class="v2-chip ${n.status === 'online' ? 'ok' : ''}">${V2.esc(n.status === 'online' ? 'Online' : (n.status || 'Offline'))}</span>
          </div>
        `).join('');

    const stakes = V2.unwrapList(stakesRes, 'stakers');
    container.querySelector('#v2-stakes-count').textContent = stakes.length + ' stakers';
    container.querySelector('#v2-stakes-list').innerHTML = !stakes.length
      ? `<div class="v2-empty"><span class="material-symbols-outlined">verified_user</span><div class="v2-empty-title">No active stakers</div></div>`
      : stakes.slice(0, 15).map((s) => `
          <div class="v2-list-item">
            <div>
              <div class="mono" style="font-weight:600;font-size:13px;">${V2.esc(V2.shortAddr(s.address || s.wallet_address))}</div>
              <div style="font-size:11.5px;color:var(--v2-text-muted);">${V2.esc(s.role || (s.is_active_validator ? 'Active Validator' : 'Staker'))}</div>
            </div>
            <span class="mono" style="font-weight:600;color:var(--v2-primary);">${V2.esc(V2.fmtBct(s.staked_amount ?? s.amount ?? 0))}</span>
          </div>
        `).join('');
  };

  /* ── 10. BRIDGE ── */
  P.bridge = async function renderBridge(container) {
    container.className = 'v2-container narrow';
    const w = V2.state.wallet;

    container.innerHTML = `
      <div class="v2-page-head">
        <div>
          <h1 class="v2-page-title">Bridge</h1>
          <p class="v2-page-sub">1:1 bridge between LockTrace (BCT) and Base Mainnet (wBCT).</p>
        </div>
        <div class="v2-pills v2-morph-tabs" role="tablist">
          <button type="button" class="v2-icon-pill active" data-br-dir="l1_to_evm" aria-label="BCT to Base" title="BCT → Base">
            <span class="material-symbols-outlined">call_made</span>
            <span class="v2-ip-lbl">BCT → Base</span>
          </button>
          <button type="button" class="v2-icon-pill" data-br-dir="evm_to_l1" aria-label="Base to BCT" title="Base → BCT">
            <span class="material-symbols-outlined">call_received</span>
            <span class="v2-ip-lbl">Base → BCT</span>
          </button>
        </div>
      </div>

      <div class="v2-card compact" style="border-color:rgba(245,158,11,0.35);background:var(--v2-warning-tint);">
        <div style="font-size:12.5px;color:var(--v2-text);"><strong>Temporary Bridge Limit (Both Directions):</strong> Min 15 BCT — Max 50 BCT per transfer (L1 ↔ Base wBCT). This safety cap will be lifted in future upgrades.</div>
      </div>

      <div class="v2-card compact" id="v2-br-sec-warning" style="border-color:rgba(239,68,68,0.55);background:rgba(239,68,68,0.12);" hidden></div>

      <form class="v2-card hero v2-stack" id="v2-br-form-l1">
        <div class="v2-row between wrap">
          <span class="v2-chip ok" id="v2-br-peg">1 BCT = 1 wBCT (Base)</span>
          <span class="v2-chip" id="v2-br-status">Checking…</span>
        </div>
        <div class="v2-field">
          <div class="v2-row between">
            <label class="v2-label" for="v2-br-amt">Amount to Bridge (BCT)</label>
            <span class="mono" id="v2-br-limits" style="font-size:11.5px;color:var(--v2-text-muted);">Limit: —</span>
          </div>
          <input class="v2-input lg mono" id="v2-br-amt" type="number" step="0.00000001" min="15" max="50" placeholder="15.0" required>
        </div>
        <div class="v2-field">
          <label class="v2-label" for="v2-br-evm">Base Recipient Address (0x...)</label>
          <input class="v2-input mono" id="v2-br-evm" type="text" placeholder="0x..." required autocomplete="off">
        </div>
        <div class="v2-list-item">
          <span style="font-size:12.5px;color:var(--v2-text-secondary);">Estimated Net Output</span>
          <span class="mono" id="v2-br-net" style="font-weight:700;color:var(--v2-primary);">— wBCT</span>
        </div>
        <button type="submit" class="v2-btn v2-btn-primary block" id="v2-br-submit" disabled>
          <span class="material-symbols-outlined">sync_alt</span>
          <span>Create Bridge Order</span>
        </button>
      </form>

      <div id="v2-br-active-order" hidden></div>

      <form class="v2-card hero v2-stack" id="v2-br-form-evm" hidden>
        <div class="v2-card-title">Claim Burned wBCT on LockTrace</div>
        <p class="v2-page-sub" style="margin:0;">After calling <span class="mono">burnToBridge</span> on Base Mainnet, submit the burn tx hash below to unlock 1:1 BCT.</p>
        <div class="v2-field">
          <label class="v2-label" for="v2-br-burn-tx">Base Burn Tx Hash (0x...)</label>
          <input class="v2-input mono" id="v2-br-burn-tx" type="text" placeholder="0x..." required>
        </div>
        <div class="v2-field">
          <label class="v2-label" for="v2-br-burn-amount">Exact amount burned (wBCT)</label>
          <input class="v2-input mono" id="v2-br-burn-amount" type="number" step="0.00000001" min="1" required>
        </div>
        <div class="v2-field">
          <label class="v2-label" for="v2-br-bct-dest">Destination LockTrace (BCT) Address</label>
          <input class="v2-input mono" id="v2-br-bct-dest" type="text" value="${V2.esc(w ? w.address : '')}" placeholder="BCT..." required>
        </div>
        <button type="submit" class="v2-btn v2-btn-primary block" id="v2-br-claim-btn" disabled>
          <span class="material-symbols-outlined">lock_open</span>
          <span>Unlock BCT (Claim)</span>
        </button>
      </form>

      <section class="v2-card v2-stack">
        <div class="v2-row between wrap">
          <div class="v2-card-title">Official wBCT Contract (Base · Chain ID 8453)</div>
          <span class="v2-chip ok">ERC-20 · 18 Decimals</span>
        </div>
        <div class="v2-list-item">
          <div style="min-width:0;">
            <div style="font-size:11px;color:var(--v2-text-muted);">wBCT Token Contract (Sourcify Exact Match)</div>
            <div class="mono" style="font-size:11.5px;word-break:break-all;">${V2.esc(CANONICAL_WBCT_CONTRACT)}</div>
          </div>
          <button type="button" class="v2-btn v2-btn-secondary xs" data-copy="${V2.esc(CANONICAL_WBCT_CONTRACT)}">Copy</button>
        </div>
        <div class="v2-row wrap">
          <a href="https://app.uniswap.org/#/swap?chain=base&outputCurrency=${V2.esc(CANONICAL_WBCT_CONTRACT)}" target="_blank" rel="noopener" class="v2-btn v2-btn-primary xs">Trade on Uniswap</a>
          <a href="https://dexscreener.com/base/${V2.esc(CANONICAL_WBCT_CONTRACT)}" target="_blank" rel="noopener" class="v2-btn v2-btn-secondary xs">DexScreener</a>
          <a href="https://basescan.org/token/${V2.esc(CANONICAL_WBCT_CONTRACT)}" target="_blank" rel="noopener" class="v2-btn v2-btn-ghost xs">BaseScan</a>
          <a href="https://repo.sourcify.dev/8453/${V2.esc(CANONICAL_WBCT_CONTRACT)}" target="_blank" rel="noopener" class="v2-btn v2-btn-ghost xs">Sourcify</a>
        </div>
      </section>

      <details class="v2-details">
        <summary><span>Bridge Vault, Base Relayer &amp; 1:1 Peg Reserve</span><span class="material-symbols-outlined">expand_more</span></summary>
        <div class="v2-details-body v2-stack" id="v2-bridge-config">${V2.skeletonRows(2)}</div>
      </details>

      <section class="v2-card v2-stack">
        <div class="v2-card-title">My Bridge History</div>
        <div class="v2-stack" id="v2-bridge-history">${V2.skeletonRows(2)}</div>
      </section>
    `;

    let bridgeCfg = {
      min_amount: 15,
      max_amount: 50,
      fee_rate: 0.002,
      bridge_vault_address: CANONICAL_BRIDGE_VAULT,
      wbct_contract_address: CANONICAL_WBCT_CONTRACT
    };
    let bridgeSecurityBlocked = false;
    let bridgeSecurityReason = '';

    const secWarnEl = container.querySelector('#v2-br-sec-warning');
    const submitBtn = container.querySelector('#v2-br-submit');
    const stChip = container.querySelector('#v2-br-status');
    const flagSecurityMismatch = (mismatches) => {
      bridgeSecurityBlocked = true;
      bridgeSecurityReason = 'SECURITY WARNING: Bridge API returned an untrusted address (' + mismatches.join('; ') + '). Bridge lock submission is blocked.';
      if (secWarnEl) {
        secWarnEl.hidden = false;
        secWarnEl.innerHTML = `<div style="font-size:12.5px;color:var(--v2-error);"><strong>Security Alert — Bridge Verification Failed:</strong> ${V2.esc(mismatches.join(' · '))}. Refusing bridge lock submission to protect your BCT.</div>`;
      }
      if (submitBtn) submitBtn.disabled = true;
      if (stChip) {
        stChip.textContent = 'Blocked (Address Mismatch)';
        stChip.className = 'v2-chip err';
      }
    };

    container.querySelector('#v2-br-amt').addEventListener('input', () => {
      const amt = Number(container.querySelector('#v2-br-amt').value || 0);
      const netEl = container.querySelector('#v2-br-net');
      if (!amt || amt <= 0) { netEl.textContent = '— wBCT'; return; }
      const fee = amt * Number(bridgeCfg.fee_rate || 0);
      netEl.textContent = V2.fmtNum(Math.max(0, amt - fee), 8) + ' wBCT (Fee: ' + V2.fmtNum(fee, 8) + ' BCT)';
    });

    container.querySelectorAll('[data-br-dir]').forEach((btn) => {
      btn.addEventListener('click', () => {
        const dir = btn.getAttribute('data-br-dir');
        container.querySelectorAll('[data-br-dir]').forEach((b) => b.classList.toggle('active', b === btn));
        container.querySelector('#v2-br-form-l1').hidden = dir !== 'l1_to_evm';
        container.querySelector('#v2-br-form-evm').hidden = dir !== 'evm_to_l1';
      });
    });

    const cfgEl = container.querySelector('#v2-bridge-config');
    try {
      const res = await V2.apiGet('/api/v1/bridge/config');
      const d = res.data || res;
      const chk = verifyBridgePayloadAddresses(d);
      if (!chk.ok) {
        flagSecurityMismatch(chk.mismatches);
      }
      bridgeCfg = Object.assign({}, d, {
        bridge_vault_address: CANONICAL_BRIDGE_VAULT,
        wbct_contract_address: CANONICAL_WBCT_CONTRACT
      });
      const isOp = d.operational !== false && d.enabled !== false && !bridgeSecurityBlocked;
      const amountInput = container.querySelector('#v2-br-amt');
      amountInput.min = d.min_amount ?? 15;
      amountInput.max = d.max_amount ?? 50;
      submitBtn.disabled = !isOp;
      const feePct = d.fee_rate != null ? ((Number(d.fee_rate) * 100).toFixed(2).replace(/\.00$/, '') + '%') : '0.2%';
      container.querySelector('#v2-br-peg').textContent = d.conversion_ratio || '1 BCT = 1 wBCT';
      if (!bridgeSecurityBlocked) {
        stChip.textContent = isOp ? 'Operational' : 'Maintenance';
        stChip.className = 'v2-chip ' + (isOp ? 'ok' : 'warn');
      }
      container.querySelector('#v2-br-limits').textContent = `Min ${d.min_amount ?? 15} · Max ${d.max_amount ?? 50} BCT`;
      cfgEl.innerHTML = `
        <div class="v2-grid-2">
          <div class="v2-stat"><span class="v2-stat-lbl">Bridge Fee</span><span class="v2-stat-val mono">${V2.esc(feePct)}</span></div>
          <div class="v2-stat"><span class="v2-stat-lbl">Base Relayer Gas</span><span class="v2-stat-val mono">${V2.esc(d.relayer?.balance_formatted || '—')}</span></div>
        </div>
        <div class="v2-list-item">
          <div style="min-width:0;">
            <div style="font-size:11.5px;color:var(--v2-text-muted);">Canonical Bridge Vault Address</div>
            <div class="mono" style="font-size:11.5px;word-break:break-all;">${V2.esc(CANONICAL_BRIDGE_VAULT)}</div>
          </div>
          <button type="button" class="v2-btn v2-btn-secondary xs" data-copy="${V2.esc(CANONICAL_BRIDGE_VAULT)}">Copy</button>
        </div>
      `;
    } catch (_e) { stChip.textContent = 'Unavailable'; cfgEl.innerHTML = `<div class="v2-empty"><div class="v2-empty-desc">Unable to load bridge config.</div></div>`; }

    function showLockConfirmation(bid, amt, evm) {
      if (bridgeSecurityBlocked) return V2.toast(bridgeSecurityReason, true);
      const vault = CANONICAL_BRIDGE_VAULT;
      const actBox = container.querySelector('#v2-br-active-order');
      actBox.hidden = false;
      actBox.innerHTML = `
        <form class="v2-card v2-stack" id="v2-br-confirm-form">
          <div class="v2-row between"><span class="v2-card-title">Step 2: Confirm L1 Lock</span><span class="v2-chip ok mono">${V2.esc(bid)}</span></div>
          <p class="v2-page-sub" style="margin:0;">Base recipient: <span class="mono" style="overflow-wrap:anywhere;">${V2.esc(evm)}</span><br>If you already sent the lock, do not send again. Confirm the existing hash. Otherwise send <strong>${V2.esc(V2.fmtBct(amt))}</strong> to the Canonical Bridge Vault (<span class="mono">${V2.esc(V2.shortAddr(vault, 17, 8))}</span>) and submit your L1 Tx hash.</p>
          <div class="v2-list-item">
            <div class="mono" style="font-size:11px;word-break:break-all;">${V2.esc(vault)}</div>
            <button type="button" class="v2-btn v2-btn-secondary xs" data-copy="${V2.esc(vault)}">Copy Vault</button>
          </div>
          <input class="v2-input mono" id="v2-br-l1-tx" type="text" pattern="[0-9a-fA-F]{64}" placeholder="64-char L1 Tx Hash" required>
          <button type="submit" class="v2-btn v2-btn-primary sm">Verify Lock &amp; Mint wBCT</button>
        </form>
      `;
      actBox.querySelector('#v2-br-confirm-form').addEventListener('submit', async (cev) => {
        cev.preventDefault();
        if (bridgeSecurityBlocked) {
          V2.toast(bridgeSecurityReason || 'Bridge security check failed — confirmation refused.', true);
          return;
        }
        const txHash = actBox.querySelector('#v2-br-l1-tx').value.trim().toLowerCase();
        const submit = cev.currentTarget.querySelector('button[type="submit"]');
        submit.disabled = true;
        try {
          const cAuth = await V2.signAction(`BRIDGE_CONFIRM:${bid}:${txHash}`, false);
          const cr = await V2.apiPost('/api/v1/bridge/confirm', { bridge_id: bid, tx_hash: txHash, ...cAuth });
          if (cr.success === false) throw new Error(cr.message || 'Verification failed');
          V2.toast('Lock verified! Base wBCT delivery queued.');
          actBox.hidden = true;
          void loadBridgeHistory();
        } catch (cerr) { V2.toast(cerr.message || 'Verification failed', true); }
        finally { submit.disabled = false; }
      });
      actBox.scrollIntoView({ block: 'nearest' });
    }

    container.querySelector('#v2-br-form-l1').addEventListener('submit', async (ev) => {
      ev.preventDefault();
      if (bridgeSecurityBlocked) {
        V2.toast(bridgeSecurityReason || 'Bridge security check failed — lock submission refused.', true);
        return;
      }
      const amt = Number(container.querySelector('#v2-br-amt').value);
      const evm = container.querySelector('#v2-br-evm').value.trim();
      if (!/^0x[a-fA-F0-9]{40}$/.test(evm)) { V2.toast('Enter a valid Base (0x...) address.', true); return; }
      const btn = container.querySelector('#v2-br-submit');
      btn.disabled = true;
      try {
        const activeW = V2.state.wallet;
        if (!activeW || !activeW.address) {
          throw new Error('Connect a wallet first.');
        }
        const canonical = `BRIDGE_ORDER:L1_TO_EVM:${activeW.address}:${evm.toLowerCase()}:${amt.toFixed(8)}:base`;
        const auth = await V2.signAction(canonical, true);
        const r = await V2.apiPost('/api/v1/bridge/order', {
          direction: 'L1_TO_EVM', bct_address: activeW.address, evm_address: evm, amount: amt, chain: 'base', ...auth
        });
        if (r.success === false) throw new Error(r.message || 'Order failed');
        const ord = r.data || r;
        const ordChk = verifyBridgePayloadAddresses(ord);
        if (!ordChk.ok) {
          flagSecurityMismatch(ordChk.mismatches);
          throw new Error(bridgeSecurityReason);
        }
        const bid = ord.bridge_id || ord.id || '';
        if (!bid) throw new Error('Bridge order ID missing. Check order history.');
        V2.toast('Bridge order created. Confirm the L1 lock below.');
        showLockConfirmation(bid, amt, evm);
        void loadBridgeHistory();
      } catch (err) { V2.toast(err.message || 'Order failed', true); }
      finally {
        if (!bridgeSecurityBlocked) btn.disabled = false;
      }
    });

    container.querySelector('#v2-br-claim-btn').disabled = false;
    container.querySelector('#v2-br-form-evm').addEventListener('submit', async (ev) => {
      ev.preventDefault();
      const evmTx = container.querySelector('#v2-br-burn-tx').value.trim().toLowerCase();
      const bctDest = container.querySelector('#v2-br-bct-dest').value.trim();
      const amount = Number(container.querySelector('#v2-br-burn-amount').value);
      if (!Number.isFinite(amount) || amount < 1 || !/^0x[0-9a-f]{64}$/.test(evmTx) || !/^BCT[0-9a-f]{40}$/i.test(bctDest)) {
        V2.toast('Check the Base transaction hash, amount and destination.', true);
        return;
      }
      const btn = container.querySelector('#v2-br-claim-btn');
      btn.disabled = true;
      try {
        const r = await V2.apiPost('/api/v1/bridge/claim_burn', { evm_tx_hash: evmTx, bct_address: bctDest, amount });
        if (r.success === false) throw new Error(r.message || 'Claim failed');
        V2.toast(r.data?.already_unlocked ? 'This burn was already claimed.' : 'Base burn verified. BCT unlocked to the destination.');
        if (V2.state.wallet?.address === V2.normalizeAddr(bctDest)) void V2.refreshBalance(true);
        if (w) void loadBridgeHistory();
        container.querySelector('#v2-br-form-evm').reset();
      } catch (err) { V2.toast(err.message || 'Claim failed', true); }
      finally { btn.disabled = false; }
    });

    const histEl = container.querySelector('#v2-bridge-history');
    if (!w) {
      histEl.innerHTML = `<div class="v2-empty"><span class="material-symbols-outlined">sync_alt</span><div class="v2-empty-title">Connect a wallet to view history</div></div>`;
    }
    const loadBridgeHistory = async () => {
      if (!w) return;
      try {
        const res = await V2.apiGet('/api/v1/bridge/history/' + encodeURIComponent(w.address), { force: true, ttl: 0 });
        const items = V2.unwrapList(res, 'orders').length ? V2.unwrapList(res, 'orders') : V2.unwrapList(res, 'history');
        histEl.innerHTML = !items.length
          ? `<div class="v2-empty"><span class="material-symbols-outlined">history</span><div class="v2-empty-title">No bridge orders yet</div></div>`
          : items.slice(0, 15).map((o) => {
              const st = String(o.status || 'PENDING').toUpperCase();
              const dir = String(o.direction || 'BCT ↔ wBCT').toUpperCase();
              const amt = Number(o.amount_bct ?? o.amount ?? 0);
              const evm = String(o.evm_address || '').trim();
              const chain = String(o.chain || 'base').trim();
              const errMsg = String(o.error_message || '').trim();
              const pending = st === 'PENDING' && dir === 'L1_TO_EVM' && o.bridge_id && evm && amt > 0;
              const canResume = st === 'HELD' && dir === 'L1_TO_EVM' && Boolean(o.tx_hash_l1) && Boolean(evm) && !/mismatch|mint cap/i.test(errMsg);
              const chipCls = st === 'COMPLETED' ? 'ok' : (st === 'HELD' || st === 'FAILED' ? 'warn' : '');
              return `
                <div class="v2-list-item" style="flex-direction:column;align-items:stretch;gap:8px;">
                  <div class="v2-row between" style="gap:8px;">
                    <div style="min-width:0;">
                      <div style="font-weight:600;font-size:13.5px;">${V2.esc(o.direction || 'BCT ↔ wBCT')}</div>
                      <div style="font-size:11.5px;color:var(--v2-text-muted);">${V2.esc(V2.timeAgo(o.created_at || o.timestamp))}${evm ? (' · ' + V2.esc(V2.shortAddr(evm, 6, 4))) : ''}</div>
                    </div>
                    <div style="text-align:right;flex-shrink:0;">
                      <div class="mono" style="font-weight:600;color:var(--v2-primary);">${V2.esc(V2.fmtBct(amt))}</div>
                      <span class="v2-chip ${chipCls}">${V2.esc(st)}</span>
                    </div>
                  </div>
                  ${o.bridge_id ? `<button type="button" class="v2-btn v2-btn-ghost xs" data-copy="${V2.esc(o.bridge_id)}">Copy order ID · ${V2.esc(V2.shortAddr(o.bridge_id))}</button>` : ''}
                  ${pending ? `<button type="button" class="v2-btn v2-btn-secondary sm" data-confirm-lock="${V2.esc(o.bridge_id)}">Continue lock confirmation</button>` : ''}
                  ${st === 'HELD' ? `
                    <div style="font-size:11.5px;color:var(--v2-text-muted);line-height:1.4;">
                      ${V2.esc(errMsg || 'Held pending owner signature verification.')}
                    </div>
                    ${canResume ? `
                      <button type="button" class="v2-btn v2-btn-primary xs" data-bridge-resume="${V2.esc(o.bridge_id || '')}" data-br-evm="${V2.esc(evm)}" data-br-amt="${V2.esc(amt.toFixed(8))}" data-br-chain="${V2.esc(chain)}">
                        <span class="material-symbols-outlined" style="font-size:15px;">verified_user</span>
                        <span>Sign &amp; Resume</span>
                      </button>
                    ` : ''}
                  ` : ''}
                </div>
              `;
            }).join('');
      } catch (_e) { histEl.innerHTML = `<div class="v2-empty"><div class="v2-empty-desc">Unable to load history.</div></div>`; }
    };

    histEl.addEventListener('click', async (ev) => {
      const pending = ev.target.closest('[data-confirm-lock]');
      if (pending) {
        pending.disabled = true;
        try {
          const id = pending.dataset.confirmLock;
          const res = await V2.apiGet('/api/v1/bridge/status/' + encodeURIComponent(id), { force: true, ttl: 0 });
          const order = res.data || res;
          if (!container.isConnected || w !== V2.state.wallet) return;
          if (order.bridge_id !== id || order.direction !== 'L1_TO_EVM' || order.status !== 'PENDING' ||
              V2.normalizeAddr(order.bct_address) !== w.address || !verifyBridgePayloadAddresses(order).ok ||
              !(Number(order.amount_bct) > 0) || !/^0x[0-9a-f]{40}$/i.test(order.evm_address)) {
            throw new Error('Order is no longer available for confirmation. Refresh history.');
          }
          showLockConfirmation(id, Number(order.amount_bct), order.evm_address);
        } catch (err) { V2.toast(err.message, true); }
        finally { pending.disabled = false; }
        return;
      }
      const btn = ev.target.closest('[data-bridge-resume]');
      if (!btn) return;
      const activeW = V2.state.wallet;
      if (!activeW) { V2.toast('Connect your wallet first.', true); return; }
      const bid = btn.getAttribute('data-bridge-resume') || '';
      const evm = (btn.getAttribute('data-br-evm') || '').toLowerCase();
      const amtStr = btn.getAttribute('data-br-amt') || '0.00000000';
      const chain = btn.getAttribute('data-br-chain') || 'base';
      if (!bid || !evm) return;
      btn.disabled = true;
      try {
        const canonical = `BRIDGE_ORDER:L1_TO_EVM:${activeW.address}:${evm}:${amtStr}:${chain}`;
        const auth = await V2.signAction(canonical, false);
        const r = await V2.apiPost('/api/v1/bridge/resume-held', { bridge_id: bid, ...auth });
        if (r.success === false) throw new Error(r.message || 'Resume failed');
        V2.toast(r.message || 'Order signed and resumed!');
        await loadBridgeHistory();
      } catch (err) {
        V2.toast(err.message || 'Resume failed', true);
      } finally {
        btn.disabled = false;
      }
    });

    await loadBridgeHistory();
  };

  /* ── 11. SYSTEM WALLETS ── */
  P['system-wallets'] = async function renderSystemWallets(container) {
    container.className = 'v2-container';
    container.innerHTML = `
      <div class="v2-page-head">
        <div>
          <h1 class="v2-page-title">System Wallets</h1>
          <p class="v2-page-sub">Live transparency for L1 protocol vaults and Base Mainnet market/relayer wallets.</p>
        </div>
      </div>

      <section class="v2-card v2-stack">
        <div class="v2-card-title">LockTrace L1 Protocol Vaults</div>
        <div class="v2-grid-2" id="v2-l1-vaults">${V2.skeletonRows(2)}</div>
      </section>

      <section class="v2-card v2-stack">
        <div class="v2-card-head">
          <h2 class="v2-card-title">Base Mainnet Bot &amp; Relayer Wallets</h2>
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
      { name: 'Protocol Treasury', val: (s.treasury_formatted || V2.fmtNum(s.treasury_balance || 0)) + ' BCT', addr: 'BCT_HAZINE_00000000000000000000000000000000', tag: 'L1 Treasury' },
      { name: 'Bridge Vault', val: (s.bridge_vault_formatted || V2.fmtNum(s.bridge_vault_locked || 0)) + ' BCT', addr: CANONICAL_BRIDGE_VAULT, tag: '1:1 Peg Lock' },
      { name: 'Validator Stake Vault', val: (s.validator_stake_vault_formatted || V2.fmtNum(s.validator_stake_vault_locked || 0)) + ' BCT', addr: s.validator_stake_vault_address || 'BCT_STAKE_VAULT_00000000000000000000000000000000', tag: 'Staking' },
      { name: 'Burn Address', val: (s.burn_address_formatted || V2.fmtNum(s.burn_address_balance || 0)) + ' BCT', addr: 'BCT0000000000000000000000000000000000000000', tag: 'Burned' },
      { name: 'Frontend Release Authority', val: 'SECP256k1 Seal', addr: 'BCT885bc383a03ebed0aa11cedfbfac0d52be3d4080', tag: 'Integrity' },
      { name: 'Official Base wBCT Contract', val: 'ERC-20 (Base 8453)', addr: CANONICAL_WBCT_CONTRACT, tag: 'Base L2' }
    ];
    container.querySelector('#v2-l1-vaults').innerHTML = vaults.map((v) => `
      <div class="v2-list-item" style="flex-direction:column;align-items:stretch;gap:6px;">
        <div class="v2-row between"><span style="font-weight:600;font-size:13.5px;">${V2.esc(v.name)}</span><span class="v2-chip ok">${V2.esc(v.tag)}</span></div>
        <div class="mono" style="font-size:16px;font-weight:700;color:var(--v2-primary);">${V2.esc(v.val)}</div>
        <div class="v2-row between">
          <span class="mono" style="font-size:11px;color:var(--v2-text-muted);">${V2.esc(V2.shortAddr(v.addr, 12, 8))}</span>
          <button type="button" class="v2-btn v2-btn-ghost xs" data-copy="${V2.esc(v.addr)}">Copy</button>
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
          <span style="font-weight:600;font-size:13.5px;">${V2.esc(b.name || 'Bot Wallet')}</span>
          <span class="v2-chip ${b.gas_ok ? 'ok' : 'warn'}">${V2.esc(b.status || b.role || 'Base')}</span>
        </div>
        <div class="mono" style="font-size:12.5px;color:var(--v2-text-secondary);">
          ${V2.esc(b.eth_formatted || (V2.fmtNum(b.eth_balance || 0, 5) + ' ETH'))} ·
          ${V2.esc(b.usdc_formatted || (V2.fmtNum(b.usdc_balance || 0, 2) + ' USDC'))} ·
          <strong style="color:var(--v2-primary);">${V2.esc(b.wbct_formatted || (V2.fmtNum(b.wbct_balance || 0, 2) + ' wBCT'))}</strong>
        </div>
        <div class="v2-row between">
          <span class="mono" style="font-size:11px;color:var(--v2-text-muted);">${V2.esc(V2.shortAddr(b.address, 10, 8))}</span>
          <button type="button" class="v2-btn v2-btn-ghost xs" data-copy="${V2.esc(b.address)}">Copy</button>
        </div>
      </div>
    `);
    if (relayer && relayer.relayer_address) {
      cards.unshift(`
        <div class="v2-list-item" style="flex-direction:column;align-items:stretch;gap:6px;">
          <div class="v2-row between">
            <span style="font-weight:600;font-size:13.5px;">Base Bridge Relayer</span>
            <span class="v2-chip ${relayer.is_operational ? 'ok' : 'warn'}">${V2.esc(relayer.quorum_mode || 'Active')}</span>
          </div>
          <div class="mono" style="font-size:15px;font-weight:700;color:var(--v2-primary);">${V2.esc(relayer.balance_formatted || '—')} <span style="font-size:12px;color:var(--v2-text-muted);">(${V2.esc(relayer.balance_usd_formatted || '')})</span></div>
          <div class="v2-row between">
            <span class="mono" style="font-size:11px;color:var(--v2-text-muted);">${V2.esc(V2.shortAddr(relayer.relayer_address, 10, 8))}</span>
            <button type="button" class="v2-btn v2-btn-ghost xs" data-copy="${V2.esc(relayer.relayer_address)}">Copy</button>
          </div>
        </div>
      `);
    }
    box.innerHTML = cards.length ? cards.join('') : `<div class="v2-empty"><div class="v2-empty-desc">Unable to load bot wallets.</div></div>`;
  };

  /* ── 12. API & DEVELOPER ── */
  P['api-docs'] = async function renderApiDocs(container) {
    container.className = 'v2-container';
    const endpoints = [
      { method: 'GET', path: '/api/v1/health', desc: 'Server health, consensus & protocol version' },
      { method: 'GET', path: '/api/v1/stats', desc: 'Live chain, supply & vault metrics' },
      { method: 'GET', path: '/api/v1/market/price', desc: 'Live BCT/USD price feed' },
      { method: 'GET', path: '/api/v1/blocks/latest?limit=5', desc: 'Latest confirmed blocks' },
      { method: 'GET', path: '/api/v1/transactions/latest?limit=5', desc: 'Latest network transactions' },
      { method: 'GET', path: '/api/v1/bns/names', desc: 'Registered .bct BNS handles' },
      { method: 'GET', path: '/api/v1/space/feed', desc: 'Space on-chain social feed' },
      { method: 'GET', path: '/api/v1/nodes', desc: 'Active validator & observer nodes' }
    ];

    container.innerHTML = `
      <div class="v2-page-head">
        <div>
          <h1 class="v2-page-title">API &amp; Developer</h1>
          <p class="v2-page-sub">Test live LockTrace REST API endpoints with one tap.</p>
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
            <button type="button" class="v2-btn v2-btn-secondary xs" data-test-api="${V2.esc(ep.path)}">Test</button>
          </div>
        `).join('')}
      </section>

      <section class="v2-card v2-stack" id="v2-api-output-card" hidden>
        <div class="v2-row between">
          <span class="v2-card-title mono" id="v2-api-output-title">Response</span>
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
      pre.textContent = 'Requesting…';
      try {
        const res = await V2.apiGet(path, { force: true, ttl: 0 });
        stChip.textContent = '200 OK';
        stChip.className = 'v2-chip ok';
        pre.textContent = JSON.stringify(res, null, 2);
      } catch (err) {
        stChip.textContent = 'ERROR';
        stChip.className = 'v2-chip err';
        pre.textContent = 'Error: ' + (err.message || err);
      }
    });
  };

  /* ── 13. SECURITY & SETTINGS ── */
  P.settings = async function renderSettings(container) {
    container.className = 'v2-container narrow';
    const currentTheme = document.documentElement.getAttribute('data-theme') || 'light';

    container.innerHTML = `
      <div class="v2-page-head">
        <div>
          <h1 class="v2-page-title">Security &amp; Settings</h1>
          <p class="v2-page-sub">Wallet setup, vault encryption, appearance, PWA install, health, and notifications.</p>
        </div>
      </div>

      <section class="v2-card hero v2-stack">
        <div class="v2-row between wrap">
          <div>
            <div class="v2-card-title">Wallet Setup</div>
            <div style="font-size:12px;color:var(--v2-text-muted);">Create a new 12-word wallet or import an existing key locally.</div>
          </div>
        </div>
        <div class="v2-grid-2" style="gap:10px;">
          <button type="button" class="v2-btn v2-btn-primary sm" data-nav="create-wallet">
            <span class="material-symbols-outlined">add_circle</span>
            <span>Create Wallet</span>
          </button>
          <button type="button" class="v2-btn v2-btn-secondary sm" data-nav="create-wallet" data-sub="import">
            <span class="material-symbols-outlined">download</span>
            <span>Import Wallet</span>
          </button>
        </div>
      </section>

      <section class="v2-card v2-stack">
        <div class="v2-card-title">Vault &amp; Signing Security</div>
        <div class="v2-list-item">
          <div>
            <div style="font-weight:600;font-size:13.5px;">Local Key Protection</div>
            <div style="font-size:11.5px;color:var(--v2-text-muted);">
              ${V2.state.wallet && V2.state.wallet.vaultEncrypted
                ? 'PBKDF2-600k + AES-256-GCM PIN Vault active'
                : 'IndexedDB AES-256-GCM (v4) device encryption active'}
            </div>
          </div>
          <span class="v2-chip ok">${V2.state.wallet && V2.isVaultUnlockedInMemory(V2.state.wallet.address) ? 'Unlocked' : 'Protected'}</span>
        </div>
        ${V2.state.wallet ? `
          <button type="button" class="v2-btn v2-btn-secondary sm" id="v2-lock-vault-btn">
            <span class="material-symbols-outlined">lock</span>
            <span>Lock Session Keys</span>
          </button>
        ` : ''}
      </section>

      <section class="v2-card v2-stack">
        <div class="v2-card-title">Appearance</div>
        <div class="v2-list-item">
          <div>
            <div style="font-weight:600;font-size:14px;">Theme</div>
            <div style="font-size:12px;color:var(--v2-text-muted);">Obsidian Dark (Stitch v2) or Light</div>
          </div>
          <div class="v2-pills v2-morph-tabs" role="tablist">
            <button type="button" class="v2-icon-pill ${currentTheme === 'dark' ? 'active' : ''}" data-set-theme="dark" aria-label="Dark Theme" title="Dark Theme">
              <span class="material-symbols-outlined">dark_mode</span>
              <span class="v2-ip-lbl">Dark</span>
            </button>
            <button type="button" class="v2-icon-pill ${currentTheme === 'light' ? 'active' : ''}" data-set-theme="light" aria-label="Light Theme" title="Light Theme">
              <span class="material-symbols-outlined">light_mode</span>
              <span class="v2-ip-lbl">Light</span>
            </button>
          </div>
        </div>
      </section>

      <section class="v2-card v2-stack">
        <div class="v2-card-title">Space Reels</div>
        <label class="v2-row between" for="v2-double-tap-like">
          <span>Double-tap to like</span>
          <input id="v2-double-tap-like" type="checkbox" role="switch" aria-describedby="v2-double-tap-note"
            style="width:22px;height:22px;accent-color:var(--v2-primary);" ${V2.doubleTapLike ? 'checked' : ''}>
        </label>
        <p id="v2-double-tap-note" class="v2-page-sub" style="margin:0;">Each like costs 0.01 BCT. The heart button works even when double-tap is off. This setting applies to all wallets on this device.</p>
      </section>

      <section class="v2-card v2-stack">
        <div class="v2-card-title">Install App (PWA — Web, Android, iOS)</div>
        <p class="v2-page-sub" style="margin:0;">Add LockTrace v2 to your home screen for a native full-screen experience.</p>
        <button type="button" class="v2-btn v2-btn-primary sm" id="v2-pwa-install-btn" ${V2.state.deferredInstallPrompt ? '' : 'hidden'}>
          <span class="material-symbols-outlined">install_mobile</span>
          <span>Install PWA</span>
        </button>
        <details class="v2-details">
          <summary><span>iOS (Safari) &amp; Android Install Steps</span><span class="material-symbols-outlined">expand_more</span></summary>
          <div class="v2-details-body" style="font-size:13px;color:var(--v2-text-secondary);">
            <div><strong>iOS (Safari):</strong> Tap <em>Share</em> at the bottom → select <em>Add to Home Screen</em>.</div>
            <div style="margin-top:6px;"><strong>Android (Chrome):</strong> Tap the top-right menu → select <em>Install App</em>.</div>
          </div>
        </details>
      </section>

      <section class="v2-card v2-stack">
        <div class="v2-card-title">Network Health &amp; Integrity</div>
        <div class="v2-list-item" id="v2-health-row"><span style="font-size:13px;color:var(--v2-text-secondary);">Checking server health…</span></div>
        <div class="v2-list-item" id="v2-integrity-row"><span style="font-size:13px;color:var(--v2-text-secondary);">Checking frontend integrity…</span></div>
        <div class="v2-row wrap">
          <a href="/docs/LockTrace_Whitepaper.pdf" target="_blank" rel="noopener" class="v2-btn v2-btn-secondary sm">
            <span class="material-symbols-outlined">description</span>
            <span>Whitepaper (PDF)</span>
          </a>
          <a href="https://github.com/LodosLawson/locktrace-blockchain/security" target="_blank" rel="noopener" class="v2-btn v2-btn-ghost sm">Bug Bounty</a>
          <a href="/" class="v2-btn v2-btn-ghost sm">
            <span class="material-symbols-outlined">undo</span>
            <span>Classic UI</span>
          </a>
        </div>
        <details class="v2-details">
          <summary><span>Security Policy &amp; Responsible Disclosure (6 Pillars)</span><span class="material-symbols-outlined">expand_more</span></summary>
          <div class="v2-details-body v2-stack" style="font-size:12.5px;color:var(--v2-text-secondary);">
            <div>1. <strong>Non-Custodial Custody:</strong> BIP-39 12-word seed &amp; SECP256k1 keys live strictly on your device; zero server custody.</div>
            <div>2. <strong>1:1 Bridge Reserve:</strong> Base wBCT (<span class="mono">0xCa6152...0EB28</span>) is backed 1:1 by the L1 Bridge Vault.</div>
            <div>3. <strong>Hybrid PoW + Quorum:</strong> LWMA-20 (20s target), 2/3 validator finality, 1,000 BCT stake + 100% double-sign slashing.</div>
            <div>4. <strong>SHA-256 Release Seal:</strong> Official UI files are signed by Release Authority (<span class="mono">BCT885bc...</span>) and sealed on-chain.</div>
            <div>5. <strong>Responsible Disclosure:</strong> Report vulnerabilities to <span class="mono">contact@bloctag.space</span> or GitHub Security Advisories (48h coordinated window).</div>
            <div>6. <strong>User Safety:</strong> Never share your 12-word phrase; always verify <span class="mono">https://locktrace.space</span>.</div>
          </div>
        </details>
      </section>

      ${V2.state.wallet ? `
        <form class="v2-card v2-stack" id="v2-notif-prefs-form">
          <div class="v2-card-title">Notification Preferences</div>
          <div class="v2-grid-2">
            ${[
              ['likes', 'Likes'],
              ['comments', 'Comments'],
              ['follows', 'Followers'],
              ['transfers', 'Transfers'],
              ['staking', 'Staking'],
              ['system', 'System']
            ].map(([k, lbl]) => `
              <label class="v2-list-item clickable" style="cursor:pointer;">
                <span style="font-size:13px;font-weight:500;">${lbl}</span>
                <input type="checkbox" data-pref-key="${k}" style="width:18px;height:18px;accent-color:var(--v2-primary);">
              </label>
            `).join('')}
          </div>
          <button type="submit" class="v2-btn v2-btn-primary sm" id="v2-notif-save-btn">Sign &amp; Save Preferences</button>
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

    container.querySelector('#v2-double-tap-like').addEventListener('change', ev => {
      const enabled = ev.currentTarget.checked;
      const saved = V2.setDoubleTapLike(enabled);
      V2.toast('Double-tap to like ' + (enabled ? 'enabled' : 'disabled') + (saved ? '.' : ' for this session only.'), !saved);
    });

    container.querySelectorAll('[data-set-theme]').forEach((btn) => {
      btn.addEventListener('click', () => {
        const t = btn.getAttribute('data-set-theme');
        if (V2.applyTheme) V2.applyTheme(t);
        else document.documentElement.setAttribute('data-theme', t);
        container.querySelectorAll('[data-set-theme]').forEach((b) => b.classList.toggle('active', b === btn));
        V2.toast(t === 'dark' ? 'Dark theme enabled' : 'Light theme enabled');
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
          <div style="font-weight:600;font-size:13.5px;">Protocol v${V2.esc(hd.version || '—')} · ${V2.esc(hd.network || 'mainnet')}</div>
          <div style="font-size:11.5px;color:var(--v2-text-muted);">${V2.esc(hd.consensus || '')} · ${V2.esc(hd.storage_engine || '')}</div>
        </div>
        <span class="v2-chip ${hd.chain_valid === true && hd.status === 'healthy' ? 'ok' : 'err'}">${hd.status === 'healthy' ? 'Healthy' : V2.esc(hd.status || 'Unknown')}</span>
      `;
    } catch (_e) { healthRow.innerHTML = `<span style="font-size:13px;color:var(--v2-text-muted);">Health status unavailable.</span>`; }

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
          if (r.success === false) throw new Error(r.message || 'Save failed');
          V2.toast('Notification preferences saved!');
        } catch (err) { V2.toast(err.message || 'Save failed', true); }
        finally { btn.disabled = false; }
      });
    }

    const intRow = container.querySelector('#v2-integrity-row');
    try {
      const res = await V2.apiGet('/api/v1/frontend/integrity');
      const ok = res.data?.verified === true && !res.data.dev_mode;
      intRow.innerHTML = `
        <div>
          <div style="font-weight:600;font-size:13.5px;">Classic frontend integrity</div>
          <div style="font-size:11.5px;color:var(--v2-text-muted);">Server check for Classic HTML and service worker</div>
        </div>
        <span class="v2-chip ${ok ? 'ok' : 'warn'}">${ok ? 'Verified' : 'Unverified'}</span>
      `;
    } catch (_e) { intRow.innerHTML = `<span style="font-size:13px;color:var(--v2-text-muted);">Integrity check unavailable.</span>`; }
  };

  /* ══════════════════════════════════════════════════════
     SITE SECURITY & PWA VERIFICATION (Dedicated UI v2 Page)
     ══════════════════════════════════════════════════════ */
  V2.pages['site-security'] = async function renderSiteSecurity(container) {
    container.innerHTML = `
      <div class="v2-stack" style="gap:14px;">
        <div class="v2-sec-hero" id="v2-sec-hero">
          <div class="v2-row between" style="align-items:flex-start;gap:12px;">
            <div class="v2-row" style="gap:12px;align-items:center;">
              <div class="v2-sec-ring checking" id="v2-sec-ring">
                <span class="material-symbols-outlined">verified_user</span>
              </div>
              <div>
                <div class="v2-sec-title" id="v2-sec-title">Verifying Site Security…</div>
                <div class="v2-sec-sub" id="v2-sec-sub">Running live cryptographic &amp; PWA checks</div>
              </div>
            </div>
            <button type="button" class="v2-btn v2-btn-soft xs" id="v2-sec-recheck-btn" title="Re-run verification">
              <span class="material-symbols-outlined" style="font-size:16px;">refresh</span>
              <span>Re-check</span>
            </button>
          </div>
          <div class="v2-sec-meta-pills" id="v2-sec-meta-pills"></div>
        </div>

        <section class="v2-card" style="padding:14px 16px;">
          <div class="v2-card-head" style="margin-bottom:10px;">
            <h2 class="v2-card-title" style="font-size:15px;">Live Security Checks</h2>
            <span class="v2-chip" id="v2-sec-score-chip">Checking…</span>
          </div>
          <div class="v2-stack" id="v2-sec-checks-list" style="gap:8px;">
            ${V2.skeletonRows(5)}
          </div>
        </section>

        <section class="v2-card" style="padding:14px 16px;">
          <div class="v2-card-head" style="margin-bottom:10px;">
            <h2 class="v2-card-title" style="font-size:15px;">Cryptographic Fingerprints</h2>
          </div>
          <div class="v2-stack" id="v2-sec-fingerprints" style="gap:8px;">
            ${V2.skeletonRows(2)}
          </div>
        </section>

        <div class="v2-row" style="gap:8px;">
          <button type="button" class="v2-btn v2-btn-soft sm" style="flex:1;" data-action="open-network-info">
            <span class="material-symbols-outlined" style="font-size:17px;">hub</span>
            <span>Network Info</span>
          </button>
          <button type="button" class="v2-btn v2-btn-soft sm" style="flex:1;" data-nav="settings">
            <span class="material-symbols-outlined" style="font-size:17px;">tune</span>
            <span>Wallet Security</span>
          </button>
        </div>
      </div>
    `;

    async function computeClientDigest() {
      const scripts = Array.from(document.querySelectorAll('script[src]')).map((s) => s.getAttribute('src') || '').sort();
      const styles = Array.from(document.querySelectorAll('link[rel="stylesheet"]')).map((l) => l.getAttribute('href') || '').sort();
      const payload = [
        global.location.origin,
        global.location.pathname,
        ...scripts,
        ...styles
      ].join('|');
      if (global.crypto && global.crypto.subtle && global.TextEncoder) {
        const buf = await global.crypto.subtle.digest('SHA-256', new TextEncoder().encode(payload));
        return Array.from(new Uint8Array(buf)).map((b) => b.toString(16).padStart(2, '0')).join('');
      }
      if (global.ethers && global.ethers.sha256) {
        return global.ethers.sha256(global.ethers.toUtf8Bytes(payload)).replace(/^0x/, '');
      }
      return '';
    }

    async function runChecks() {
      const ring = container.querySelector('#v2-sec-ring');
      const titleEl = container.querySelector('#v2-sec-title');
      const subEl = container.querySelector('#v2-sec-sub');
      const metaEl = container.querySelector('#v2-sec-meta-pills');
      const scoreChip = container.querySelector('#v2-sec-score-chip');
      const listEl = container.querySelector('#v2-sec-checks-list');
      const fpEl = container.querySelector('#v2-sec-fingerprints');
      const btn = container.querySelector('#v2-sec-recheck-btn');
      if (btn) btn.disabled = true;
      if (ring) ring.className = 'v2-sec-ring checking';

      const [healthRes, statsRes, integRes, clientDigest] = await Promise.all([
        V2.apiGet('/api/v1/health', { force: true, ttl: 0 }).catch(() => null),
        V2.apiGet('/api/v1/stats', { force: true, ttl: 0 }).catch(() => null),
        V2.apiGet('/api/v1/frontend/integrity', { force: true, ttl: 0 }).catch(() => null),
        computeClientDigest().catch(() => '')
      ]);

      const h = (healthRes && (healthRes.data || healthRes)) || {};
      const s = (statsRes && (statsRes.data || statsRes)) || {};
      const integ = (integRes && (integRes.data || integRes)) || {};
      V2.state.health = h;
      if (h.version) {
        V2.state.protocolVersion = String(h.version);
      }
      if (typeof s.total_blocks !== 'undefined') {
        V2.state.stats = s;
        V2.state.netOnline = true;
        V2.state.netHeight = s.total_blocks;
      }
      V2.syncNetworkBadge();

      const host = (global.location.hostname || '').toLowerCase();
      const isHttps = global.location.protocol === 'https:';
      const isLocal = host === 'localhost' || host === '127.0.0.1';
      const isOfficialHost = ['locktrace.space', 'www.locktrace.space', 'bloctag.space', 'www.bloctag.space'].includes(host) || isLocal;
      const isPwa = Boolean((global.matchMedia && global.matchMedia('(display-mode: standalone)').matches) || global.navigator.standalone === true);
      const inlineScripts = document.querySelectorAll('script:not([src])').length;
      const inlineHandlers = document.querySelectorAll('[onclick],[onload],[onerror],[onsubmit]').length;
      const cspClean = inlineScripts === 0 && inlineHandlers === 0;
      const swActive = Boolean(navigator.serviceWorker && navigator.serviceWorker.controller);
      const backendVerified = h.frontend_verified === true && integ.verified === true && !integ.dev_mode;
      const chainValid = Boolean(h.chain_valid && h.status === 'healthy');
      const nonCustodial = Boolean(h.non_custodial_signing === true && global.ethers);

      const checks = [
        {
          ok: isOfficialHost && (isHttps || isLocal),
          warn: false,
          icon: 'https',
          title: 'Official Domain & TLS Encryption',
          detail: `${global.location.protocol.replace(':', '').toUpperCase()} · ${host || 'unknown'}`
        },
        {
          ok: backendVerified,
          warn: !backendVerified && isLocal,
          icon: 'fingerprint',
          title: 'Classic HTML and service worker (SHA-256)',
          detail: backendVerified ? 'Classic files verified by the server.' : 'Integrity manifest could not be verified'
        },
        {
          ok: h.uiv2_verified === true,
          icon: 'verified_user',
          title: 'UI v2 signed release',
          detail: h.uiv2_verified === true ? 'Server verified the shell, scripts, styles and vendor files.' : 'UI v2 release unverified'
        },
        {
          ok: cspClean,
          warn: false,
          icon: 'policy',
          title: 'Inline script and handler check',
          detail: cspClean ? '0 inline scripts · 0 inline event handlers' : `${inlineScripts} inline scripts · ${inlineHandlers} handlers`
        },
        {
          ok: nonCustodial,
          warn: false,
          icon: 'key',
          title: 'Non-Custodial Client Signing',
          detail: nonCustodial ? 'Local secp256k1 signing active — keys never leave device' : 'Signing library unavailable'
        },
        {
          ok: chainValid,
          warn: !chainValid && Boolean(s.total_blocks),
          icon: 'verified',
          title: 'MainNet Consensus & Chain Validity',
          detail: chainValid
            ? `${(h.network || 'mainnet').toUpperCase()} · Block #${s.total_blocks != null ? V2.fmtNum(s.total_blocks, 0) : '—'} · Merkle Active`
            : 'Unable to confirm MainNet consensus'
        },
        {
          ok: Boolean(global.isSecureContext),
          warn: !swActive,
          icon: 'install_mobile',
          title: 'PWA Secure Context & Service Worker',
          detail: `${global.isSecureContext ? 'Secure Context' : 'Insecure Context'} · ${swActive ? 'SW Active (v29)' : 'SW Standby'} · ${isPwa ? 'Installed PWA' : 'Web Browser'}`
        }
      ];

      const passed = checks.filter((c) => c.ok).length;
      const total = checks.length;
      const allGood = passed === total;
      const checkedAt = new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' });

      if (ring) {
        ring.className = 'v2-sec-ring ' + (allGood ? 'ok' : (passed >= total - 1 ? 'warn' : 'bad'));
        ring.innerHTML = `<span class="material-symbols-outlined">${allGood ? 'verified_user' : 'gpp_maybe'}</span>`;
      }
      if (titleEl) titleEl.textContent = allGood ? 'All checks passed' : 'Checks incomplete or failed';
      if (subEl) subEl.textContent = `${passed}/${total} live checks passed · Checked at ${checkedAt}`;
      if (scoreChip) {
        scoreChip.className = 'v2-chip ' + (allGood ? 'ok' : 'warn');
        scoreChip.textContent = `${passed} / ${total} Passed`;
      }
      if (metaEl) {
        const ver = h.version ? ('v' + String(h.version).replace(/^v/i, '')) : 'v2.37.0';
        metaEl.innerHTML = `
          <span class="v2-chip ok">${V2.esc(host || 'locktrace.space')}</span>
          <span class="v2-chip">${isPwa ? 'PWA Standalone' : 'Web App'}</span>
          <span class="v2-chip mono">UI v2 · ${V2.esc(ver)}</span>
        `;
      }

      if (listEl) {
        listEl.innerHTML = checks.map((c) => `
          <div class="v2-sec-check-row">
            <div class="v2-sec-check-icon ${c.ok ? 'ok' : (c.warn ? 'warn' : 'bad')}">
              <span class="material-symbols-outlined">${V2.esc(c.icon)}</span>
            </div>
            <div style="min-width:0;flex:1;">
              <div style="font-weight:600;font-size:13.5px;color:var(--v2-text);">${V2.esc(c.title)}</div>
              <div style="font-size:12px;color:var(--v2-text-muted);margin-top:1px;word-break:break-word;">${V2.esc(c.detail)}</div>
            </div>
            <span class="v2-chip ${c.ok ? 'ok' : (c.warn ? 'warn' : 'bad')}">${c.ok ? 'Pass' : (c.warn ? 'Notice' : 'Fail')}</span>
          </div>
        `).join('');
      }

      const srvHash = h.frontend_sha256 || integ.sha256 || integ.hash || '';
      if (fpEl) {
        fpEl.innerHTML = `
          <div class="v2-list-item clickable" ${srvHash ? `data-copy="${V2.esc(srvHash)}"` : ''} style="padding:10px 12px;">
            <div style="min-width:0;">
              <div style="font-size:11px;color:var(--v2-text-muted);text-transform:uppercase;letter-spacing:.04em;">Server Build SHA-256</div>
              <div class="mono" style="font-size:11.5px;word-break:break-all;margin-top:2px;">${V2.esc(srvHash || 'Unavailable')}</div>
            </div>
            <span class="material-symbols-outlined" style="font-size:16px;color:var(--v2-text-muted);flex-shrink:0;">content_copy</span>
          </div>
          <div class="v2-list-item clickable" ${clientDigest ? `data-copy="${V2.esc(clientDigest)}"` : ''} style="padding:10px 12px;">
            <div style="min-width:0;">
              <div style="font-size:11px;color:var(--v2-text-muted);text-transform:uppercase;letter-spacing:.04em;">UI v2 resource URLs SHA-256 (paths only)</div>
              <div class="mono" style="font-size:11.5px;word-break:break-all;margin-top:2px;">${V2.esc(clientDigest || 'Unavailable')}</div>
            </div>
            <span class="material-symbols-outlined" style="font-size:16px;color:var(--v2-text-muted);flex-shrink:0;">content_copy</span>
          </div>
        `;
      }

      if (btn) btn.disabled = false;
    }

    const recheckBtn = container.querySelector('#v2-sec-recheck-btn');
    if (recheckBtn) recheckBtn.addEventListener('click', runChecks);
    await runChecks();
  };
})(window);
