/* ==========================================================================
   LockTrace UI v2 — Pro Pages (Ultra-Simple Redesign)
   Pages: bns, explorer, nodes, bridge, system-wallets, api-docs, settings
   Goal: Every complex Pro tool distilled into calm, scannable Stitch v2 cards.
   ========================================================================== */

(function (global) {
  'use strict';

  const V2 = global.LTv2;
  const P = (V2.pages = V2.pages || {});

  /* ── 7. BNS (.bct İSİMLER) ── */
  P.bns = async function renderBns(container) {
    container.className = 'v2-container';
    container.innerHTML = `
      <div class="v2-page-head">
        <div>
          <h1 class="v2-page-title">BNS İsimler (.bct)</h1>
          <p class="v2-page-sub">Uzun cüzdan adresleri yerine akılda kalıcı <span class="mono">isim.bct</span> kullanın.</p>
        </div>
      </div>

      <form class="v2-card v2-row wrap" id="v2-bns-search-form">
        <input class="v2-input mono" id="v2-bns-query" type="text" placeholder="Örn: lodos (sonuna .bct otomatik eklenir)" style="flex:1;min-width:200px;" autocomplete="off">
        <button type="submit" class="v2-btn v2-btn-primary">
          <span class="material-symbols-outlined">search</span>
          <span>Sorgula</span>
        </button>
      </form>

      <div id="v2-bns-result"></div>

      <section class="v2-card">
        <div class="v2-card-head">
          <h2 class="v2-card-title">Kayıtlı &amp; Pazar İsimleri</h2>
          <span class="v2-chip" id="v2-bns-count">—</span>
        </div>
        <div class="v2-stack" id="v2-bns-list">
          <div class="v2-empty"><div class="v2-empty-desc">BNS dizini yükleniyor...</div></div>
        </div>
      </section>
    `;

    const resEl = container.querySelector('#v2-bns-result');
    const listEl = container.querySelector('#v2-bns-list');
    const countEl = container.querySelector('#v2-bns-count');

    container.querySelector('#v2-bns-search-form').addEventListener('submit', async (ev) => {
      ev.preventDefault();
      const raw = container.querySelector('#v2-bns-query').value.trim().toLowerCase().replace(/\.bct$/, '');
      if (!raw) return;
      resEl.innerHTML = `<div class="v2-card"><span style="color:var(--v2-text-muted);">Sorgulanıyor...</span></div>`;
      try {
        const res = await V2.apiGet('/api/v1/bns/check/' + encodeURIComponent(raw));
        const d = res.data || res;
        const available = Boolean(d.available);
        resEl.innerHTML = `
          <div class="v2-card v2-row between wrap">
            <div>
              <div class="mono" style="font-size:18px;font-weight:700;">${V2.esc(raw)}.bct</div>
              <div style="font-size:13px;color:var(--v2-text-secondary);margin-top:4px;">
                ${available
                  ? 'Bu isim müsait! Ücret: ' + V2.esc(V2.fmtBct(d.fee ?? d.price ?? 0))
                  : 'Kayıtlı sahip: ' + V2.esc(V2.shortAddr(d.owner || d.address))}
              </div>
            </div>
            <span class="v2-chip ${available ? 'ok' : 'warn'}">${available ? 'Müsait' : 'Kayıtlı'}</span>
          </div>
        `;
      } catch (err) {
        resEl.innerHTML = `<div class="v2-card"><span style="color:var(--v2-error);">${V2.esc(err.message || 'Sorgu başarısız')}</span></div>`;
      }
    });

    try {
      const res = await V2.apiGet('/api/v1/bns/names');
      const names = V2.unwrapList(res, 'names');
      countEl.textContent = names.length + ' isim';
      if (!names.length) {
        listEl.innerHTML = `<div class="v2-empty"><span class="material-symbols-outlined">alternate_email</span><div class="v2-empty-title">Henüz kayıtlı BNS ismi yok</div></div>`;
      } else {
        listEl.innerHTML = names.slice(0, 25).map((item) => {
          const nm = item.name || item.domain || '';
          const forSale = item.for_sale || item.sale_price;
          return `
            <div class="v2-list-item">
              <div>
                <div class="mono" style="font-weight:600;font-size:14px;">${V2.esc(nm.endsWith('.bct') ? nm : nm + '.bct')}</div>
                <div class="mono" style="font-size:12px;color:var(--v2-text-muted);">Sahip: ${V2.esc(V2.shortAddr(item.owner))}</div>
              </div>
              ${forSale
                ? `<span class="v2-chip ok">${V2.esc(V2.fmtBct(item.sale_price || item.price || 0))}</span>`
                : `<span class="v2-chip">Aktif</span>`}
            </div>
          `;
        }).join('');
      }
    } catch (_e) {
      listEl.innerHTML = `<div class="v2-empty"><div class="v2-empty-desc">BNS listesi alınamadı.</div></div>`;
    }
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
          <div class="v2-list-item">
            <div class="v2-row">
              <span class="v2-chip ok mono">#${V2.esc(b.index ?? b.height ?? 0)}</span>
              <div>
                <div class="mono" style="font-size:13px;font-weight:600;">${V2.esc(V2.shortAddr(b.hash, 12, 10))}</div>
                <div style="font-size:12px;color:var(--v2-text-muted);">${V2.esc(b.transaction_count ?? (b.transactions || []).length)} işlem · ${V2.esc(V2.timeAgo(b.timestamp))}</div>
              </div>
            </div>
            <span class="mono" style="font-size:12px;color:var(--v2-text-secondary);">${V2.esc(V2.shortAddr(b.miner || b.validator || ''))}</span>
          </div>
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
        listEl.innerHTML = txs.slice(0, 20).map((tx) => `
          <div class="v2-list-item">
            <div>
              <div class="mono" style="font-size:13px;font-weight:600;">${V2.esc(V2.shortAddr(tx.sender || tx.from))} → ${V2.esc(V2.shortAddr(tx.recipient || tx.to))}</div>
              <div style="font-size:12px;color:var(--v2-text-muted);">${V2.esc(tx.type || 'TRANSFER')} · ${V2.esc(V2.timeAgo(tx.timestamp))}</div>
            </div>
            <span class="mono" style="font-weight:600;color:var(--v2-primary);">${V2.esc(V2.fmtBct(tx.amount || 0))}</span>
          </div>
        `).join('');
      } catch (_e) {
        listEl.innerHTML = `<div class="v2-empty"><div class="v2-empty-desc">İşlemler yüklenemedi.</div></div>`;
      }
    };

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

  /* ── 9. DÜĞÜM & STAKING (nodes) ── */
  P.nodes = async function renderNodes(container) {
    container.className = 'v2-container';
    container.innerHTML = `
      <div class="v2-page-head">
        <div>
          <h1 class="v2-page-title">Düğüm &amp; Staking</h1>
          <p class="v2-page-sub">Ağı doğrulayan düğümleri ve stake katılımcılarını sade biçimde izleyin.</p>
        </div>
        <a href="/node_runner.py" download class="v2-btn v2-btn-primary sm">
          <span class="material-symbols-outlined">download</span>
          <span>node_runner.py İndir</span>
        </a>
      </div>

      <div class="v2-grid-2">
        <section class="v2-card v2-stack">
          <div class="v2-card-head">
            <h2 class="v2-card-title">Aktif Düğümler</h2>
            <span class="v2-chip ok" id="v2-nodes-count">—</span>
          </div>
          <div class="v2-stack" id="v2-nodes-list">
            <div class="v2-empty"><div class="v2-empty-desc">Düğümler yükleniyor...</div></div>
          </div>
        </section>

        <section class="v2-card v2-stack">
          <div class="v2-card-head">
            <h2 class="v2-card-title">Staking Katılımcıları</h2>
            <span class="v2-chip" id="v2-stakes-count">—</span>
          </div>
          <div class="v2-stack" id="v2-stakes-list">
            <div class="v2-empty"><div class="v2-empty-desc">Stake verisi yükleniyor...</div></div>
          </div>
        </section>
      </div>
    `;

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

  /* ── 10. KÖPRÜ / BRIDGE (bridge) ── */
  P.bridge = async function renderBridge(container) {
    container.className = 'v2-container narrow';
    container.innerHTML = `
      <div class="v2-page-head">
        <div>
          <h1 class="v2-page-title">Köprü (Bridge)</h1>
          <p class="v2-page-sub">LockTrace (BCT) ile Base ağı (wBCT) arasında sade zincirler arası geçiş.</p>
        </div>
      </div>

      <section class="v2-card hero v2-stack" id="v2-bridge-config">
        <div class="v2-empty"><div class="v2-empty-desc">Köprü durumu yükleniyor...</div></div>
      </section>

      <section class="v2-card v2-stack">
        <div class="v2-card-head">
          <h2 class="v2-card-title">Köprü Geçmişim</h2>
        </div>
        <div class="v2-stack" id="v2-bridge-history">
          <div class="v2-empty"><div class="v2-empty-desc">Geçmiş yükleniyor...</div></div>
        </div>
      </section>
    `;

    const cfgEl = container.querySelector('#v2-bridge-config');
    try {
      const res = await V2.apiGet('/api/v1/bridge/config');
      const d = res.data || res;
      const feeText = d.fee_rate != null
        ? ('%' + (Number(d.fee_rate) * 100).toFixed(2).replace(/\.00$/, ''))
        : (d.fee_percent != null ? '%' + d.fee_percent : V2.fmtBct(d.fee ?? 0));
      const vaultAddr = d.bridge_vault_address || d.vault_address || '';
      const isOp = d.operational !== false && d.enabled !== false;
      cfgEl.innerHTML = `
        <div class="v2-row between wrap">
          <span class="v2-chip ok">${V2.esc(d.conversion_ratio || '1 BCT = 1 wBCT (Base)')}</span>
          <span class="v2-chip ${isOp ? 'ok' : 'warn'}">${isOp ? 'Aktif' : 'Bakımda'}</span>
        </div>
        <div class="v2-grid-3" style="margin-top:6px;">
          <div class="v2-stat">
            <span class="v2-stat-lbl">Minimum / Maksimum</span>
            <span class="v2-stat-val mono" style="font-size:17px;">${V2.esc(d.min_amount ?? 15)} – ${V2.esc(d.max_amount ?? 50)} BCT</span>
          </div>
          <div class="v2-stat">
            <span class="v2-stat-lbl">Köprü Ücreti</span>
            <span class="v2-stat-val mono" style="font-size:17px;">${V2.esc(feeText)}</span>
          </div>
          <div class="v2-stat">
            <span class="v2-stat-lbl">Base Relayer Gazı</span>
            <span class="v2-stat-val mono" style="font-size:17px;">${V2.esc(d.relayer?.balance_formatted || '—')}</span>
          </div>
        </div>
        ${vaultAddr ? `
          <div class="v2-list-item">
            <div style="min-width:0;">
              <div style="font-size:12px;color:var(--v2-text-muted);">Köprü Kasası (Vault)</div>
              <div class="mono" style="font-size:12px;word-break:break-all;">${V2.esc(vaultAddr)}</div>
            </div>
            <button type="button" class="v2-btn v2-btn-secondary xs" data-copy="${V2.esc(vaultAddr)}">Kopyala</button>
          </div>
        ` : ''}
      `;
    } catch (_e) {
      cfgEl.innerHTML = `<div class="v2-empty"><div class="v2-empty-desc">Köprü yapılandırması alınamadı.</div></div>`;
    }

    const histEl = container.querySelector('#v2-bridge-history');
    const w = V2.state.wallet;
    if (!w) {
      histEl.innerHTML = `<div class="v2-empty"><span class="material-symbols-outlined">sync_alt</span><div class="v2-empty-title">Geçmiş için cüzdan bağlayın</div></div>`;
      return;
    }
    try {
      const res = await V2.apiGet('/api/v1/bridge/history/' + encodeURIComponent(w.address));
      const items = Array.isArray(res.data) ? res.data : (res.history || res.orders || []);
      if (!items.length) {
        histEl.innerHTML = `<div class="v2-empty"><span class="material-symbols-outlined">history</span><div class="v2-empty-title">Henüz köprü işleminiz yok</div></div>`;
      } else {
        histEl.innerHTML = items.slice(0, 15).map((o) => `
          <div class="v2-list-item">
            <div>
              <div style="font-weight:600;font-size:14px;">${V2.esc(o.direction || 'BCT ↔ wBCT')}</div>
              <div style="font-size:12px;color:var(--v2-text-muted);">${V2.esc(V2.timeAgo(o.created_at || o.timestamp))}</div>
            </div>
            <div style="text-align:right;">
              <div class="mono" style="font-weight:600;color:var(--v2-primary);">${V2.esc(V2.fmtBct(o.amount || 0))}</div>
              <span class="v2-chip">${V2.esc(o.status || 'Bekliyor')}</span>
            </div>
          </div>
        `).join('');
      }
    } catch (_e) {
      histEl.innerHTML = `<div class="v2-empty"><div class="v2-empty-desc">Köprü geçmişi alınamadı.</div></div>`;
    }
  };

  /* ── 11. SİSTEM & BOT CÜZDANLARI (system-wallets) ── */
  P['system-wallets'] = async function renderSystemWallets(container) {
    container.className = 'v2-container';
    container.innerHTML = `
      <div class="v2-page-head">
        <div>
          <h1 class="v2-page-title">Sistem Cüzdanları</h1>
          <p class="v2-page-sub">Protokol hazinesi, stake/köprü kasaları ve şeffaf piyasa cüzdanları.</p>
        </div>
      </div>
      <div class="v2-stack" id="v2-sysw-list">
        <div class="v2-empty"><div class="v2-empty-desc">Şeffaflık verileri yükleniyor...</div></div>
      </div>
    `;

    const box = container.querySelector('#v2-sysw-list');
    try {
      const res = await V2.apiGet('/api/v1/market/bot-wallets');
      const bots = V2.unwrapList(res, 'wallets');
      if (!bots.length) {
        box.innerHTML = `<div class="v2-empty"><span class="material-symbols-outlined">account_balance</span><div class="v2-empty-title">Listelenecek sistem cüzdanı bulunamadı</div></div>`;
        return;
      }
      box.innerHTML = `<div class="v2-grid-2">${bots.map((b) => `
        <div class="v2-card v2-stack">
          <div class="v2-row between">
            <span style="font-weight:600;font-size:15px;">${V2.esc(b.name || b.label || 'Sistem Cüzdanı')}</span>
            <span class="v2-chip ok">${V2.esc(b.role || b.type || 'Şeffaf')}</span>
          </div>
          <div class="mono" style="font-size:20px;font-weight:700;color:var(--v2-primary);">${V2.esc(V2.fmtBct(b.balance ?? 0))}</div>
          <div class="v2-row between">
            <span class="mono" style="font-size:12px;color:var(--v2-text-muted);">${V2.esc(V2.shortAddr(b.address, 10, 8))}</span>
            <button type="button" class="v2-btn v2-btn-ghost xs" data-copy="${V2.esc(b.address)}">Kopyala</button>
          </div>
        </div>
      `).join('')}</div>`;
    } catch (_e) {
      box.innerHTML = `<div class="v2-empty"><div class="v2-empty-desc">Sistem cüzdanları şu an alınamadı.</div></div>`;
    }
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
          <span class="v2-chip ok">200 OK</span>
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
      const pre = container.querySelector('#v2-api-output');
      card.hidden = false;
      title.textContent = path;
      pre.textContent = 'İstek gönderiliyor...';
      try {
        const res = await V2.apiGet(path);
        pre.textContent = JSON.stringify(res, null, 2);
      } catch (err) {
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
        <div class="v2-card-title">Ağ &amp; Bütünlük Doğrulaması</div>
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
    `;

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
