/* ==========================================================================
   LockTrace UI v2 — Core Pages (English · Full Non-Custodial Functionality)
   Pages: home, wallet, send, create-wallet, space (incl. Avatars), rooms
   ========================================================================== */

(function (global) {
  'use strict';

  const V2 = global.LTv2;
  const P = (V2.pages = V2.pages || {});

  // Pointer events precede synthesized clicks, which the mobile zoom guard may suppress.
  V2.bindReelLikes = function (viewport) {
    let down = null;
    let previous = null;
    const reset = () => { down = previous = null; };
    const moved = (point, ev, limit) => Math.hypot(point.x - ev.clientX, point.y - ev.clientY) > limit;
    viewport.addEventListener('pointerdown', ev => {
      const stage = ev.target.closest('[data-reel-dbl]');
      if (!V2.doubleTapLike || !stage || !ev.isPrimary || ev.button !== 0 ||
          ev.target.closest('button, a, input, [role="button"]')) return reset();
      down = {stage, id: ev.pointerId, time: ev.timeStamp, x: ev.clientX, y: ev.clientY};
    });
    viewport.addEventListener('pointermove', ev => {
      if (down && (down.id !== ev.pointerId || moved(down, ev, 14))) reset();
    });
    viewport.addEventListener('pointercancel', reset);
    viewport.addEventListener('scroll', reset, true);
    viewport.addEventListener('pointerup', async ev => {
      if (!V2.doubleTapLike || !down || down.id !== ev.pointerId || ev.timeStamp - down.time > 300 ||
          moved(down, ev, 14) || down.stage !== ev.target.closest('[data-reel-dbl]')) return reset();
      const stage = down.stage;
      down = null;
      if (!previous || previous.stage !== stage || previous.type !== ev.pointerType ||
          ev.timeStamp - previous.time > 320 || moved(previous, ev, 42)) {
        previous = {stage, type: ev.pointerType, time: ev.timeStamp, x: ev.clientX, y: ev.clientY};
        return;
      }
      reset();
      const button = stage.closest('.v2-reel-slide')?.querySelector('[data-like-post]');
      if (!button || button.disabled) return;
      const liked = button.classList.contains('v2-liked') || await V2.likePost(button, stage.dataset.reelDbl);
      const burst = stage.querySelector('.v2-reel-heart-burst');
      if (liked && burst && stage.isConnected) {
        burst.classList.remove('pop');
        void burst.offsetWidth;
        burst.classList.add('pop');
      }
    });
  };

  function trimAmount(n) {
    return Number(n).toFixed(8).replace(/\.?0+$/, '') || '0';
  }

  V2.activity = (tx, address) => {
    const out = V2.normalizeAddr(tx.sender || tx.from) === V2.normalizeAddr(address);
    const extra = tx.extra_data || {};
    const follow = !out && (tx.is_creator_follow_reward || (tx.tx_type === 'space_follow' && extra.target === address));
    const royalty = !out && (follow || tx.is_author_royalty || (extra.author === address && extra.author_cut != null));
    const fee = Number(tx.fee || 0);
    const amount = Number(tx.amount);
    const legacy = !out && ['transfer', 'bns_buy', 'bns_accept_offer'].includes(tx.tx_type) &&
      (tx.fee_mode ?? extra.fee_mode) !== 'sender_pays';
    const value = royalty ? Number(tx.royalty_amount ?? (follow ? extra.creator_cut : extra.author_cut) ?? NaN)
      : legacy ? Math.max(0, amount - fee) : amount;
    return {out, value, royalty, fee, label: follow ? 'Follower reward' : royalty ? 'Creator royalty' : txVisualMeta(tx, out).label};
  };

  /* Shared activity row (wallet + profile): category icon, label, counterparty · time, signed mono amount. */
  V2.activityUnits = (tx, activity) => {
    const raw = tx.balance_delta_units;
    if (typeof raw === 'string' && /^-?\d+$/.test(raw)) return Number(raw);
    // Older cached rows only support transfer and royalty accounting.
    if (!activity.royalty && tx.tx_type !== 'transfer') return null;
    const fee = (tx.extra_data?.fee_mode ?? tx.fee_mode) === 'sender_pays' ? activity.fee : 0;
    return Math.round((activity.out ? -activity.value - fee : activity.value) * 1e8);
  };

  V2.txRowHtml = function txRowHtml(tx, address, opts = {}) {
    const isOut = String(tx.sender || tx.from || '').toLowerCase() === String(address || '').toLowerCase();
    const peer = isOut ? (tx.receiver || tx.recipient || tx.to) : (tx.sender || tx.from);
    const activity = V2.activity(tx, address);
    const delta = V2.activityUnits(tx, activity);
    const value = delta == null ? activity.value : Math.abs(delta) / 1e8;
    const debit = delta == null ? isOut : delta < 0;
    const sign = delta === 0 ? '' : debit ? '-' : '+';
    const amtColor = debit ? 'var(--v2-text)' : 'var(--v2-primary)';
    const meta = txVisualMeta(tx, isOut);
    const pending = tx.status && tx.status !== 'confirmed' ? ' · ' + V2.esc(tx.status) : '';
    return `
      <button type="button" class="v2-ledger-row" ${opts.disabled ? 'disabled' : ''} data-open-tx="${V2.esc(tx.tx_hash || tx.hash || '')}">
        <span class="material-symbols-outlined v2-ledger-icon" aria-hidden="true" style="color:${meta.color}">${meta.icon}</span>
        <span class="v2-ledger-label">${V2.esc(activity.label)}</span>
        <span class="v2-ledger-value" style="color:${amtColor}">${Number.isFinite(value) ? sign + V2.esc(V2.fmtBct(value)) : '—'}</span>
        <span class="v2-ledger-meta">${V2.esc(V2.shortAddr(peer))} · ${V2.esc(V2.timeAgo(tx.timestamp))}${pending}</span>
      </button>
    `;
  };

  // The accessible name stays available when compact screens hide inactive labels.
  V2.choiceButton = (attribute, key, icon, label, selected) =>
    `<button type="button" ${attribute}="${key}" aria-label="${label}" title="${label}" aria-pressed="${selected}">
       <span class="material-symbols-outlined" aria-hidden="true">${icon}</span>
       <span class="v2-ip-lbl">${label}</span>
     </button>`;

  V2.activityChoices = () => `<div class="v2-directions" role="group" aria-label="Activity type">
    ${[['all','list','All'],['in','south_west','Received'],['out','north_east','Sent'],['space','forum','Space']]
      .map(([key,icon,label]) => V2.choiceButton('data-w-filter', key, icon, label, key === 'all')).join('')}
  </div>`;

  V2.utcRange = (start, end, startTime, endTime) => {
    const from = start ? Date.parse(start + 'T' + (startTime || '00:00') + ':00Z') : NaN;
    // The node takes an exclusive upper bound. Include the whole selected final minute.
    const until = end ? Date.parse(end + 'T' + (endTime || '23:59') + ':00Z') + 60000 : NaN;
    return {from, until, invalid: from >= until || from < 0 || until <= 0 ||
      Boolean((start && !Number.isFinite(from)) || (end && !Number.isFinite(until)))};
  };

  function rangeFields(id) {
    return `<fieldset class="v2-range" id="${id}-range">
      <legend>Time range · UTC</legend>
      <div class="v2-presets">${['Any time','Today','7 days','30 days'].map((label,i) =>
        `<button type="button" data-days="${[0,1,7,30][i]}">${label}</button>`).join('')}</div>
      ${['Start date','End date'].map((label,i) => `<div class="v2-date-line">
        <label>${label}<input class="v2-input" id="${id}-${i ? 'to' : 'from'}" min="1970-01-01" max="9999-12-31" type="date" name="${i ? 'end' : 'start'}"></label>
        <label>${i ? 'End' : 'Start'} time<input class="v2-input" aria-label="${i ? 'End' : 'Start'} time UTC" type="time" value="${i ? '23:59' : '00:00'}" disabled></label>
      </div>`).join('')}
      <small role="alert" hidden>Choose a valid start and end time.</small>
    </fieldset>`;
  }

  function bindRange(host, changed) {
    const [start, startTime, end, endTime] = host.querySelectorAll('input');
    const presets = host.querySelectorAll('[data-days]');
    const day = n => new Date(Date.now() - n * 86400000).toISOString().slice(0,10);
    const read = () => V2.utcRange(start.value, end.value, startTime.value, endTime.value);
    const sync = () => {
      startTime.disabled = !start.value;
      endTime.disabled = !end.value;
      if (!start.value) startTime.value = '00:00';
      if (!end.value) endTime.value = '23:59';
      const {invalid} = read();
      host.querySelector('[role=alert]').hidden = !invalid;
      end.setAttribute('aria-invalid', String(invalid));
      presets.forEach(button => {
        const days = Number(button.dataset.days);
        const selected = days ? start.value === day(days-1) && end.value === day(0) &&
          startTime.value === '00:00' && endTime.value === '23:59' : !start.value && !end.value;
        button.setAttribute('aria-pressed',String(selected));
      });
    };
    const set = days => {
      start.value = days ? day(days-1) : '';
      end.value = days ? day(0) : '';
      startTime.value = '00:00';
      endTime.value = '23:59';
      sync();
    };
    presets.forEach(button => button.addEventListener('click', () => { set(Number(button.dataset.days)); changed?.(); }));
    host.addEventListener('input', () => { sync(); changed?.(); });
    sync();
    return {read, reset: () => set(0)};
  }

  V2.filterActivity = (rows, address, kind, query, from, through, until = through + 86400000) => {
    const term = query.trim().toLowerCase();
    return rows.filter(tx => {
      const ms = tx.timestamp == null ? NaN : Number(tx.timestamp) * 1000;
      if ((Number.isFinite(from) || Number.isFinite(until)) && !Number.isFinite(ms)) return false;
      if ((Number.isFinite(from) && ms < from) || (Number.isFinite(until) && ms >= until)) return false;
      const a = V2.activity(tx, address);
      if (term && ![tx.tx_hash, tx.hash, tx.sender, tx.receiver, tx.tx_type, a.label]
          .join(' ').toLowerCase().includes(term)) return false;
      if (kind === 'space') return /space|room|avatar|like|comment|follow|post|reply|topic|upvote/i.test(tx.tx_type || tx.type);
      if (kind === 'all') return true;
      const units = V2.activityUnits(tx, a);
      return units == null ? a.out === (kind === 'out') : kind === 'in' ? units > 0 : units < 0;
    });
  };

  V2.summarizeActivity = (rows, address) => {
    const totals = new Map(), netByDay = new Map();
    const add = (key, units) => totals.set(key, (totals.get(key) || 0) + units);
    let confirmed = 0, incomplete = false;
    for (const tx of rows) {
      if (tx.status !== 'confirmed') continue;
      confirmed++;
      const a = V2.activity(tx, address);
      const delta = V2.activityUnits(tx, a);
      const date = new Date(Number(tx.timestamp) * 1000);
      if (!Number.isSafeInteger(delta) || !Number.isFinite(date.getTime()) || tx.timestamp == null) {
        incomplete = true;
        continue;
      }
      const day = date.toISOString().slice(0, 10);
      netByDay.set(day, (netByDay.get(day) || 0) + delta);
      if (!delta) continue;
      // Split only explicit sender-paid fees. Other costs are included in the ledger delta.
      const fee = a.out && (tx.extra_data?.fee_mode ?? tx.fee_mode) === 'sender_pays'
        ? Math.round(a.fee * 1e8) : 0;
      const split = fee > 0 && fee <= -delta ? fee : 0;
      if (split) add('Sender fees', -split);
      const key = a.royalty ? 'Creator income' : tx.tx_type === 'transfer' ? 'Transfers' :
        tx.tx_type?.startsWith('bns_') ? 'BNS' : tx.tx_type?.startsWith('room_') ? 'Rooms' :
        tx.tx_type?.startsWith('space_') ? 'Space' : 'Other';
      if (delta + split) add(key === 'Creator income' ? key : key + (delta < 0 ? ' out' : ' in'), delta + split);
    }
    return { totals, netByDay, incomplete, confirmed };
  };

  function txVisualMeta(tx, isOut) {
    const t = String(tx.tx_type || tx.type || 'transfer').toLowerCase();
    if (t === 'space_royalty_transfer') return { icon: 'swap_horiz', label: 'Rights transfer', color: '#818cf8' };
    if (t === 'bns_transfer') return { icon: 'alternate_email', label: 'BNS transfer', color: '#38bdf8' };
    if (t === 'bns_register') return { icon: 'alternate_email', label: 'BNS registration', color: '#38bdf8' };
    if (t === 'room_upvote') return { icon: 'arrow_upward', label: 'Upvote', color: '#818cf8' };
    if (t === 'room_reply') return { icon: 'chat_bubble', label: 'Room reply', color: '#60a5fa' };
    if (t === 'room_create') return { icon: 'forum', label: 'Room creation', color: '#818cf8' };
    if (t.includes('like')) return { icon: 'favorite', label: 'Like', color: '#f43f5e' };
    if (t.includes('comment') || t.includes('reply')) return { icon: 'chat_bubble', label: 'Comment', color: '#60a5fa' };
    if (t.includes('space_post') || t.includes('post')) return { icon: 'edit_note', label: 'Space Post', color: 'var(--v2-primary)' };
    if (t.includes('follow')) return { icon: 'person_add', label: 'Follow', color: '#a78bfa' };
    if (t.includes('reward') || t.includes('mining') || t.includes('royalty') || t.includes('bonus')) return { icon: 'emoji_events', label: 'Reward', color: '#f59e0b' };
    if (t.includes('stake') || t.includes('validator')) return { icon: 'verified_user', label: 'Staking', color: '#34d399' };
    if (t.includes('bns')) return { icon: 'alternate_email', label: 'BNS', color: '#38bdf8' };
    if (t.includes('avatar')) return { icon: 'face', label: 'Avatar', color: '#c084fc' };
    if (t.includes('room') || t.includes('topic')) return { icon: 'forum', label: 'Room', color: '#818cf8' };
    if (t.includes('bridge')) return { icon: 'sync_alt', label: 'Bridge', color: '#60a5fa' };
    if (t.includes('burn')) return { icon: 'local_fire_department', label: 'Burn', color: '#ef4444' };
    return isOut
      ? { icon: 'north_east', label: 'Sent', color: 'var(--v2-text)' }
      : { icon: 'south_west', label: 'Received', color: 'var(--v2-primary)' };
  }

  /* ── 1. HOME ── */
  P.home = async function renderHome(container) {
    container.className = 'v2-container';
    container.innerHTML = `
      <div id="v2-home-hero"></div>

      <div class="v2-grid-4 v2-compact-stats" id="v2-home-stats">
        <div class="v2-stat"><span class="v2-stat-lbl">Block Height</span><span class="v2-stat-val mono">—</span></div>
        <div class="v2-stat"><span class="v2-stat-lbl">BCT Price</span><span class="v2-stat-val mono">—</span></div>
        <div class="v2-stat"><span class="v2-stat-lbl">Total Wallets</span><span class="v2-stat-val mono">—</span></div>
        <div class="v2-stat"><span class="v2-stat-lbl">Transactions</span><span class="v2-stat-val mono">—</span></div>
      </div>

      <div class="v2-grid-4 v2-home-shortcuts" style="gap:10px;">
        <button type="button" class="v2-list-item clickable" data-nav="bns" style="width:100%;text-align:left;">
          <div class="v2-row" style="min-width:0;">
            <span class="v2-avatar"><span class="material-symbols-outlined">alternate_email</span></span>
            <div style="min-width:0;">
              <div class="v2-truncate" style="font-weight:600;">BNS (.bct)</div>
              <div class="v2-truncate" style="font-size:11.5px;color:var(--v2-text-muted);">Register, trade &amp; bid</div>
            </div>
          </div>
          <span class="material-symbols-outlined" style="color:var(--v2-text-muted);">chevron_right</span>
        </button>
        <button type="button" class="v2-list-item clickable" data-nav="bridge" style="width:100%;text-align:left;">
          <div class="v2-row" style="min-width:0;">
            <span class="v2-avatar"><span class="material-symbols-outlined">sync_alt</span></span>
            <div style="min-width:0;">
              <div class="v2-truncate" style="font-weight:600;">Bridge</div>
              <div class="v2-truncate" style="font-size:11.5px;color:var(--v2-text-muted);">BCT ↔ Base wBCT</div>
            </div>
          </div>
          <span class="material-symbols-outlined" style="color:var(--v2-text-muted);">chevron_right</span>
        </button>
        <button type="button" class="v2-list-item clickable" data-nav="explorer" style="width:100%;text-align:left;">
          <div class="v2-row" style="min-width:0;">
            <span class="v2-avatar"><span class="material-symbols-outlined">explore</span></span>
            <div style="min-width:0;">
              <div class="v2-truncate" style="font-weight:600;">Explorer</div>
              <div class="v2-truncate" style="font-size:11.5px;color:var(--v2-text-muted);">Live blocks &amp; txs</div>
            </div>
          </div>
          <span class="material-symbols-outlined" style="color:var(--v2-text-muted);">chevron_right</span>
        </button>
        <div class="v2-list-item v2-home-orbs-card" aria-label="Mode and Theme Controls">
          <button type="button" class="v2-orb-item" data-switch-classic="pro" title="Switch to Pro Mode">
            <span class="v2-orb-btn"><span class="material-symbols-outlined">terminal</span></span>
            <span class="v2-orb-lbl">Pro</span>
          </button>
          <button type="button" class="v2-orb-item" data-switch-classic="simple" title="Switch to Simple Mode">
            <span class="v2-orb-btn"><span class="material-symbols-outlined">bolt</span></span>
            <span class="v2-orb-lbl">Simple</span>
          </button>
          <button type="button" class="v2-orb-item" data-toggle-theme title="Toggle Light / Dark Theme">
            <span class="v2-orb-btn"><span class="material-symbols-outlined" data-theme-ico>${(document.documentElement.getAttribute('data-theme') || 'light') === 'dark' ? 'light_mode' : 'dark_mode'}</span></span>
            <span class="v2-orb-lbl" data-theme-lbl>${(document.documentElement.getAttribute('data-theme') || 'light') === 'dark' ? 'Light' : 'Dark'}</span>
          </button>
        </div>
      </div>

      <div class="v2-grid-2 v2-home-shortcuts" style="gap:10px;">
        <button type="button" class="v2-hub-tile" data-nav="system-wallets">
          <span class="material-symbols-outlined">account_balance</span>
          <span>System Wallets</span>
        </button>
        <button type="button" class="v2-hub-tile" data-nav="nodes">
          <span class="material-symbols-outlined">dns</span>
          <span>Nodes &amp; Staking</span>
        </button>
        <button type="button" class="v2-hub-tile" data-nav="api-docs">
          <span class="material-symbols-outlined">code</span>
          <span>API &amp; Dev</span>
        </button>
        <button type="button" class="v2-hub-tile" data-nav="settings">
          <span class="material-symbols-outlined">tune</span>
          <span>Security &amp; Settings</span>
        </button>
      </div>

      <section class="v2-card">
        <div class="v2-card-head">
          <h2 class="v2-card-title">Recent Network Activity</h2>
          <button type="button" class="v2-btn v2-btn-ghost xs" data-nav="explorer">View All</button>
        </div>
        <div class="v2-stack" id="v2-home-txs">${V2.skeletonRows(4)}</div>
      </section>

      <section class="v2-card v2-stack">
        <div class="v2-row between wrap">
          <div class="v2-row">
            <span class="material-symbols-outlined" style="color:var(--v2-primary);">verified_user</span>
            <span class="v2-card-title">Official Verification &amp; Anti-Scam Notice</span>
          </div>
          <span class="v2-chip ok">locktrace.space</span>
        </div>
        <p class="v2-page-sub" style="margin:0;">LockTrace has <strong>NO token on pump.fun</strong> or third-party launchpads. The only verified external token is <strong>wBCT on Base Mainnet (Chain ID 8453)</strong>. Fixed cap: 1T BCT · Consensus: 50% PoW / 40% Validator / 10% Observer.</p>
        <div class="v2-list-item">
          <div style="min-width:0;">
            <div style="font-size:11px;color:var(--v2-text-muted);">Official Base wBCT Contract</div>
            <div class="mono" style="font-size:11.5px;word-break:break-all;">0xCa6152Ae0E785F90ED65cd706B386E5B83D0EB28</div>
          </div>
          <div class="v2-row">
            <button type="button" class="v2-btn v2-btn-secondary xs" data-copy="0xCa6152Ae0E785F90ED65cd706B386E5B83D0EB28">Copy</button>
            <a href="https://basescan.org/token/0xCa6152Ae0E785F90ED65cd706B386E5B83D0EB28" target="_blank" rel="noopener" class="v2-btn v2-btn-ghost xs">BaseScan</a>
          </div>
        </div>
        <div class="v2-row wrap">
          <a href="/docs/LockTrace_Whitepaper.pdf" target="_blank" rel="noopener" class="v2-btn v2-btn-secondary xs">Whitepaper</a>
          <a href="https://x.com/bloctag" target="_blank" rel="noopener" class="v2-btn v2-btn-ghost xs">X (@bloctag)</a>
          <a href="https://t.me/LOCKTRACESPACE" target="_blank" rel="noopener" class="v2-btn v2-btn-ghost xs">Telegram</a>
          <a href="https://github.com/LodosLawson/locktrace-blockchain" target="_blank" rel="noopener" class="v2-btn v2-btn-ghost xs">GitHub</a>
          <a href="https://app.uniswap.org/#/swap?chain=base&outputCurrency=0xCa6152Ae0E785F90ED65cd706B386E5B83D0EB28" target="_blank" rel="noopener" class="v2-btn v2-btn-ghost xs">Uniswap</a>
          <a href="https://dexscreener.com/base/0xCa6152Ae0E785F90ED65cd706B386E5B83D0EB28" target="_blank" rel="noopener" class="v2-btn v2-btn-ghost xs">DexScreener</a>
        </div>
      </section>
    `;

    const heroEl = container.querySelector('#v2-home-hero');
    const w = V2.state.wallet;
    if (w) {
      await V2.refreshBalance();

      const usd = !V2.state.hideBalance && V2.state.balance != null ? V2.fmtUsd(V2.state.balance) : '';
      heroEl.innerHTML = `
        <section class="v2-card hero">
          <div class="v2-row between wrap">
            <div>
              <span class="v2-card-label">Active Wallet Balance ${w.is_burned ? '· BURNED' : ''}</span>
              <div class="v2-balance-amount" style="text-align:left;margin-top:4px;">${V2.balanceDisplay()}</div>
              <div class="v2-balance-sub"><span data-balance-usd>${V2.esc(usd)}</span> · ${V2.esc(w.primary_bns || V2.shortAddr(w.address))}</div>
            </div>
            <div class="v2-row wrap" style="gap:8px;">
              <button type="button" class="v2-btn v2-btn-secondary sm" data-nav="wallet">Open Wallet</button>
              <button type="button" class="v2-btn v2-btn-primary sm" data-nav="send">
                <span class="material-symbols-outlined" style="font-size:16px;">north_east</span>
                <span>Send BCT</span>
              </button>
              <button type="button" class="v2-btn v2-btn-secondary sm" data-action="open-receive">Receive</button>
            </div>
          </div>
        </section>
      `;
    } else {
      heroEl.innerHTML = `
        <section class="v2-card hero">
          <div class="v2-row between wrap">
            <div style="max-width:480px;">
              <span class="v2-chip ok">Non-Custodial · Simple</span>
              <h2 class="v2-card-title" style="font-size:19px;margin-top:8px;">No wallet connected yet</h2>
              <p class="v2-page-sub" style="margin-top:4px;">Generate a 12-word wallet locally on your device or import your existing wallet.</p>
            </div>
            <button type="button" class="v2-btn v2-btn-primary" data-nav="create-wallet">Create / Import Wallet</button>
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
        <div class="v2-stat"><span class="v2-stat-lbl">Block Height</span><span class="v2-stat-val mono">${V2.esc(V2.fmtNum(st.total_blocks ?? 0, 0))}</span></div>
        <div class="v2-stat"><span class="v2-stat-lbl">BCT Price</span><span class="v2-stat-val mono">${V2.esc(priceText)}</span></div>
        <div class="v2-stat"><span class="v2-stat-lbl">Total Wallets</span><span class="v2-stat-val mono">${V2.esc(V2.fmtNum(st.total_wallets ?? 0, 0))}</span></div>
        <div class="v2-stat"><span class="v2-stat-lbl">Transactions</span><span class="v2-stat-val mono">${V2.esc(V2.fmtNum(st.total_transactions ?? 0, 0))}</span></div>
      `;
    }

    const txBox = container.querySelector('#v2-home-txs');
    try {
      const res = await V2.apiGet('/api/v1/transactions/latest?limit=5');
      const list = V2.unwrapList(res, 'transactions');
      if (!list.length) {
        txBox.innerHTML = `<div class="v2-empty"><span class="material-symbols-outlined">receipt_long</span><div class="v2-empty-title">No transactions yet</div></div>`;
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
      txBox.innerHTML = `<div class="v2-empty"><div class="v2-empty-desc">Unable to load transactions.</div></div>`;
    }
  };

  /* ── 2. WALLET ── */
  P.wallet = async function renderWallet(container) {
    container.className = 'v2-container narrow';
    const w = V2.state.wallet;

    if (!w) {
      container.innerHTML = `
        <section class="v2-card hero v2-balance-hero">
          <span class="v2-avatar" style="width:52px;height:52px;"><span class="material-symbols-outlined" style="font-size:26px;">account_balance_wallet</span></span>
          <h1 class="v2-page-title" style="margin-top:6px;">No Wallet Connected</h1>
          <p class="v2-page-sub" style="max-width:360px;">Create a new non-custodial wallet or import your 12-word recovery phrase to send BCT, post on Space, and register BNS domains.</p>
          <div class="v2-row wrap" style="margin-top:10px;justify-content:center;">
            <button type="button" class="v2-btn v2-btn-primary" data-nav="create-wallet">Create New Wallet</button>
            <button type="button" class="v2-btn v2-btn-secondary" data-nav="create-wallet" data-sub="import">Import 12 Words</button>
          </div>
        </section>
      `;
      return;
    }

    container.classList.add('v2-wallet-page');
    container.innerHTML = `
      <div class="v2-wallet-side">
      <section class="v2-card hero v2-balance-hero">
        <div class="v2-row" style="gap:6px;">
          <span class="v2-card-label">Available Balance</span>
          <button type="button" class="v2-icon-btn" id="v2-w-eye" style="width:28px;height:28px;" aria-label="Toggle Balance Privacy">
            <span class="material-symbols-outlined" style="font-size:16px;">visibility</span>
          </button>
        </div>
        <div class="v2-balance-amount" id="v2-w-bal" aria-live="polite">${V2.balanceDisplay()}</div>
        <div class="v2-balance-sub" id="v2-w-usd" data-balance-usd></div>
        <div id="v2-w-burn-badge" hidden><span class="v2-chip err">This wallet is permanently burned</span></div>
        <div class="v2-row wrap" style="justify-content:center;margin-top:4px;">
          <button type="button" class="v2-chip" data-copy="${V2.esc(w.address)}" style="border:none;cursor:pointer;">
            <span class="mono">${V2.esc(w.primary_bns ? w.primary_bns + ' · ' : '')}${V2.esc(V2.shortAddr(w.address, 10, 8))}</span>
            <span class="material-symbols-outlined" style="font-size:15px;">content_copy</span>
          </button>
          <button type="button" class="v2-chip ok" data-nav="profile" style="border:none;cursor:pointer;">
            <span class="material-symbols-outlined" style="font-size:14px;">person</span>
            <span>Profile &amp; Avatars</span>
          </button>
        </div>

        <div class="v2-quick-actions">
          <button type="button" class="v2-btn v2-btn-primary" data-nav="send">
            <span class="material-symbols-outlined">north_east</span>
            <span>Send</span>
          </button>
          <button type="button" class="v2-btn v2-btn-secondary" data-action="open-receive">
            <span class="material-symbols-outlined">south_west</span>
            <span>Receive</span>
          </button>
          <button type="button" class="v2-btn v2-btn-secondary" data-action="open-wallets">
            <span class="material-symbols-outlined">swap_horiz</span>
            <span>Switch</span>
          </button>
        </div>
      </section>


      <details class="v2-details">
        <summary><span>Wallet backup</span><span class="material-symbols-outlined">expand_more</span></summary>
        <div class="v2-details-body v2-stack">
          <p class="v2-page-sub" style="margin:0;">Unlock your vault to reveal your private key for offline backup. Never share it with anyone.</p>
          <button type="button" class="v2-btn v2-btn-secondary sm" id="v2-w-reveal-btn">Reveal Private Key</button>
          <div id="v2-w-reveal-box" class="v2-list-item" hidden></div>
        </div>
      </details>

      <details class="v2-details">
        <summary><span style="color:var(--v2-error);">Advanced · Burn wallet</span><span class="material-symbols-outlined">expand_more</span></summary>
        <div class="v2-details-body v2-stack">
          <p class="v2-page-sub" style="margin:0;">This action is irreversible. The wallet is permanently closed on-chain and its remaining balance returns to the protocol treasury.</p>
          <button type="button" class="v2-btn v2-btn-danger sm" id="v2-w-burn-btn">Permanently Burn Wallet</button>
        </div>
      </details>
      </div>
      <section class="v2-card v2-wallet-activity">
        <div class="v2-ledger-head">
          <div class="v2-ledger-nav" role="group" aria-label="Wallet view">
            ${V2.choiceButton('data-ledger', 'activity', 'receipt_long', 'Activity', true)}
            ${V2.choiceButton('data-ledger', 'analytics', 'query_stats', 'Analytics', false)}
            ${V2.choiceButton('data-ledger', 'balances', 'account_balance_wallet', 'Balances', false)}
          </div>
          <button type="button" class="v2-icon-btn" id="v2-w-refresh" aria-label="Refresh wallet"><span class="material-symbols-outlined">refresh</span></button>
        </div>
        <div id="activity-tools">
          <div class="v2-ledger-head">
            ${V2.activityChoices()}
            <button type="button" class="v2-icon-btn" id="activity-toggle" aria-label="Search and date filters" aria-controls="activity-filters" aria-expanded="false">
              <span class="material-symbols-outlined">tune</span>
            </button>
          </div>
          <div id="activity-filters" hidden>
            <input id="activity-search" class="v2-input" type="search" placeholder="Address, type or hash" aria-label="Filter activity">
            ${rangeFields('activity')}
          </div>
          <div class="v2-ledger-head" id="filter-info" hidden>
            <span id="filter-count" role="status"></span>
            <button type="button" id="activity-reset">Clear filters</button>
          </div>
        </div>
        <div id="activity-summary" hidden></div>
        <div id="wallet-balances" hidden>
          <div id="balance-observations" hidden></div>
          <p class="v2-page-sub" id="balance-empty"></p>
        </div>
        <div id="v2-history-status" role="status"></div>
        <div id="v2-w-txs">${V2.skeletonRows(3)}</div>
        <div id="wallet-market" hidden></div>
      </section>
    `;


    let txFilter = 'all';
    V2.marketChart(container.querySelector('#wallet-market'));
    let cachedTxs = [];
    let visibleRows = 25;
    const search = container.querySelector('#activity-search');
    const startDate = container.querySelector('#activity-from');
    const endDate = container.querySelector('#activity-to');
    let historyRequest = 0;
    let readOnlyHistory = false;
    const historyStatus = container.querySelector('#v2-history-status');
    V2.mountArchive(container.querySelector('#balance-observations'), w, 'balances');
    const historyKey = 'v2.history.' + V2.normalizeAddr(w.address) + ':local';
    const restoreHistory = () => {
      readOnlyHistory = true;
      cachedTxs = [];
      historyStatus.textContent = 'History unavailable. No saved records for this node.';
      try {
        const saved = !V2.getApiBase() && JSON.parse(localStorage.getItem(historyKey));
        if (saved && Array.isArray(saved.rows) && Number.isFinite(saved.time)) {
          cachedTxs = saved.rows.slice(0, 20);
          historyStatus.textContent = 'Read-only copy saved ' + new Date(saved.time).toLocaleString();
        }
      } catch (_) { /* No accessible local history. */ }
      paintTxs();
    };

    const paintBalance = () => {
      V2.syncBalance();
      const eye = container.querySelector('#v2-w-eye');
      eye.setAttribute('aria-pressed', String(V2.state.hideBalance));
      eye.querySelector('.material-symbols-outlined').textContent = V2.state.hideBalance ? 'visibility_off' : 'visibility';
    };
    paintBalance();

    const paintTxs = () => {
      const txEl = container.querySelector('#v2-w-txs');
      if (!txEl) return;
      const {from, until, invalid} = activityRange.read();
      const filtered = invalid ? [] : V2.filterActivity(cachedTxs, w.address, txFilter, search.value, from, undefined, until);
      const advanced = Boolean(search.value.trim() || startDate.value || endDate.value);
      toggle.classList.toggle('active', advanced || !filters.hidden);
      container.querySelector('#filter-info').hidden = !advanced && txFilter === 'all';
      container.querySelector('#filter-count').textContent = invalid ? 'Invalid time range' :
        filtered.length + ' of ' + cachedTxs.length + ' records';
      endDate.setAttribute('aria-invalid', String(invalid));
      const empty = invalid ? 'Check the date range' : advanced || txFilter !== 'all' ? 'No matching activity' : 'No activity yet';
      const summary = container.querySelector('#activity-summary');
      if (view === 'balances') return;
      if (view === 'analytics') {
        const { totals, netByDay, incomplete, confirmed } = V2.summarizeActivity(filtered, w.address);
        const peak = Math.max(1, ...Array.from(totals.values(), Math.abs));
        const flows = Array.from(netByDay).sort(([a],[b]) => a.localeCompare(b));
        const net = flows.reduce((sum,[,amount]) => sum + amount,0);
        summary.innerHTML = !confirmed ? `<p class="v2-ledger-empty">${filtered.length ? 'No confirmed activity' : empty}</p>` :
          `<div class="v2-net">
            <span>Net change · ${confirmed} confirmed ${confirmed === 1 ? 'record' : 'records'}</span>
            <strong>${incomplete ? 'Unavailable' : (net > 0 ? '+' : '') + V2.esc(V2.fmtBct(net / 1e8))}</strong>
            ${incomplete ? '<small>Some records lack balance changes. Refresh online.</small>' : ''}
          </div>
          ${[...totals].sort((a,b) => b[1] - a[1]).map(([key,units]) => `<div class="v2-breakdown" data-flow="${units < 0 ? 'out' : 'in'}">
            <span>${V2.esc(key)}</span><b>${units > 0 ? '+' : ''}${V2.esc(V2.fmtBct(units / 1e8))}</b>
            <progress aria-label="${V2.esc(key)}" max="${peak}" value="${Math.abs(units)}"></progress></div>`).join('')}
          ${incomplete ? '' : V2.trend(flows.map(([date,amount]) => ({label:date,price:amount / 1e8})), 'Daily net movement (UTC)')}`;
        return;
      }
      if (!filtered.length) {
        txEl.innerHTML = `<div class="v2-empty"><span class="material-symbols-outlined">history</span><div class="v2-empty-title">${empty}</div></div>`;
        return;
      }
      txEl.innerHTML = filtered.slice(0, visibleRows).map((tx) => {
        return V2.txRowHtml(tx, w.address, { disabled: readOnlyHistory });
      }).join('');
      if (visibleRows < filtered.length) {
        const more = document.createElement('button');
        more.className = 'v2-btn v2-btn-secondary';
        more.textContent = 'Show more activity';
        more.addEventListener('click', () => { visibleRows += 25; paintTxs(); });
        txEl.append(more);
      }
    };
    let view = 'activity';
    const toggle = container.querySelector('#activity-toggle');
    const filters = container.querySelector('#activity-filters');
    toggle.addEventListener('click', () => {
      filters.hidden = !filters.hidden;
      toggle.setAttribute('aria-expanded', String(!filters.hidden));
      paintTxs();
    });
    container.querySelectorAll('[data-ledger]').forEach(btn => btn.addEventListener('click', () => {
      view = btn.dataset.ledger;
      container.querySelectorAll('[data-ledger]').forEach(b => b.setAttribute('aria-pressed', String(b === btn)));
      container.querySelector('#activity-tools').hidden = view === 'balances';
      container.querySelector('#v2-w-txs').hidden = view !== 'activity';
      container.querySelector('#activity-summary').hidden = view !== 'analytics';
      container.querySelector('#wallet-balances').hidden = view !== 'balances';
      container.querySelector('#wallet-market').hidden = view !== 'analytics';
      paintTxs();
    }));
    const filterChanged = () => {
      visibleRows = 25;
      container.querySelectorAll('[data-w-filter]').forEach(b => b.setAttribute('aria-pressed', String(b.dataset.wFilter === txFilter)));
      paintTxs();
    };
    const activityRange = bindRange(container.querySelector('#activity-range'), filterChanged);
    search.addEventListener('input', filterChanged);
    container.querySelector('#activity-reset').addEventListener('click', () => {
      search.value = '';
      activityRange.reset();
      txFilter = 'all';
      filterChanged();
      toggle.focus({preventScroll:true});
    });

    historyStatus.addEventListener('offline', () => {
      ++historyRequest;
      if (w === V2.state.wallet) restoreHistory();
    });
    const loadWalletData = async (force = true) => {
      const request = ++historyRequest;
      const base = V2.getApiBase();
      const current = () => request === historyRequest && container.isConnected &&
        w === V2.state.wallet && V2.getApiBase() === base && container.contains(historyStatus);
      if (navigator.onLine === false) {
        V2.state.balance = V2.state.balanceUnits = null;
        paintBalance();
        restoreHistory();
        return;
      }
      void V2.refreshNetwork();
      await V2.refreshBalance(force === true);
      if (!container.isConnected || w !== V2.state.wallet) return;
      paintBalance();
      const burnBadge = container.querySelector('#v2-w-burn-badge');
      if (burnBadge) burnBadge.hidden = !w.is_burned;
      try {
        const res = await V2.apiGet('/api/v1/transactions/' + encodeURIComponent(w.address) + '?limit=500', { force: true, ttl: 0 });
        if (!current()) return;
        const rows = (res.data || res).transactions;
        if (!Array.isArray(rows)) throw new Error('Invalid history response');
        cachedTxs = rows;
        readOnlyHistory = false;
        historyStatus.textContent = '';
        if (!base) {
          try {
            const fields = ['sender', 'receiver', 'tx_type', 'amount', 'timestamp', 'fee', 'status', 'balance_delta_units'];
            const summary = rows.slice(0, 20).map(tx => {
              const a = V2.activity(tx, w.address);
              return { ...Object.fromEntries(fields.filter(k => ['string', 'number'].includes(typeof tx[k])).map(k => [k, tx[k]])),
                fee_mode: (tx.extra_data?.fee_mode ?? tx.fee_mode) === 'sender_pays' ? 'sender_pays' : '',
                is_author_royalty: Boolean(a.royalty), is_creator_follow_reward: Boolean(tx.is_creator_follow_reward),
                royalty_amount: a.royalty ? a.value : null };
            });
            localStorage.setItem(historyKey, JSON.stringify({ time: Date.now(), rows: summary }));
          } catch (_) { /* Private browsing or quota limits must not hide live history. */ }
        }
        paintTxs();
      } catch (_e) {
        if (current()) restoreHistory();
      }
    };

    container.querySelector('#v2-w-eye').addEventListener('click', (ev) => {
      V2.state.hideBalance = !V2.state.hideBalance;
      paintBalance();
    });

    container.querySelectorAll('[data-w-filter]').forEach((btn) => {
      btn.addEventListener('click', () => {
        txFilter = btn.getAttribute('data-w-filter');
        filterChanged();
      });
    });

    container.querySelector('#v2-w-reveal-btn').addEventListener('click', async () => {
      try {
        const pk = await V2.resolvePrivateKey(w);
        if (!pk) throw new Error('Key locked');
        const box = container.querySelector('#v2-w-reveal-box');
        box.hidden = false;
        if (!box || w !== V2.state.wallet || !container.contains(historyStatus)) return;
        box.innerHTML = '<span class="mono" style="font-size:11px;word-break:break-all;"></span><button type="button" class="v2-btn v2-btn-secondary xs">Copy</button>';
        const text = box.querySelector('span');
        text.textContent = pk;
        box.querySelector('button').addEventListener('click', () => V2.copyText(text.textContent, 'Private key copied', { sensitive: true }));
        const hide = () => {
          text.textContent = '';
          if (box.contains(text)) { box.replaceChildren(); box.hidden = true; }
          document.removeEventListener('visibilitychange', hide);
        };
        document.addEventListener('visibilitychange', hide);
        setTimeout(hide, 30000);
      } catch (err) { V2.toast(err.message || 'Unable to unlock key', true); }
    });

    container.querySelector('#v2-w-refresh').addEventListener('click', () => loadWalletData());
    container.querySelector('#v2-w-burn-btn').addEventListener('click', () => {
      V2.openModal('Confirm Permanent Wallet Burn', `
        <form class="v2-stack" id="v2-burn-guard-form">
          <div class="v2-card compact" style="border-color:rgba(239,68,68,0.4);background:rgba(239,68,68,0.08);">
            <div style="font-size:12.5px;color:var(--v2-text);">
              <strong style="color:var(--v2-error);">Irreversible Action:</strong> Burning <span class="mono">${V2.esc(V2.shortAddr(w.address, 10, 8))}</span> permanently closes this wallet on-chain and returns its remaining balance to the protocol treasury.
            </div>
          </div>

          <div class="v2-field" id="v2-burn-secret-wrap">
            <label class="v2-label" for="v2-burn-secret">Enter Wallet Secret Key (64-char Private Key or 12-Word Phrase)</label>
            <textarea class="v2-textarea mono" id="v2-burn-secret" placeholder="Paste your private key or 12-word recovery phrase to verify ownership" style="min-height:68px;" autocomplete="off"></textarea>
            <div id="v2-burn-key-status" style="font-size:11.5px;color:var(--v2-text-muted);">Key is verified locally on your device and never sent to any server.</div>
          </div>

          <label class="v2-row" style="cursor:pointer;font-size:12.5px;color:var(--v2-text-secondary);">
            <input type="checkbox" id="v2-burn-nokey-cb" style="width:16px;height:16px;accent-color:var(--v2-error);">
            <span>I don't have my secret key handy (confirm by typing <strong class="mono">BURN</strong>)</span>
          </label>

          <div class="v2-field" id="v2-burn-word-wrap" hidden>
            <label class="v2-label" for="v2-burn-word">Type <strong class="mono" style="color:var(--v2-error);">BURN</strong> in uppercase to continue</label>
            <input class="v2-input mono" id="v2-burn-word" type="text" placeholder="Type BURN" autocomplete="off">
          </div>

          <button type="submit" class="v2-btn v2-btn-danger block" id="v2-burn-confirm-submit" disabled>
            <span class="material-symbols-outlined">local_fire_department</span>
            <span>Permanently Burn Wallet</span>
          </button>
        </form>
      `);

      const form = document.getElementById('v2-burn-guard-form');
      const secWrap = document.getElementById('v2-burn-secret-wrap');
      const secInp = document.getElementById('v2-burn-secret');
      const keyStatus = document.getElementById('v2-burn-key-status');
      const noKeyCb = document.getElementById('v2-burn-nokey-cb');
      const wordWrap = document.getElementById('v2-burn-word-wrap');
      const wordInp = document.getElementById('v2-burn-word');
      const subBtn = document.getElementById('v2-burn-confirm-submit');

      let verifiedMatch = false;

      const evaluate = () => {
        if (noKeyCb.checked) {
          subBtn.disabled = wordInp.value.trim() !== 'BURN';
          return;
        }
        const raw = secInp.value.trim();
        verifiedMatch = false;
        if (!raw) {
          keyStatus.style.color = 'var(--v2-text-muted)';
          keyStatus.textContent = 'Key is verified locally on your device and never sent to any server.';
          subBtn.disabled = true;
          return;
        }
        try {
          const words = raw.split(/\s+/).filter(Boolean);
          const derived = words.length >= 12
            ? V2.deriveWalletFromMnemonic(raw)
            : V2.deriveWalletFromPrivateKey(raw);
          if (derived && derived.address && derived.address.toLowerCase() === w.address.toLowerCase()) {
            verifiedMatch = true;
            keyStatus.style.color = 'var(--v2-primary)';
            keyStatus.textContent = 'Secret key matches this wallet. You may proceed.';
            subBtn.disabled = false;
          } else {
            keyStatus.style.color = 'var(--v2-error)';
            keyStatus.textContent = 'Secret key does not match this wallet address.';
            subBtn.disabled = true;
          }
        } catch (_e) {
          keyStatus.style.color = 'var(--v2-error)';
          keyStatus.textContent = 'Invalid private key or 12-word phrase format.';
          subBtn.disabled = true;
        }
      };

      noKeyCb.addEventListener('change', () => {
        secWrap.hidden = noKeyCb.checked;
        wordWrap.hidden = !noKeyCb.checked;
        evaluate();
      });
      secInp.addEventListener('input', evaluate);
      wordInp.addEventListener('input', evaluate);

      form.addEventListener('submit', async (ev) => {
        ev.preventDefault();
        if (!noKeyCb.checked && !verifiedMatch) return;
        if (noKeyCb.checked && wordInp.value.trim() !== 'BURN') return;
        subBtn.disabled = true;
        subBtn.textContent = 'Signing & Burning…';
        try {
          const auth = await V2.signAction(`WALLET_BURN:${w.address}:PERMANENT_IRREVERSIBLE_DESTROY`, true);
          const r = await V2.apiPost('/api/v1/wallet/burn', { address: w.address, ...auth });
          if (r.success === false) throw new Error(r.message || 'Burn failed');
          V2.closeModal();
          V2.toast(r.data?.status === 'confirmed' ? 'Wallet permanently closed.' : 'Wallet closure submitted. Awaiting confirmation.');
          await loadWalletData();
        } catch (err) {
          V2.toast(err.message || 'Burn failed', true);
          subBtn.disabled = false;
          subBtn.innerHTML = '<span class="material-symbols-outlined">local_fire_department</span><span>Permanently Burn Wallet</span>';
        }
      });
    });

    await loadWalletData(false);
  };

  /* ── 3. SEND (Non-Custodial Signed TX + Camera QR Scanner + Live 1% Fee) ── */
  V2.readPaymentQr = function readPaymentQr(decoded) {
    const raw = String(decoded || '').trim();
    if (!/^locktrace:/i.test(raw)) return {address:raw, amount:''};
    const [address, query] = raw.slice('locktrace:'.length).split('?');
    const amount = new URLSearchParams(query).get('amount') || '';
    return {
      address: address.trim(),
      amount: Number.isFinite(Number(amount)) && Number(amount) > 0 ? amount : ''
    };
  };

  P.send = async function renderSend(container, opts = {}) {
    container.className = 'v2-container narrow';
    const w = V2.state.wallet;
    if (w) await V2.refreshBalance();
    if (!container.isConnected) return;
    const prefill = (opts && opts.prefillTo) ? String(opts.prefillTo) : '';

    container.innerHTML = `
      <div class="v2-page-head">
        <div>
          <h1 class="v2-page-title">Send BCT</h1>
          <p class="v2-page-sub">Send to any BCT address, <span class="mono">.bct</span> handle, or QR code (3.00 BCT temporary anti-spam minimum).</p>
        </div>
      </div>

      ${!w ? `
        <div class="v2-empty">
          <span class="material-symbols-outlined">lock</span>
          <div class="v2-empty-title">Wallet required to send</div>
          <button type="button" class="v2-btn v2-btn-primary sm" data-nav="create-wallet">Create / Import Wallet</button>
        </div>
      ` : `
        <form class="v2-card v2-stack" id="v2-send-form">
          <div class="v2-field">
            <div class="v2-row between">
              <label class="v2-label" for="v2-send-to">Recipient (BCT Address or name.bct)</label>
              <div class="v2-row" style="gap:6px;">
                <button type="button" class="v2-btn v2-btn-ghost xs" id="v2-send-paste">Paste</button>
                <button type="button" class="v2-btn v2-btn-secondary xs" id="v2-qr-scan-btn">
                  <span class="material-symbols-outlined" style="font-size:15px;">qr_code_scanner</span>
                  <span>Scan QR</span>
                </button>
              </div>
            </div>
            <input class="v2-input mono" id="v2-send-to" type="text" value="${V2.esc(prefill)}" placeholder="BCT... or alice.bct" required autocomplete="off">
            <div id="v2-send-resolved" style="font-size:12px;color:var(--v2-primary);" hidden></div>
            <div id="v2-qr-box" class="v2-card compact v2-stack" hidden>
              <div id="v2-qr-reader" style="width:100%;border-radius:12px;overflow:hidden;"></div>
              <button type="button" class="v2-btn v2-btn-ghost xs" id="v2-qr-stop-btn">Close Camera</button>
            </div>
          </div>

          <div class="v2-field">
            <div class="v2-row between">
              <label class="v2-label" for="v2-send-amt">Amount (BCT · Min 3)</label>
              <span class="mono" style="font-size:11.5px;color:var(--v2-text-muted);">Available: ${V2.balanceDisplay()}</span>
            </div>
            <input class="v2-input lg mono" id="v2-send-amt" inputmode="decimal" type="number" step="0.00000001" max="10000000" min="3" placeholder="0.00" required aria-describedby="v2-send-hint">
            <div class="v2-row wrap" style="margin-top:4px;">
              <button type="button" class="v2-btn v2-btn-secondary xs" data-pct="0.25">25%</button>
              <button type="button" class="v2-btn v2-btn-secondary xs" data-pct="0.50">50%</button>
              <button type="button" class="v2-btn v2-btn-secondary xs" data-pct="0.75">75%</button>
              <button type="button" class="v2-btn v2-btn-secondary xs" data-pct="1">MAX</button>
            </div>
            <div class="v2-callout warn sm" id="v2-send-hint" role="status" hidden>
              <span class="material-symbols-outlined">info</span>
              <div id="v2-send-hint-text"></div>
            </div>
          </div>

          <div class="v2-list-item">
            <span style="font-size:12.5px;color:var(--v2-text-secondary);">Transfer summary</span>
            <span class="mono" id="v2-send-fee-preview" aria-live="polite" style="white-space:pre-line;text-align:right;font-size:12px;font-weight:600;color:var(--v2-primary);">—</span>
          </div>

          <button type="submit" class="v2-btn v2-btn-primary block" id="v2-send-submit">
            <span class="material-symbols-outlined">send</span>
            <span>Sign &amp; Send Transfer</span>
          </button>
        </form>
      `}
    `;

    if (!w) return;

    const toInput = container.querySelector('#v2-send-to');
    const resolvedEl = container.querySelector('#v2-send-resolved');
    const amtInput = container.querySelector('#v2-send-amt');
    let resolvedRecipient = '';
    const recentKey = 'v2.recipients.' + w.address;
    let recent = [];
    try { recent = JSON.parse(localStorage.getItem(recentKey) || '[]').filter(a => /^BCT[0-9a-f]{40}$/i.test(a)); } catch (_) {}
    if (recent.length) {
      const list = document.createElement('datalist');
      list.id = 'recent-recipients';
      recent.forEach(a => list.append(new Option(a, a)));
      toInput.after(list);
      toInput.setAttribute('list', list.id);
    }
    let lookupId = 0;
    let qrScanner = null;
    const setRecipient = value => {
      toInput.value = value;
      toInput.dispatchEvent(new Event('input'));
      resolveTarget().catch(() => {});
    };

    const stopQr = async () => {
      const box = container.querySelector('#v2-qr-box');
      const scanner = qrScanner;
      qrScanner = null;
      if (box) box.hidden = true;
      if (scanner) {
        scanBtn.disabled = true;
        try { await scanner.stop(); } catch (_e) {}
        try { scanner.clear(); } catch (_e) {}
        if (!startingCamera) scanBtn.disabled = false;
      }
    };

    const resolveTarget = async () => {
      const val = toInput.value.trim();
      const id = ++lookupId;
      resolvedEl.hidden = true;
      if (val.toLowerCase().endsWith('.bct')) {
        const res = await V2.apiGet('/api/v1/bns/lookup/' + encodeURIComponent(val), { ttl: 0 });
        const owner = res.data?.owner || res.owner || res.address;
        if (!owner) throw new Error('BNS handle not found: ' + val);
        if (id !== lookupId || val !== toInput.value.trim()) throw new Error('Recipient changed. Review before signing.');
        resolvedEl.textContent = 'Resolved: ' + owner;
        resolvedEl.hidden = false;
        resolvedRecipient = owner;
        updateFee();
        syncLimits();
        return owner;
      }
      return val;
    };

    V2.cleanupPage = stopQr;
    const scanBtn = container.querySelector('#v2-qr-scan-btn');
    const stopBtn = container.querySelector('#v2-qr-stop-btn');
    let startingCamera = false;
    if (stopBtn) stopBtn.addEventListener('click', stopQr);
    if (scanBtn) {
      scanBtn.addEventListener('click', async () => {
        const box = container.querySelector('#v2-qr-box');
        if (!box.hidden) { await stopQr(); return; }
        box.hidden = false;
        startingCamera = true;
        scanBtn.disabled = true;
        try {
          const Html5QrcodeCls = await V2.ensureHtml5Qrcode();
          if (!box.isConnected || box.hidden) return;
          qrScanner = new Html5QrcodeCls('v2-qr-reader');
          const scanner = qrScanner;
          await scanner.start(
            { facingMode: 'environment' },
            { fps: 10, qrbox: (width, height) => {
              const side = Math.min(210, Math.floor(Math.min(width, height) * 0.85));
              return { width: side, height: side };
            } },
            async (decoded) => {
              if (scanner !== qrScanner || !box.isConnected) return;
              const payment = V2.readPaymentQr(decoded);
              // An address-only QR must never inherit a previous payment amount.
              amtInput.value = payment.amount;
              setRecipient(payment.address);
              await stopQr();
              if (box.isConnected) V2.toast('QR code scanned!');
            },
            () => {}
          );
          if (!box.isConnected || scanner !== qrScanner) {
            await scanner.stop();
            scanner.clear();
          }
        } catch (err) {
          if (box.isConnected && !box.hidden) V2.toast(err.message || 'Unable to start camera', true);
          await stopQr();
        } finally {
          startingCamera = false;
          scanBtn.disabled = false;
        }
      });
    }

    const updateFee = () => {
      const val = Number(amtInput.value || 0);
      const fp = container.querySelector('#v2-send-fee-preview');
      if (!fp) return;
      if (!val || val <= 0) { fp.textContent = '—'; return; }
      const { fee, total } = V2.transferQuote(val, resolvedRecipient || toInput.value);
      fp.textContent = 'Recipient: ' + V2.fmtBct(val) + '\nFee: ' + V2.fmtBct(fee) + '\nTotal debit: ' + V2.fmtBct(total);
    };
    const MIN_SEND = 3;
    const sendBtn = container.querySelector('#v2-send-submit');
    const sendBtnLbl = sendBtn.querySelector('span:not(.material-symbols-outlined)');
    const hintBox = container.querySelector('#v2-send-hint');
    const hintText = container.querySelector('#v2-send-hint-text');
    const pctBtns = [...container.querySelectorAll('[data-pct]')];
    // Inline validation: explain limits before the user signs instead of failing afterwards.
    let sending = false;
    const syncLimits = () => {
      const bal = V2.state.balance;
      const to = resolvedRecipient || toInput.value;
      const val = Number(amtInput.value || 0);
      let msg = '';
      let blocked = false;
      if (bal != null && Number.isFinite(Number(bal))) {
        const minTotal = V2.transferQuote(MIN_SEND, to).total;
        const balTxt = V2.state.hideBalance ? 'below this amount' : V2.fmtBct(bal);
        if (Number(bal) < minTotal) {
          blocked = true;
          msg = `The minimum transfer is ${MIN_SEND} BCT plus the network fee (${V2.fmtBct(minTotal)} in total). Your balance is ${balTxt}.`;
        } else if (val > 0 && val < MIN_SEND) {
          msg = `The minimum transfer is ${MIN_SEND} BCT.`;
        } else if (val > 0 && V2.transferQuote(val, to).total > Number(bal)) {
          msg = `Amount plus the network fee (${V2.fmtBct(V2.transferQuote(val, to).total)}) is more than your balance (${balTxt}).`;
        }
      }
      hintBox.hidden = !msg;
      hintText.textContent = msg;
      pctBtns.forEach((b) => { b.disabled = blocked; });
      sendBtn.disabled = sending || blocked || Boolean(msg && val > 0);
      if (sendBtnLbl) sendBtnLbl.textContent = blocked ? `Insufficient balance (min ${MIN_SEND} BCT)` : 'Sign & Send Transfer';
    };
    const balSpan = container.querySelector('[data-active-balance]');
    if (balSpan) new MutationObserver(syncLimits).observe(balSpan, { childList: true, characterData: true, subtree: true });
    toInput.addEventListener('input', () => {
      resolvedRecipient = '';
      ++lookupId;
      resolvedEl.hidden = true;
      updateFee();
      syncLimits();
    });
    amtInput.addEventListener('input', () => { updateFee(); syncLimits(); });
    syncLimits();

    const pasteBtn = container.querySelector('#v2-send-paste');
    if (pasteBtn) {
      pasteBtn.addEventListener('click', async () => {
        try {
          const before = toInput.value;
          const txt = await navigator.clipboard.readText();
          if (txt && toInput.isConnected && toInput.value === before) setRecipient(txt.trim());
        } catch (_e) { V2.toast('Clipboard permission denied', true); }
      });
    }

    container.querySelectorAll('[data-pct]').forEach((btn) => {
      btn.addEventListener('click', () => {
        const pct = Number(btn.getAttribute('data-pct'));
        if (V2.state.balance == null) return V2.toast('Balance unavailable. Refresh before sending.', true);
        const val = V2.transferMax(V2.state.balance * pct, resolvedRecipient || toInput.value);
        amtInput.value = val ? trimAmount(val) : '';
        updateFee();
        syncLimits();
      });
    });

    toInput.addEventListener('blur', () => { resolveTarget().catch(() => {}); });

    container.querySelector('#v2-send-form').addEventListener('submit', async (ev) => {
      ev.preventDefault();
      const amount = Number(amtInput.value);
      if (!Number.isFinite(amount) || amount < 3) {
        V2.toast('Minimum transfer amount is 3.0 BCT.', true);
        return;
      }
      const btn = container.querySelector('#v2-send-submit');
      if (sending) return;
      sending = true;
      btn.disabled = true;
      try {
        const input = toInput.value.trim();
        const base = V2.getApiBase();
        const target = V2.normalizeAddr(await resolveTarget());
        if (w !== V2.state.wallet || !container.isConnected || amount !== Number(amtInput.value)) throw new Error('Transfer changed. Review before signing.');
        if (!target) throw new Error('Enter a valid recipient address.');
        const vault = target === V2.CANONICAL_BRIDGE.BRIDGE_VAULT;
        if (!vault && !/^BCT[0-9a-f]{40}$/i.test(target)) throw new Error('Invalid recipient.');
        if (target === w.address) throw new Error('Choose a different wallet.');
        if (vault && (amount < 15 || amount > 50)) throw new Error('Bridge locks require 15–50 BCT.');
        const amtStr = trimAmount(amount);
        if (Number(amtStr) !== amount) throw new Error('Use up to eight decimal places.');
        const {fee, total, limit} = V2.transferQuote(amount, target);
        if (amount > limit) throw new Error('Amount exceeds the transfer limit.');
        const checkFunds = async () => {
          const balance = await V2.refreshBalance(true);
          if (!balance || V2.getApiBase() !== base || w !== V2.state.wallet || !btn.isConnected ||
              input !== toInput.value.trim() || amount !== Number(amtInput.value)) throw new Error('Transfer changed. Review again.');
          if (balance.balance < total) throw new Error('Insufficient funds including the network fee.');
          return balance.balance;
        };
        const before = await checkFunds();
        if (!await V2.review('Review transfer', [
          ['Network', 'LockTrace MainNet'], ['From', w.address], ['Recipient', input],
          ...(target !== input ? [['Resolved address', target]] : []),
          ['Amount', amtStr + ' BCT'], ['Fee', V2.fmtBct(fee)], ['Total debit', V2.fmtBct(total)],
          ['Remaining', V2.fmtBct(before - total)], ['Finality', 'Transfers cannot be reversed.']
        ])) return;
        if (await checkFunds() !== before || V2.normalizeAddr(await resolveTarget()) !== target) throw new Error('Wallet or recipient changed. Review again.');
        const auth = await V2.signAction(`TX:mainnet:${w.address}:${target}:${amtStr}`, true);
        const res = await V2.apiPost('/api/v1/transaction', {
          sender: w.address,
          receiver: target,
          amount: Number(amtStr),
          ...auth
        });
        if (res.success === false) throw new Error(res.message || 'Transfer failed');
        V2.toast(res.data?.status === 'confirmed' ? 'Transfer confirmed.' : 'Transfer submitted. Check history for confirmation.');
        resolvedRecipient = '';
        if (!vault) {
          try { localStorage.setItem(recentKey, JSON.stringify([target, ...recent.filter(a => a !== target)].slice(0, 8))); } catch (_) {}
        }
        ev.target.reset();
        ++lookupId;
        updateFee();
        resolvedEl.hidden = true;
        await V2.refreshBalance(true);
      } catch (err) {
        V2.toast(err.message || 'Transfer failed', true);
      } finally {
        sending = false;
        syncLimits();
      }
    });
  };

  /* ── 4. CREATE / IMPORT WALLET ── */
  P['create-wallet'] = async function renderCreateWallet(container, opts) {
    container.className = 'v2-container narrow';
    const initialMode = (opts && opts.sub === 'import') ? 'import' : 'create';

    container.innerHTML = `
      <div class="v2-page-head">
        <div>
          <h1 class="v2-page-title">Wallet Setup</h1>
          <p class="v2-page-sub">Keys are generated strictly on your device and encrypted with AES-256-GCM.</p>
        </div>
        <div class="v2-pills v2-morph-tabs" role="tablist">
          <button type="button" class="v2-icon-pill ${initialMode === 'create' ? 'active' : ''}" data-cw-tab="create" aria-label="Create New" title="Create New">
            <span class="material-symbols-outlined">add_circle</span>
            <span class="v2-ip-lbl">Create New</span>
          </button>
          <button type="button" class="v2-icon-pill ${initialMode === 'import' ? 'active' : ''}" data-cw-tab="import" aria-label="Import Wallet" title="Import Wallet">
            <span class="material-symbols-outlined">download</span>
            <span class="v2-ip-lbl">Import</span>
          </button>
        </div>
      </div>

      <section class="v2-card v2-stack" id="v2-cw-create" ${initialMode === 'import' ? 'hidden' : ''}>
        <div class="v2-card-title">12-Word Non-Custodial Wallet</div>
        <p class="v2-page-sub" style="margin:0;">Write down these 12 words in order and store them safely offline.</p>
        <div class="v2-callout warn" role="note">
          <span class="material-symbols-outlined">shield</span>
          <div><strong>These 12 words are the only way to recover this wallet.</strong> Write them on paper in order. Never share them or keep them in screenshots, chats or cloud notes. Nobody, including LockTrace, can restore them for you.</div>
        </div>
        <div class="v2-word-grid is-concealed" id="v2-cw-words" aria-live="polite"></div>
        <button type="button" class="v2-btn v2-btn-secondary sm v2-cw-reveal" id="v2-cw-reveal">
          <span class="material-symbols-outlined">visibility</span>
          <span>Reveal words</span>
        </button>
        <div class="v2-row wrap">
          <button type="button" class="v2-btn v2-btn-secondary sm" id="v2-cw-copy">
            <span class="material-symbols-outlined">content_copy</span>
            <span>Copy Phrase</span>
          </button>
          <button type="button" class="v2-btn v2-btn-ghost sm" id="v2-cw-regen">
            <span class="material-symbols-outlined">refresh</span>
            <span>Regenerate</span>
          </button>
        </div>
        <label class="v2-check" for="v2-cw-ack">
          <input type="checkbox" id="v2-cw-ack">
          <span>I have written down my 12 words in the correct order.</span>
        </label>
        <button type="button" class="v2-btn v2-btn-primary block" id="v2-cw-confirm" disabled>
          <span class="material-symbols-outlined">check_circle</span>
          <span>Create &amp; Register Wallet</span>
        </button>
      </section>

      <form class="v2-card v2-stack" id="v2-cw-import" ${initialMode === 'create' ? 'hidden' : ''}>
        <div class="v2-card-title">Import Existing Wallet</div>
        <p class="v2-page-sub" style="margin:0;">Your recovery phrase or private key stays on your device; only your public address is shared with the network.</p>
        <div class="v2-field">
          <label class="v2-label" for="v2-imp-secret">12-Word Recovery Phrase or 64-Char Private Key</label>
          <textarea class="v2-textarea mono" id="v2-imp-secret" placeholder="word1 word2 word3 ..." required></textarea>
        </div>
        <button type="submit" class="v2-btn v2-btn-primary block" id="v2-imp-submit">
          <span class="material-symbols-outlined">login</span>
          <span>Import Wallet</span>
        </button>
      </form>
    `;

    let previewMnemonic = '';
    const genLocalWords = () => {
      const box = container.querySelector('#v2-cw-words');
      try {
        previewMnemonic = '';
        previewMnemonic = V2.generateMnemonic();
        const words = Array(12).fill('hidden');
        revealBtn.disabled = false;
        box.innerHTML = words.map((w, i) => `<div class="v2-word-pill"><span class="v2-word-num">${i + 1}.</span><span>${V2.esc(w)}</span></div>`).join('');
      } catch (err) {
        revealBtn.disabled = true;
        box.innerHTML = `<div class="v2-word-pill" style="grid-column:1/-1;">${V2.esc(err.message)}</div>`;
      }
    };

    container.querySelectorAll('[data-cw-tab]').forEach((btn) => {
      btn.addEventListener('click', () => {
        const t = btn.getAttribute('data-cw-tab');
        if (t !== 'create') concealWords();
        container.querySelectorAll('[data-cw-tab]').forEach((b) => b.classList.toggle('active', b === btn));
        container.querySelector('#v2-cw-create').hidden = t !== 'create';
        container.querySelector('#v2-cw-import').hidden = t !== 'import';
      });
    });

    container.querySelector('#v2-cw-copy').addEventListener('click', () => {
      if (previewMnemonic && !copyBtn.disabled) V2.copyText(previewMnemonic, '12 words copied', { sensitive: true });
    });
    const wordsBox = container.querySelector('#v2-cw-words');
    const revealBtn = container.querySelector('#v2-cw-reveal');
    const ackBox = container.querySelector('#v2-cw-ack');
    const confirmBtn = container.querySelector('#v2-cw-confirm');
    const regenBtn = container.querySelector('#v2-cw-regen');
    const copyBtn = container.querySelector('#v2-cw-copy');
    let registering = false;
    const syncConfirm = () => {
      const concealed = wordsBox.classList.contains('is-concealed');
      ackBox.disabled = registering || concealed || !previewMnemonic;
      copyBtn.disabled = ackBox.disabled;
      regenBtn.disabled = registering;
      confirmBtn.disabled = ackBox.disabled || !ackBox.checked;
    };
    const concealWords = () => {
      wordsBox.querySelectorAll('.v2-word-pill span:last-child').forEach(el => { el.textContent = 'hidden'; });
      wordsBox.classList.add('is-concealed');
      wordsBox.setAttribute('aria-hidden', 'true');
      revealBtn.hidden = false;
      ackBox.checked = false;
      syncConfirm();
    };
    revealBtn.addEventListener('click', () => {
      if (!previewMnemonic) return;
      const words = previewMnemonic.split(/\s+/);
      wordsBox.querySelectorAll('.v2-word-pill span:last-child').forEach((el, i) => { el.textContent = words[i]; });
      wordsBox.classList.remove('is-concealed');
      wordsBox.removeAttribute('aria-hidden');
      revealBtn.hidden = true;
      syncConfirm();
    });
    ackBox.addEventListener('change', syncConfirm);
    container.querySelector('#v2-cw-regen').addEventListener('click', () => { genLocalWords(); concealWords(); });

    container.querySelector('#v2-cw-confirm').addEventListener('click', async () => {
      const btn = container.querySelector('#v2-cw-confirm');
      if (btn.disabled || registering) return;
      registering = true;
      syncConfirm();
      btn.textContent = 'Solving verification…';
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
        if (res.success === false) throw new Error(res.message || 'Wallet creation failed');
        await V2.saveWallet(derived, true);
        V2.toast('Wallet created & encrypted locally!');
        V2.navigate('wallet');
      } catch (err) {
        V2.toast(err.message || 'Wallet creation failed', true);
      } finally {
        registering = false;
        syncConfirm();
        btn.innerHTML = '<span class="material-symbols-outlined">check_circle</span><span>Create &amp; Register Wallet</span>';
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
        const derived = isMnemonic ? V2.deriveWalletFromMnemonic(secret) : V2.deriveWalletFromPrivateKey(secret);
        const res = await V2.apiPost('/api/v1/wallet/import', {
          address: derived.address,
          public_key: derived.public_key
        });
        if (res.success === false) throw new Error(res.message || 'Import failed');
        await V2.saveWallet(derived, true);
        V2.toast('Wallet imported & encrypted locally!');
        V2.navigate('wallet');
      } catch (err) {
        V2.toast(err.message || 'Import failed', true);
      } finally {
        btn.disabled = false;
      }
    });

    concealWords();
    genLocalWords();
  };

  /* ── 5. SPACE (Compact Header, Expandable Icon Pills, #Tag Composer + Right Publish) ── */
  V2.postPreview = function postPreview(text) {
    const match = String(text).match(/(?:^|\s)https:\/\/[^\s<>"']{1,2048}(?=\s|$)/i);
    if (!match) return '';
    try {
      const url = new URL(match[0].trim().replace(/[.,!?;]+$/,''));
      if (url.protocol !== 'https:' || url.username || url.password) return '';
      return '<a class="v2-link-preview" target="_blank" rel="noopener noreferrer nofollow ugc" href="' +
        V2.esc(url.href) + '"><strong>' + V2.esc(url.host) + ' ↗</strong><small>' +
        V2.esc(url.pathname.slice(0,100)) + '</small></a>';
    } catch (_) { return ''; }
  };

  const reelsPrefKey = 'v2.space.reels';
  function prefersReels() {
    try {
      const saved = localStorage.getItem(reelsPrefKey);
      if (saved === '1' || saved === '0') return saved === '1';
    } catch (_) {}
    return !(window.matchMedia && window.matchMedia('(min-width: 961px)').matches);
  }

  const reelUniqueBg = (postId, authorAddr) => {
    const seed = String(postId || '') + '::' + String(authorAddr || '').toLowerCase();
    let h1 = 2166136261 >>> 0;
    let h2 = 3735928559 >>> 0;
    for (let i = 0; i < seed.length; i++) {
      const c = seed.charCodeAt(i);
      h1 = Math.imul(h1 ^ c, 16777619) >>> 0;
      h2 = Math.imul(h2 ^ (c + i * 31), 2246822519) >>> 0;
    }
    h1 = (h1 ^ (h1 >>> 16)) >>> 0;
    h2 = (h2 ^ (h2 >>> 15)) >>> 0;
    const hue1 = h1 % 360;
    const sat1 = 58 + ((h1 >>> 9) % 24);
    const lit1 = 44 + ((h1 >>> 15) % 12);
    const x1 = 12 + ((h1 >>> 20) % 76);
    const y1 = 8 + ((h1 >>> 26) % 34);
    const hue2 = (hue1 + 52 + (h2 % 210)) % 360;
    const sat2 = 52 + ((h2 >>> 8) % 24);
    const lit2 = 38 + ((h2 >>> 14) % 12);
    const x2 = 12 + ((h2 >>> 19) % 76);
    const y2 = 58 + ((h2 >>> 25) % 34);
    const angle = 140 + ((h1 ^ h2) % 70);
    return `radial-gradient(125% 92% at ${x1}% ${y1}%, hsla(${hue1}, ${sat1}%, ${lit1}%, 0.30), transparent 58%), radial-gradient(110% 85% at ${x2}% ${y2}%, hsla(${hue2}, ${sat2}%, ${lit2}%, 0.22), transparent 62%), linear-gradient(${angle}deg, hsl(${hue1}, 24%, 9%) 0%, hsl(${hue2}, 20%, 5%) 100%)`;
  };
  const postBody = text => String(text).split(/([#@$][\p{L}\p{N}_.-]+)/gu).map((token, i) =>
    i % 2 ? '<button type="button" class="v2-chip" data-filter-tag="' + V2.esc(token) + '">' + V2.esc(token) + '</button>' : V2.esc(token)).join('');

  async function addIdentity(host, w, triggerBtn) {
    if (!host || !w) return;
    try {
      const result = await V2.apiGet('/api/v1/bns/lookup/' + encodeURIComponent(w.address), {force:true,ttl:0});
      const names = result.data?.owned_names;
      if (!names?.length || w !== V2.state.wallet || !host.isConnected) return;
      const select = document.createElement('select');
      select.className = 'v2-input';
      select.setAttribute('aria-label', 'Publish as');
      select.add(new Option('Default identity', ''));
      for (const name of names) select.add(new Option('@' + name, name));
      host.append(select);
      const primary = document.createElement('button');
      primary.type = 'button';
      primary.className = 'v2-btn v2-btn-secondary xs';
      primary.textContent = 'Set primary';
      primary.disabled = true;
      select.addEventListener('change', () => {
        primary.disabled = !select.value;
        if (triggerBtn) {
          const lbl = triggerBtn.querySelector('[data-id-label]');
          if (lbl) lbl.textContent = select.value ? ('@' + select.value) : (w.primary_bns || V2.shortAddr(w.address));
        }
      });
      if (triggerBtn) {
        triggerBtn.classList.add('v2-id-switchable');
        triggerBtn.setAttribute('aria-expanded', 'false');
        const chev = triggerBtn.querySelector('[data-id-chev]');
        if (chev) chev.hidden = false;
        triggerBtn.addEventListener('click', (ev) => {
          ev.preventDefault();
          ev.stopPropagation();
          host.hidden = !host.hidden;
          triggerBtn.setAttribute('aria-expanded', host.hidden ? 'false' : 'true');
        });
      }
      primary.addEventListener('click', async () => {
        const name = select.value;
        primary.disabled = true;
        try {
          if (!await V2.review('Set primary handle', [['Name',name],['Wallet',w.address]]) || w !== V2.state.wallet) return;
          const auth = await V2.signAction(`BNS_SET_PRIMARY:${name}:${w.address}`, true);
          await V2.apiPost('/api/v1/bns/set-primary', {name,owner:w.address,...auth});
          V2.toast('Primary handle request submitted.');
        } catch (e) { V2.toast(e.message,true); }
        finally { primary.disabled = !select.value; }
      });
      host.append(primary);
    } catch (_) { host.textContent = 'Custom identities unavailable.'; }
  }

  P.space = async function renderSpace(container, opts = {}) {
    container.className = 'v2-container narrow';
    const w = V2.state.wallet;
    let currentSort = 'for_you';
    const composerTags = [];

    const myAvHtml = (w && V2.safeAvatarUrl(w.avatar_url))
      ? `<img src="${V2.esc(V2.safeAvatarUrl(w.avatar_url))}" alt="">`
      : `<span style="font-weight:700;font-size:12px;">${V2.esc(w ? (w.primary_bns || w.address.slice(3)).slice(0, 2).toUpperCase() : 'LT')}</span>`;
    const myAvBg = (w && w.avatar_bg) || 'var(--v2-surface-high)';

    container.innerHTML = `
      <div class="v2-page-head v2-space-head">
        <div class="v2-space-title-row">
          <div style="min-width:0;">
            <h1 class="v2-page-title">Space</h1>
            <p class="v2-page-sub">On-chain social stream · 20% creator royalties</p>
          </div>
          <div class="v2-space-right-tools">
            <button type="button" class="v2-btn v2-btn-primary xs" id="v2-space-new-post-btn" aria-label="New Space Post" title="New Post or Photo" style="gap:4px;">
              <span class="material-symbols-outlined" style="font-size:16px;">edit_square</span>
              <span>Post</span>
            </button>
            <button type="button" class="v2-icon-btn xs" id="v2-space-search-btn" aria-label="Search Space" title="Search Space">
              <span class="material-symbols-outlined" style="font-size:18px;">search</span>
            </button>
            <button type="button" class="v2-reels-tab-btn active" id="v2-space-reels-toggle" aria-label="Toggle Reels Mode" aria-pressed="true" title="Toggle Reels Mode">
              <span class="material-symbols-outlined" style="font-size:18px;">smart_display</span>
              <span>Reels</span>
            </button>
          </div>
        </div>
        <div class="v2-space-topbar">
          <div class="v2-pills v2-morph-tabs" role="tablist">
            <button type="button" class="v2-icon-pill active" data-sp-tab="for_you" aria-label="For You" title="For You">
              <span class="material-symbols-outlined">auto_awesome</span>
              <span class="v2-ip-lbl">For You</span>
            </button>
            <button type="button" class="v2-icon-pill" data-sp-tab="latest" aria-label="Latest" title="Latest">
              <span class="material-symbols-outlined">schedule</span>
              <span class="v2-ip-lbl">Latest</span>
            </button>
            <button type="button" class="v2-icon-pill" data-sp-tab="mine" aria-label="My Posts" title="My Posts">
              <span class="material-symbols-outlined">person</span>
              <span class="v2-ip-lbl">My Posts</span>
            </button>
            <button type="button" class="v2-icon-pill" data-sp-tab="tags" aria-label="Trending" title="Trending">
              <span class="material-symbols-outlined">local_fire_department</span>
              <span class="v2-ip-lbl">Trending</span>
            </button>
          </div>
        </div>
      </div>

      <form class="v2-card compact v2-row" id="v2-space-search-bar" hidden style="gap:8px;flex-wrap:wrap;">
        <span class="material-symbols-outlined" style="font-size:18px;color:var(--v2-text-muted);">search</span>
        <input class="v2-input" id="v2-space-search-input" type="search" maxlength="120" aria-label="Search public posts" placeholder="Search posts or #tags…" autocomplete="off" style="flex:1;min-width:0;padding:7px 10px;">
        <button type="button" class="v2-icon-btn xs" id="v2-space-search-clear" aria-label="Clear all filters" title="Clear all filters">
          <span class="material-symbols-outlined" style="font-size:16px;">close</span>
        </button>
        ${rangeFields('space')}
        <div class="v2-search-footer">
          <small>Search terms are sent to your node.</small>
          <button class="v2-btn v2-btn-primary sm" type="submit">Search</button>
        </div>
      </form>

      ${w ? `
        <form class="v2-composer" id="v2-space-compose" hidden>
          <div class="v2-row between">
            <div class="v2-row" style="gap:10px;min-width:0;">
              <button type="button" data-nav="profile" aria-label="Open profile" style="background:none;border:none;color:inherit;cursor:pointer;padding:0;flex-shrink:0;">
                <span class="v2-avatar" style="width:36px;height:36px;background:${V2.esc(myAvBg)};">${myAvHtml}</span>
              </button>
              <div style="text-align:left;min-width:0;">
                <button type="button" class="v2-id-trigger" id="v2-space-id-trigger" title="Tap name to switch identity">
                  <span class="v2-truncate" data-id-label>${V2.esc(w.primary_bns || V2.shortAddr(w.address))}</span>
                  <span class="material-symbols-outlined v2-id-chev" data-id-chev hidden>unfold_more</span>
                </button>
                <div style="font-size:11px;color:var(--v2-text-muted);" id="v2-space-compose-sub">0.10 BCT · On-chain</div>
              </div>
            </div>
            <span class="mono" id="v2-space-char" style="font-size:11.5px;color:var(--v2-text-muted);">0 / 280</span>
          </div>
          <div class="v2-row" id="post-identity" hidden></div>
          <textarea class="v2-composer-textarea" id="v2-space-text" maxlength="560" placeholder="Share a thought or photo on LockTrace…"></textarea>
          <input type="file" id="v2-sp-photo-file" class="v2-sr-file" accept="image/*">
          <div class="v2-photo-studio" id="v2-sp-photo-preview" hidden>
            <div class="v2-row between wrap" style="gap:6px;">
              <div class="v2-ps-mode-seg" id="v2-sp-prev-mode" role="tablist" aria-label="Preview mode">
                <button type="button" class="active" data-prev-mode="feed">Feed Preview</button>
                <button type="button" data-prev-mode="reels">Reels Preview</button>
              </div>
              <button type="button" class="v2-btn v2-btn-ghost xs" id="v2-sp-photo-remove" aria-label="Remove photo">
                <span class="material-symbols-outlined" style="font-size:15px;">close</span>
                <span>Remove</span>
              </button>
            </div>
            <div class="v2-ps-stage" id="v2-sp-stage">
              <img id="v2-sp-photo-preview-img" alt="Attached photo preview">
              <div class="v2-ps-reel-overlay" id="v2-sp-reel-overlay" hidden>
                <div class="v2-ps-reel-cap" id="v2-sp-reel-cap"></div>
                <div class="v2-ps-reel-author">${V2.esc(w ? (w.primary_bns || V2.shortAddr(w.address)) : 'BETA-GUEST')} · BETA</div>
              </div>
            </div>
            <div class="v2-ps-tiers" id="v2-sp-photo-tiers" role="radiogroup" aria-label="Quality and fee tier">
              <button type="button" class="v2-ps-tier active" data-sp-tier="tier_60" data-sp-budget="61440" data-sp-fee="25">
                <span class="v2-ps-tier-top"><strong>60 KB</strong><em>Compact</em></span>
                <span class="v2-ps-tier-fee mono">25 BCT · 0 BETA</span>
              </button>
              <button type="button" class="v2-ps-tier" data-sp-tier="tier_120" data-sp-budget="122880" data-sp-fee="150">
                <span class="v2-ps-tier-top"><strong>120 KB</strong><em>Standard</em></span>
                <span class="v2-ps-tier-fee mono">150 BCT · 0 BETA</span>
              </button>
              <button type="button" class="v2-ps-tier" data-sp-tier="tier_256" data-sp-budget="262144" data-sp-fee="1000">
                <span class="v2-ps-tier-top"><strong>256 KB</strong><em>High</em></span>
                <span class="v2-ps-tier-fee mono">1000 BCT · 0 BETA</span>
              </button>
            </div>
            <div class="v2-ps-stat-line mono" id="v2-sp-photo-pill">Compressing…</div>
          </div>
          <div class="v2-row wrap" id="v2-space-selected-tags" hidden></div>
          <div class="v2-row" id="v2-space-tag-drawer" hidden style="gap:6px;">
            <input class="v2-input mono" id="v2-space-tag-input" type="text" maxlength="24" placeholder="Type tag (e.g. LockTrace)" style="flex:1;padding:7px 10px;font-size:16px;">
            <button type="button" class="v2-btn v2-btn-secondary xs" id="v2-space-tag-add">Add</button>
          </div>
          <div class="v2-composer-bar">
            <div class="v2-row wrap" style="gap:6px;">
              <label class="v2-icon-btn xs v2-compose-photo-ico" for="v2-sp-photo-file" id="v2-space-compose-photo-btn" aria-label="Attach photo (BETA)" title="Attach Photo (BETA)">
                <span class="material-symbols-outlined" style="font-size:19px;">image</span>
              </label>
              <button type="button" class="v2-tag-chip" id="v2-space-hash-btn" style="color:var(--v2-primary);border-color:var(--v2-outline-variant);"># Tag</button>
              <button type="button" class="v2-tag-chip" data-insert-tag="$BCT">$BCT</button>
              <button type="button" class="v2-tag-chip" data-insert-tag="#LockTrace">#LockTrace</button>
            </div>
            <button type="submit" class="v2-btn v2-btn-primary v2-compose-send-icon" id="v2-space-post-btn" aria-label="Publish" title="Publish" style="margin-left:auto;">
              <span class="material-symbols-outlined" style="font-size:19px;" id="v2-space-post-ico">send</span>
            </button>
          </div>
        </form>
      ` : ''}

      <div id="v2-space-filter-bar" hidden></div>
      <div class="v2-stack" id="v2-space-content">${V2.skeletonRows(4)}</div>
    `;

    const contentEl = container.querySelector('#v2-space-content');
    const filterBar = container.querySelector('#v2-space-filter-bar');
    // Reels is the default on phones; desktop opens the feed with the composer. A user's choice is remembered.
    let reelsMode = prefersReels();
    let disposeReels;

    let feedObserver;
    let tabGeneration = 0;
    const betaPhotoUrls = new Set();
    let betaAbort = null;
    function cleanupTab() {
      ++tabGeneration;
      if (betaAbort) { try { betaAbort.abort(); } catch (_) {} betaAbort = null; }
      betaPhotoUrls.forEach((u) => { try { URL.revokeObjectURL(u); } catch (_) {} });
      betaPhotoUrls.clear();
      feedObserver?.disconnect();
      disposeReels?.();
    }
    V2.cleanupPage = cleanupTab;
    let activeTab = 'for_you';
    let activeTagFilter = opts.tag || '';
    let searchQuery = '', searchAuthor = '';
    const filteredFeed = () => Boolean(searchQuery || activeTagFilter ||
      (currentSort !== 'mine' && searchAuthor) || Number.isFinite(fromDate) || Number.isFinite(toDate));

    let fromDate = NaN, toDate = NaN;

    const PAGE_SIZE = 30;

    const fetchFeedPage = async (offset, tagFilter, limitOverride) => {
      const params = new URLSearchParams();
      params.set('limit', String(limitOverride || PAGE_SIZE));
      if (searchQuery) params.set('q', searchQuery);
      if (Number.isFinite(fromDate)) params.set('from_ts', String(fromDate / 1000));
      if (Number.isFinite(toDate)) params.set('to_ts', String(toDate / 1000));
      params.set('offset', String(offset || 0));
      const rank = feedOptions.querySelector('[name=rank]').value;
      params.set('feed_type', currentSort === 'latest' ? 'latest' : rank);
      const author = searchAuthor;
      if (author && currentSort !== 'mine') params.set('author',author.replace(/^@/,''));
      if (tagFilter) params.set('tag', tagFilter);
      if (currentSort === 'mine' && w && w.address) params.set('author', w.address);
      const res = await V2.apiGet('/api/v1/space/feed?' + params.toString(), { force: true, ttl: 0 });
      const data = (res && res.data) || res || {};
      if ((searchQuery || Number.isFinite(fromDate) || Number.isFinite(toDate)) && !data.search_supported) throw new Error('Node does not support global search.');
      const rawPosts = Array.isArray(data.posts) ? data.posts : V2.unwrapList(res, 'posts');
      const total = typeof data.total === 'number' ? data.total : rawPosts.length;
      const hasMore = typeof data.has_more === 'boolean' ? data.has_more : ((offset + rawPosts.length) < total);
      return { posts: rawPosts, total, hasMore };
    };

    const fetchBetaPhotoPosts = async (tagFilter) => {
      if (!V2.photoBeta || typeof V2.photoBeta.fetchItems !== 'function') return [];
      if (Number.isFinite(fromDate) || Number.isFinite(toDate)) return [];
      if (betaAbort) { try { betaAbort.abort(); } catch (_) {} }
      betaAbort = new AbortController();
      const rawItems = await V2.photoBeta.fetchItems(15, betaAbort.signal);
      if (!Array.isArray(rawItems) || !rawItems.length) return [];
      const cleanTag = String(tagFilter || '').trim().toLowerCase();
      const cleanQuery = String(searchQuery || '').trim().toLowerCase();
      const myAddr = (w && w.address) ? w.address.toLowerCase() : '';
      return rawItems
        .filter((it) => {
          if (!it || !it.media_id) return false;
          const itAuthor = String(it.author || '').toLowerCase();
          if (currentSort === 'mine' && (!myAddr || itAuthor !== myAddr)) return false;
          if (cleanTag && cleanTag !== '$' && cleanTag !== '@') {
            const tags = Array.isArray(it.tags) ? it.tags.map((t) => String(t).toLowerCase()) : [];
            const cap = String(it.caption || '').toLowerCase();
            const needle = cleanTag.startsWith('#') ? cleanTag : ('#' + cleanTag);
            if (!tags.includes(needle) && !cap.includes(cleanTag)) return false;
          }
          if (cleanQuery) {
            const hay = `${it.caption || ''} ${(it.tags || []).join(' ')} ${it.author || ''}`.toLowerCase();
            if (!hay.includes(cleanQuery)) return false;
          }
          return true;
        })
        .map((it) => ({
          _isBetaPhoto: true,
          id: 'beta-photo-' + it.media_id,
          media_id: it.media_id,
          author: it.author || 'BETA-GUEST',
          caption: it.caption || '',
          tags: Array.isArray(it.tags) ? it.tags : [],
          codec: it.codec || 'jpeg',
          width: it.width || 0,
          height: it.height || 0,
          envelope_bytes: it.envelope_bytes || 0,
          savings_pct: it.savings_pct || 0,
          tier_id: it.tier_id || 'tier_60',
          timestamp: it.created_at || 0,
          created_at: it.created_at || 0,
          _rawBeta: it,
        }));
    };

    const mergeWithBetaPhotos = (spacePosts, betaPosts) => {
      if (!betaPosts || !betaPosts.length) return spacePosts;
      if (currentSort === 'latest') {
        return [...betaPosts, ...spacePosts].sort((a, b) => Number(b.timestamp || b.created_at || 0) - Number(a.timestamp || a.created_at || 0));
      }
      // For You / My Posts: place newest BETA photo near top and interleave cleanly
      const out = [];
      let bi = 0;
      if (betaPosts.length) out.push(betaPosts[bi++]);
      for (let i = 0; i < spacePosts.length; i++) {
        out.push(spacePosts[i]);
        if (bi < betaPosts.length && (i === 1 || (i > 1 && i % 4 === 1))) {
          out.push(betaPosts[bi++]);
        }
      }
      while (bi < betaPosts.length) out.push(betaPosts[bi++]);
      return out;
    };

    const renderFeedCardHtml = (p) => {
      if (p && p._isBetaPhoto) {
        const isWalletAuthor = Boolean(p.author && p.author.startsWith('BCT'));
        const authorLabel = isWalletAuthor ? V2.shortAddr(p.author) : (p.author || 'BETA-GUEST');
        const initials = isWalletAuthor ? p.author.slice(3, 5).toUpperCase() : 'LT';
        const kbLabel = V2.photoBeta ? V2.photoBeta.fmtKB(p.envelope_bytes) : `${Math.round((p.envelope_bytes || 0) / 1024)} KB`;
        const tagsHtml = p.tags && p.tags.length
          ? `<div class="v2-space-photo-tags">${p.tags.map((t) => `<button type="button" class="v2-tag-chip" data-filter-tag="${V2.esc(t)}">${V2.esc(t)}</button>`).join('')}</div>`
          : '';
        const feedInlineTags = (p.tags && p.tags.length)
          ? p.tags.filter((t) => !(p.caption || '').toLowerCase().includes(String(t).toLowerCase())).join(' ')
          : '';
        const feedOverlayText = [p.caption || '', feedInlineTags].filter(Boolean).join(' ').trim();
        return `
          <article class="v2-post v2-post-media">
            <div class="v2-row between v2-media-hideable">
              <div class="v2-row" style="min-width:0;gap:10px;">
                <span class="v2-avatar" style="background:var(--v2-surface-high);font-weight:700;">${V2.esc(initials)}</span>
                <div style="min-width:0;">
                  <div class="v2-row" style="gap:6px;">
                    <span class="v2-truncate" style="font-weight:600;font-size:14px;">${V2.esc(authorLabel)}</span>
                    <span class="v2-media-beta-tag">BETA</span>
                  </div>
                  <div style="font-size:11.5px;color:var(--v2-text-muted);">${V2.esc(V2.timeAgo(p.created_at))} · <span class="mono">${V2.esc(kbLabel)}</span></div>
                </div>
              </div>
            </div>
            <div class="v2-space-media-card" data-beta-media-id="${V2.esc(p.media_id)}" data-beta-alt="${V2.esc(p.caption || 'LockTrace photo')}" data-toggle-photo-clean="1" title="Tap photo for pure photo view">
              <div class="v2-pb-img-loading">Loading photo…</div>
              ${feedOverlayText ? `<div class="v2-feed-photo-overlay v2-media-hideable" data-toggle-feed-text-focus="1" role="button" tabindex="0" title="Tap text to read cleanly without photo"><div class="v2-feed-photo-overlay-text">${postBody(feedOverlayText)}</div></div>` : ''}
            </div>
            <div class="v2-post-actions between wrap v2-media-hideable">
              <div class="v2-row" style="gap:6px;">
                <button type="button" class="v2-btn v2-btn-ghost xs" data-beta-social="comment" data-beta-mid="${V2.esc(p.media_id)}" title="Comments (BETA preview)">
                  <span class="material-symbols-outlined" style="font-size:16px;">chat_bubble</span>
                  <span>0</span>
                </button>
                <button type="button" class="v2-like-pill" data-beta-social="like" data-beta-mid="${V2.esc(p.media_id)}" aria-pressed="false" title="Like (BETA preview)">
                  <span class="material-symbols-outlined">favorite</span>
                  <span data-beta-like-cnt>0</span>
                </button>
              </div>
              <div class="v2-row" style="gap:4px;">
                ${isWalletAuthor && (!w || p.author.toLowerCase() !== w.address.toLowerCase()) ? `
                  <button type="button" class="v2-icon-btn xs" data-tip-addr="${V2.esc(p.author)}" data-tip-label="${V2.esc(authorLabel)}" aria-label="Tip Creator" title="Tip Creator">
                    <span class="material-symbols-outlined" style="font-size:16px;color:var(--v2-primary);">payments</span>
                  </button>
                ` : `
                  <button type="button" class="v2-icon-btn xs" data-beta-social="tip" data-beta-mid="${V2.esc(p.media_id)}" aria-label="Tip (BETA)" title="Tip Creator (BETA)">
                    <span class="material-symbols-outlined" style="font-size:16px;color:var(--v2-primary);">payments</span>
                  </button>
                `}
                <button type="button" class="v2-icon-btn xs" data-share-hash="space" data-share-title="LockTrace Photo (BETA)" data-share-text="${V2.esc((p.caption || 'LockTrace BETA Photo').slice(0, 100))}" aria-label="Share" title="Share">
                  <span class="material-symbols-outlined" style="font-size:16px;">share</span>
                </button>
              </div>
            </div>
          </article>
        `;
      }
      const author = p.author_bns || p.author_name || V2.shortAddr(p.author || p.address);
      const pid = p.id || p.post_id || '';
      const authorAddr = p.author || p.address || '';
      const avUrl = V2.safeAvatarUrl(p.avatar_url || (p.author_avatar && p.author_avatar.image_url) || '');
      const avBg = (p.author_avatar && p.author_avatar.bg_color) || 'var(--v2-surface-high)';
      const avatarHtml = avUrl
        ? `<img src="${V2.esc(avUrl)}" alt="" loading="lazy">`
        : `<span>${V2.esc(String(author).slice(0, 2).toUpperCase())}</span>`;
      const likeCnt = p.likes_count ?? (Array.isArray(p.likes) ? p.likes.length : (p.likes || 0));
      const commentCnt = p.comments_count ?? p.comment_count ?? (Array.isArray(p.comments) ? p.comments.length : 0);
      const earned = Number(p.author_earnings || 0);
      const royaltyOwner = p.royalty_owner || authorAddr;
      const isRoyaltyOwner = Boolean(w && royaltyOwner && royaltyOwner.toLowerCase() === w.address.toLowerCase());
      const remTransfers = p.royalty_transfers_remaining_year ?? 3;
      const isLiked = Boolean(
        (V2.state.likedIds && V2.state.likedIds.has('post:' + pid))
        || (w && V2.hasAddress && V2.hasAddress(p.likes, w.address))
      );
      return `
        <article class="v2-post">
          <div class="v2-row between">
            <button type="button" class="v2-row" data-open-profile="${V2.esc(authorAddr)}" style="background:none;border:none;color:inherit;cursor:pointer;padding:0;text-align:left;min-width:0;">
              <span class="v2-avatar" style="background:${V2.esc(avBg)};">${avatarHtml}</span>
              <div style="min-width:0;">
                <div class="v2-row" style="gap:5px;">
                  <span class="v2-truncate" style="font-weight:600;font-size:14px;">${V2.esc(author)}</span>
                  ${p.author_is_validator ? `<span class="v2-chip ok" style="font-size:10px;padding:1px 6px;">Validator</span>` : ''}
                </div>
                <div style="font-size:11.5px;color:var(--v2-text-muted);">${V2.esc(V2.timeAgo(p.timestamp || p.created_at))}</div>
              </div>
            </button>
            ${earned > 0 ? `
              <span class="v2-earn-chip mono" title="Creator Earnings">
                <span class="material-symbols-outlined">toll</span>
                <span>+${V2.esc(V2.fmtNum(earned, 4))} BCT</span>
              </span>
            ` : ''}
          </div>
          <div class="v2-post-body clickable" data-open-post="${V2.esc(pid)}" style="cursor:pointer;">${postBody(p.content || p.text || '')}</div>${V2.postPreview(p.content || p.text)}
          <div class="v2-post-actions between wrap">
            <div class="v2-row" style="gap:6px;">
              <button type="button" class="v2-btn v2-btn-ghost xs" data-open-post="${V2.esc(pid)}" title="View Post & Comments">
                <span class="material-symbols-outlined" style="font-size:16px;">chat_bubble</span>
                <span>${V2.esc(commentCnt)}</span>
              </button>
              <button type="button" class="v2-like-pill ${isLiked ? 'v2-liked' : ''}" data-like-post="${V2.esc(pid)}" aria-pressed="${isLiked}" aria-label="Like post for 0.01 BCT" title="Like Post">
                <span class="material-symbols-outlined">favorite</span>
                <span data-like-cnt>${V2.esc(likeCnt)}</span>
              </button>
            </div>
            <div class="v2-row" style="gap:4px;">
              <button type="button" class="v2-icon-btn xs" data-open-post="${V2.esc(pid)}" data-history aria-label="Post history" title="Post history"><span class="material-symbols-outlined">history</span></button>
              ${(!w || royaltyOwner.toLowerCase() !== w.address.toLowerCase()) ? `
                <button type="button" class="v2-icon-btn xs" data-tip-addr="${V2.esc(royaltyOwner)}" data-tip-label="${V2.esc(author)}" aria-label="Tip Creator" title="Tip Creator">
                  <span class="material-symbols-outlined" style="font-size:16px;color:var(--v2-primary);">payments</span>
                </button>
              ` : ''}
              ${isRoyaltyOwner ? `
                <button type="button" class="v2-icon-btn xs" data-transfer-asset="${V2.esc(pid)}" data-transfer-type="post_royalty" data-transfer-title="Post ${V2.esc(pid)}" data-transfer-meta="Earned: ${V2.esc(V2.fmtNum(earned, 4))} BCT · ${V2.esc(remTransfers)}/${V2.esc(p.royalty_transfers_max_year ?? '—')} transfers left this year" aria-label="Transfer Content Rights" title="Transfer Royalty Rights">
                  <span class="material-symbols-outlined" style="font-size:16px;">swap_horiz</span>
                </button>
              ` : ''}
              <button type="button" class="v2-icon-btn xs" data-share-hash="post/${V2.esc(pid)}" data-share-title="LockTrace Space Post" data-share-text="${V2.esc((p.content || '').slice(0, 100))}" aria-label="Share Post" title="Share Post">
                <span class="material-symbols-outlined" style="font-size:16px;">share</span>
              </button>
            </div>
          </div>
        </article>
      `;
    };

    // Search stays local. Let the reader continue past a page with no matches.
    const continueSearch = (offset, load) => {
      contentEl.innerHTML = '<div class="v2-empty"><div class="v2-empty-title">No matches on this page</div>' +
        '<button type="button" class="v2-btn v2-btn-soft sm">Search older posts</button></div>';
      contentEl.querySelector('button').addEventListener('click', () => load(offset), { once: true });
    };

    const loadFeed = async (tagFilter = '', start = 0) => {
      const generation = tabGeneration;
      contentEl.innerHTML = V2.skeletonRows(4);
      if (currentSort === 'mine' && !w) {
        contentEl.innerHTML = `<div class="v2-empty"><span class="material-symbols-outlined">person</span><div class="v2-empty-title">Connect a wallet</div><div class="v2-empty-desc">Connect your wallet to view your own posts.</div></div>`;
        return;
      }
      try {
        let offset = 0;
        let hasMore = false;
        let loadingMore = false;
        const [first, betaPosts] = await Promise.all([
          fetchFeedPage(start, tagFilter),
          start === 0 ? fetchBetaPhotoPosts(tagFilter) : Promise.resolve([]),
        ]);
        if (generation !== tabGeneration) return;
        offset = start + first.posts.length;
        hasMore = first.hasMore;
        const initialPosts = start === 0 ? mergeWithBetaPhotos(first.posts, betaPosts) : first.posts;
        if (!initialPosts.length) {
          if (hasMore && first.posts.length) return continueSearch(offset, n => loadFeed(tagFilter, n));
          contentEl.innerHTML = `<div class="v2-empty"><span class="material-symbols-outlined">forum</span><div class="v2-empty-title">No posts found</div></div>`;
          return;
        }
        contentEl.innerHTML = `
          <div class="v2-stack" id="v2-feed-list">${initialPosts.map(renderFeedCardHtml).join('')}</div>
          <div id="v2-feed-sentinel" style="padding:8px 0;text-align:center;" ${hasMore ? '' : 'hidden'}>
            <button type="button" class="v2-btn v2-btn-soft sm" id="v2-feed-load-more">Load More Posts</button>
          </div>
        `;
        if (V2.photoBeta && betaPosts.length) {
          V2.photoBeta.hydrateImages(contentEl, betaPhotoUrls, betaAbort ? betaAbort.signal : undefined);
        }
        const listEl = contentEl.querySelector('#v2-feed-list');
        const sentinelEl = contentEl.querySelector('#v2-feed-sentinel');
        const moreBtn = contentEl.querySelector('#v2-feed-load-more');

        const loadMoreFeed = async () => {
          if (!hasMore || loadingMore || !document.body.contains(listEl)) return;
          loadingMore = true;
          if (moreBtn) { moreBtn.disabled = true; moreBtn.textContent = 'Loading…'; }
          try {
            const next = await fetchFeedPage(offset, tagFilter);
            if (generation !== tabGeneration) return;
            offset += next.posts.length;
            hasMore = next.hasMore && next.posts.length > 0;
            const filtered = next.posts;
            if (filtered.length) {
              listEl.insertAdjacentHTML('beforeend', filtered.map(renderFeedCardHtml).join(''));
            }
            if (sentinelEl) sentinelEl.hidden = !hasMore;
          } catch (_e) { /* keep retryable */ }
          finally {
            loadingMore = false;
            if (moreBtn) { moreBtn.disabled = false; moreBtn.textContent = 'Load More Posts'; }
          }
        };

        if (moreBtn) moreBtn.addEventListener('click', loadMoreFeed);
        if (sentinelEl && 'IntersectionObserver' in global) {
          const io = new IntersectionObserver((entries) => {
            if (!document.body.contains(sentinelEl)) { io.disconnect(); return; }
            if (entries.some((e) => e.isIntersecting)) loadMoreFeed();
          }, { rootMargin: '260px 0px' });
          feedObserver = io;
          io.observe(sentinelEl);
        }
      } catch (_e) {
        if (generation !== tabGeneration) return;
        contentEl.innerHTML = `<div class="v2-empty"><div class="v2-empty-desc">Unable to load Space feed.</div></div>`;
      }
    };

    const loadTags = async () => {
      const generation = tabGeneration;
      contentEl.innerHTML = V2.skeletonRows(3);
      try {
        const res = await V2.apiGet('/api/v1/space/trending_tags');
        if (generation !== tabGeneration) return;
        const tags = V2.unwrapList(res, 'tags');
        if (!tags.length) {
          contentEl.innerHTML = `<div class="v2-empty"><span class="material-symbols-outlined">tag</span><div class="v2-empty-title">No trending tags yet</div></div>`;
          return;
        }
        contentEl.innerHTML = `<div class="v2-card v2-stack">${tags.map((t) => {
          const name = typeof t === 'string' ? t : (t.tag || t.name || '');
          const cnt = typeof t === 'object' ? (t.count ?? '') : '';
          return `
            <button type="button" class="v2-list-item clickable" data-filter-tag="${V2.esc(name)}" style="width:100%;">
              <span style="font-weight:600;color:var(--v2-primary);">#${V2.esc(name.replace(/^#/, ''))}</span>
              <span class="v2-chip">${V2.esc(cnt)} posts</span>
            </button>
          `;
        }).join('')}</div>`;
      } catch (_e) {
        if (generation !== tabGeneration) return;
        contentEl.innerHTML = `<div class="v2-empty"><div class="v2-empty-desc">Unable to load trending tags.</div></div>`;
      }
    };

    const loadNotifs = async () => {
      const generation = tabGeneration;
      if (!w) {
        contentEl.innerHTML = `<div class="v2-empty"><span class="material-symbols-outlined">notifications_off</span><div class="v2-empty-title">Connect a wallet to view alerts</div></div>`;
        return;
      }
      contentEl.innerHTML = V2.skeletonRows(3);
      try {
        const res = await V2.apiGet('/api/v1/rooms/notifications/' + encodeURIComponent(w.address));
        if (generation !== tabGeneration) return;
        const items = V2.unwrapList(res, 'notifications');
        if (!items.length) {
          contentEl.innerHTML = `<div class="v2-empty"><span class="material-symbols-outlined">notifications_none</span><div class="v2-empty-title">No new alerts</div></div>`;
          return;
        }
        contentEl.innerHTML = `<div class="v2-card v2-stack">${items.map((n) => `
          <div class="v2-list-item">
            <div>
              <div style="font-weight:600;font-size:13.5px;">${V2.esc(n.title || n.type || 'Alert')}</div>
              <div style="font-size:12.5px;color:var(--v2-text-secondary);">${V2.esc(n.message || n.body || '')}</div>
            </div>
            <span style="font-size:11px;color:var(--v2-text-muted);">${V2.esc(V2.timeAgo(n.timestamp || n.created_at))}</span>
          </div>
        `).join('')}</div>`;
      } catch (_e) {
        if (generation !== tabGeneration) return;
        contentEl.innerHTML = `<div class="v2-empty"><div class="v2-empty-desc">Unable to load alerts.</div></div>`;
      }
    };

    const loadReels = async (tagFilter = '', start = 0) => {
      const generation = tabGeneration;
      contentEl.innerHTML = V2.skeletonRows(2);
      if (currentSort === 'mine' && !w) {
        contentEl.innerHTML = `<div class="v2-empty"><span class="material-symbols-outlined">person</span><div class="v2-empty-title">Connect a wallet</div><div class="v2-empty-desc">Connect your wallet to view your own posts in Reels mode.</div></div>`;
        return;
      }
      try {
        let offset = 0;
        let hasMore = false;
        let loadingMore = false;
        const [first, betaPosts] = await Promise.all([
          fetchFeedPage(start, tagFilter),
          start === 0 ? fetchBetaPhotoPosts(tagFilter) : Promise.resolve([]),
        ]);
        if (generation !== tabGeneration) return;
        offset = start + first.posts.length;
        hasMore = first.hasMore;
        const posts = start === 0 ? mergeWithBetaPhotos(first.posts, betaPosts) : first.posts;
        const displayTotal = Math.max((first.total || 0) + (start === 0 ? betaPosts.length : 0), posts.length);
        if (!posts.length) {
          if (hasMore && first.posts.length) return continueSearch(offset, n => loadReels(tagFilter, n));
          contentEl.innerHTML = `<div class="v2-empty"><span class="material-symbols-outlined">smart_display</span><div class="v2-empty-title">${filteredFeed() ? 'No matching reels' : (currentSort === 'mine' ? 'No posts from your wallet yet' : 'No reels yet')}</div><div class="v2-empty-desc">${filteredFeed() ? 'Adjust your filters or clear search.' : 'Publish a post on Space to start the vertical Reels stream.'}</div></div>`;
          return;
        }
        const formatReelText = (raw) => {
          return V2.esc(raw || '').replace(/(#[a-zA-Z0-9_]+|\$[A-Za-z0-9_]+)/g, '<span class="v2-reel-tag">$1</span>');
        };
        const renderReelSlideHtml = (p, idx, totalCnt) => {
          if (p && p._isBetaPhoto) {
            const isWalletAuthor = Boolean(p.author && p.author.startsWith('BCT'));
            const authorLabel = isWalletAuthor ? V2.shortAddr(p.author) : (p.author || 'BETA-GUEST');
            const initials = isWalletAuthor ? p.author.slice(3, 5).toUpperCase() : 'BP';
            const kbLabel = V2.photoBeta ? V2.photoBeta.fmtKB(p.envelope_bytes) : `${Math.round((p.envelope_bytes || 0) / 1024)} KB`;
            const codecLabel = String(p.codec || 'jpeg').toUpperCase();
            const uniqueBg = reelUniqueBg(p.id, p.author || 'BETA');
            const inlineTagStr = (p.tags && p.tags.length)
              ? p.tags.filter((t) => !(p.caption || '').toLowerCase().includes(String(t).toLowerCase())).join(' ')
              : '';
            const fullTweetText = [p.caption || '', inlineTagStr].filter(Boolean).join(' ').trim();
            return `
              <article class="v2-reel-slide v2-reel-photo-slide" data-reel-idx="${idx}" data-reel-post="${V2.esc(p.id)}" style="background:${uniqueBg};">
                <div class="v2-reel-photo-bg" data-beta-media-id="${V2.esc(p.media_id)}" data-beta-alt="${V2.esc(p.caption || 'LockTrace BETA photo')}" data-toggle-photo-clean="1" title="Tap photo for full clean view">
                  <div class="v2-pb-img-loading" style="color:rgba(255,255,255,0.8);">Loading photo…</div>
                </div>
                <div class="v2-reel-top v2-reel-hideable">
                  <button type="button" class="v2-reel-info-btn" data-open-reel-info="${V2.esc(p.id)}" data-reel-pos="${idx + 1} / ${totalCnt}" aria-label="Post & Photo Info" title="Post & Photo Info">
                    <span class="material-symbols-outlined">info</span>
                  </button>
                </div>
                ${fullTweetText ? `
                  <div class="v2-reel-tweet-overlay v2-reel-hideable" data-toggle-reel-text-focus="1" role="button" tabindex="0" title="Tap text to read on clean background">
                    <div class="v2-reel-tweet-text">${formatReelText(fullTweetText)}</div>
                  </div>
                ` : ''}
                <div class="v2-reel-rail v2-reel-hideable">
                  <button type="button" class="v2-reel-act" data-beta-social="like" data-beta-mid="${V2.esc(p.media_id)}" aria-pressed="false" aria-label="Like (BETA)" title="Like (BETA preview)">
                    <span class="v2-reel-act-ico"><span class="material-symbols-outlined">favorite</span></span>
                    <span class="v2-reel-act-cnt" data-beta-like-cnt>0</span>
                  </button>
                  <button type="button" class="v2-reel-act" data-beta-social="comment" data-beta-mid="${V2.esc(p.media_id)}" aria-label="Comments (BETA)">
                    <span class="v2-reel-act-ico"><span class="material-symbols-outlined">chat_bubble</span></span>
                    <span class="v2-reel-act-cnt">0</span>
                  </button>
                  ${isWalletAuthor && (!w || p.author.toLowerCase() !== w.address.toLowerCase()) ? `
                    <button type="button" class="v2-reel-act" data-tip-addr="${V2.esc(p.author)}" data-tip-label="${V2.esc(authorLabel)}" aria-label="Tip Creator">
                      <span class="v2-reel-act-ico"><span class="material-symbols-outlined" style="color:var(--v2-primary);">payments</span></span>
                      <span class="v2-reel-act-cnt">Tip</span>
                    </button>
                  ` : `
                    <button type="button" class="v2-reel-act" data-beta-social="tip" data-beta-mid="${V2.esc(p.media_id)}" aria-label="Tip (BETA)">
                      <span class="v2-reel-act-ico"><span class="material-symbols-outlined" style="color:var(--v2-primary);">payments</span></span>
                      <span class="v2-reel-act-cnt">Tip</span>
                    </button>
                  `}
                  <button type="button" class="v2-reel-act" data-share-hash="space" data-share-title="LockTrace Photo (BETA)" data-share-text="${V2.esc((p.caption || 'LockTrace BETA Photo').slice(0, 100))}" aria-label="Share">
                    <span class="v2-reel-act-ico"><span class="material-symbols-outlined">share</span></span>
                    <span class="v2-reel-act-cnt">Share</span>
                  </button>
                  <button type="button" class="v2-reel-act v2-reel-post-fab" data-open-space-photo-composer="1" aria-label="New Space Post" title="New Space Post">
                    <span class="v2-reel-act-ico"><span class="material-symbols-outlined">edit_square</span></span>
                    <span class="v2-reel-act-cnt">Post</span>
                  </button>
                </div>
                <div class="v2-reel-bottom v2-reel-hideable">
                  <div class="v2-row" style="gap:10px;min-width:0;max-width:78%;">
                    <span class="v2-avatar" style="width:40px;height:40px;background:rgba(245,158,11,0.22);color:#fbbf24;border:2px solid rgba(245,158,11,0.45);font-weight:700;">${V2.esc(initials)}</span>
                    <div style="min-width:0;">
                      <div class="v2-row" style="gap:5px;">
                        <span class="v2-truncate" style="font-weight:700;font-size:14.5px;color:#fff;">${V2.esc(authorLabel)}</span>
                      </div>
                      <div class="mono v2-truncate" style="font-size:11px;color:rgba(255,255,255,0.72);">${V2.esc(V2.timeAgo(p.created_at))} · Off-Chain BETA</div>
                    </div>
                  </div>
                </div>
              </article>
            `;
          }
          const authorAddr = p.author || p.address || '';
          const author = p.author_bns || p.author_name || V2.shortAddr(authorAddr);
          const avUrl = V2.safeAvatarUrl((p.author_avatar && p.author_avatar.image_url) || p.avatar_url || '');
          const avBg = (p.author_avatar && p.author_avatar.bg_color) || 'var(--v2-surface-high)';
          const avHtml = avUrl
            ? `<img src="${V2.esc(avUrl)}" alt="" loading="lazy">`
            : `<span style="font-weight:700;font-size:13px;">${V2.esc(author.slice(0, 2).toUpperCase())}</span>`;
          const pid = String(p.id || p.post_id || '');
          const likeCnt = p.likes_count ?? (Array.isArray(p.likes) ? p.likes.length : (p.likes || 0));
          const commentCnt = p.comments_count ?? p.comment_count ?? (Array.isArray(p.comments) ? p.comments.length : 0);
          const earned = Number(p.author_earnings || 0);
          const royaltyOwner = p.royalty_owner || authorAddr;
          const isRoyaltyOwner = Boolean(w && royaltyOwner && royaltyOwner.toLowerCase() === w.address.toLowerCase());
          const isLiked = Boolean(
            (V2.state.likedIds && V2.state.likedIds.has('post:' + pid))
            || (w && V2.hasAddress && V2.hasAddress(p.likes, w.address))
          );
          const uniqueBg = reelUniqueBg(pid, authorAddr);
          return `
            <article class="v2-reel-slide" data-reel-idx="${idx}" data-reel-post="${V2.esc(pid)}" style="background:${uniqueBg};">
              <div class="v2-reel-top">
                <button type="button" class="v2-reel-info-btn" data-open-reel-info="${V2.esc(pid)}" data-reel-pos="${idx + 1} / ${totalCnt}" aria-label="Post & Block Info" title="Post & Block Info">
                  <span class="material-symbols-outlined">info</span>
                </button>
                ${earned > 0 ? `<span class="v2-earn-chip mono"><span class="material-symbols-outlined">toll</span><span>+${V2.esc(V2.fmtNum(earned, 4))} BCT</span></span>` : ''}
              </div>

              <div class="v2-reel-stage" data-reel-dbl="${V2.esc(pid)}">
                <div class="v2-reel-body">${formatReelText(p.content || p.text || '')}</div>
                <span class="v2-reel-heart-burst" aria-hidden="true"><span class="material-symbols-outlined">favorite</span></span>
              </div>

              <div class="v2-reel-rail">
                <button type="button" class="v2-reel-act ${isLiked ? 'v2-liked' : ''}" data-like-post="${V2.esc(pid)}" aria-pressed="${isLiked}" aria-label="Like post for 0.01 BCT" title="Like · 0.01 BCT">
                  <span class="v2-reel-act-ico"><span class="material-symbols-outlined">favorite</span></span>
                  <span class="v2-reel-act-cnt" data-like-cnt>${V2.esc(likeCnt)}</span>
                </button>
                <button type="button" class="v2-reel-act" data-open-post="${V2.esc(pid)}" aria-label="Comments">
                  <span class="v2-reel-act-ico"><span class="material-symbols-outlined">chat_bubble</span></span>
                  <span class="v2-reel-act-cnt">${V2.esc(commentCnt)}</span>
                </button>
                ${(!w || royaltyOwner.toLowerCase() !== w.address.toLowerCase()) ? `
                  <button type="button" class="v2-reel-act" data-tip-addr="${V2.esc(royaltyOwner)}" data-tip-label="${V2.esc(author)}" aria-label="Tip Creator">
                    <span class="v2-reel-act-ico"><span class="material-symbols-outlined" style="color:var(--v2-primary);">payments</span></span>
                    <span class="v2-reel-act-cnt">Tip</span>
                  </button>
                ` : ''}
                ${isRoyaltyOwner ? `
                  <button type="button" class="v2-reel-act" data-transfer-asset="${V2.esc(pid)}" data-transfer-type="post_royalty" data-transfer-title="Post ${V2.esc(pid)}" data-transfer-meta="Earned: ${V2.esc(V2.fmtNum(earned, 4))} BCT" aria-label="Transfer Rights">
                    <span class="v2-reel-act-ico"><span class="material-symbols-outlined">swap_horiz</span></span>
                    <span class="v2-reel-act-cnt">Send</span>
                  </button>
                ` : ''}
                <button type="button" class="v2-reel-act" data-share-hash="post/${V2.esc(pid)}" data-share-title="LockTrace Reel" data-share-text="${V2.esc((p.content || '').slice(0, 100))}" aria-label="Share">
                  <span class="v2-reel-act-ico"><span class="material-symbols-outlined">share</span></span>
                  <span class="v2-reel-act-cnt">Share</span>
                </button>
                <button type="button" class="v2-reel-act v2-reel-post-fab" data-open-space-photo-composer="1" aria-label="New Space Post" title="New Space Post">
                  <span class="v2-reel-act-ico"><span class="material-symbols-outlined">edit_square</span></span>
                  <span class="v2-reel-act-cnt">Post</span>
                </button>
              </div>

              <div class="v2-reel-bottom">
                <button type="button" class="v2-row" data-open-profile="${V2.esc(authorAddr)}" style="background:none;border:none;color:inherit;cursor:pointer;padding:0;text-align:left;min-width:0;max-width:78%;">
                  <span class="v2-avatar" style="width:40px;height:40px;background:${V2.esc(avBg)};border:2px solid rgba(255,255,255,0.22);">${avHtml}</span>
                  <div style="min-width:0;">
                    <div class="v2-row" style="gap:5px;">
                      <span class="v2-truncate" style="font-weight:700;font-size:14.5px;color:#fff;">${V2.esc(author)}</span>
                      ${p.author_is_validator ? `<span class="v2-chip ok" style="font-size:9.5px;padding:1px 6px;">Validator</span>` : ''}
                    </div>
                    <div class="mono v2-truncate" style="font-size:11px;color:rgba(255,255,255,0.7);">${V2.esc(V2.shortAddr(authorAddr, 8, 6))}</div>
                  </div>
                </button>
                ${idx === 0 && (V2.doubleTapLike || totalCnt > 1) ? `<div class="v2-reel-swipe-hint"><span class="material-symbols-outlined" style="font-size:15px;">${V2.doubleTapLike ? 'favorite' : 'keyboard_arrow_down'}</span><span data-reel-hint>${V2.doubleTapLike ? 'Double-tap to like · 0.01 BCT' : 'Swipe up'}</span></div>` : ''}
              </div>
            </article>
          `;
        };

        const reelItemsById = new Map();
        posts.forEach((p) => {
          const k = String(p._isBetaPhoto ? p.id : (p.id || p.post_id || ''));
          if (k) reelItemsById.set(k, p);
        });
        contentEl._reelItemsById = reelItemsById;

        let renderedCount = posts.length;
        contentEl.innerHTML = `
          <div class="v2-reels-shell">
            <div class="v2-reels-viewport" id="v2-reels-vp" tabindex="0" aria-label="Space Reels Stream">
              ${posts.map((p, idx) => renderReelSlideHtml(p, idx, displayTotal)).join('')}
            </div>
            ${displayTotal > 1 ? `
              <div class="v2-reel-nav-arrows" aria-label="Reel Controls">
                <button type="button" class="v2-icon-btn xs" id="v2-reel-prev" aria-label="Previous Reel" title="Previous">
                  <span class="material-symbols-outlined" style="font-size:18px;">keyboard_arrow_up</span>
                </button>
                <button type="button" class="v2-icon-btn xs" id="v2-reel-next" aria-label="Next Reel" title="Next">
                  <span class="material-symbols-outlined" style="font-size:18px;">keyboard_arrow_down</span>
                </button>
              </div>
            ` : ''}
          </div>
        `;
        if (V2.photoBeta && betaPosts.length) {
          V2.photoBeta.hydrateImages(contentEl, betaPhotoUrls, betaAbort ? betaAbort.signal : undefined);
        }

        const vp = contentEl.querySelector('#v2-reels-vp');
        if (!vp?.isConnected) return;
        disposeReels?.();
        const fitReelsHeight = () => {
          if (!vp || !document.body.contains(vp)) return;
          const rect = vp.getBoundingClientRect();
          const bNav = document.querySelector('.v2-bottom-nav');
          const bNavH = (bNav && getComputedStyle(bNav).display !== 'none') ? bNav.getBoundingClientRect().height : 0;
          const avail = Math.floor(window.innerHeight - rect.top - bNavH - 14);
          if (avail < 280) {
            // Rotation can leave a portrait-sized inline height on a short screen.
            vp.style.removeProperty('height');
            vp.style.removeProperty('min-height');
          } else {
            vp.style.height = Math.min(avail, 760) + 'px';
            vp.style.minHeight = '0px';
          }
        };
        requestAnimationFrame(fitReelsHeight);
        setTimeout(fitReelsHeight, 120);
        const onResizeReels = () => {
          if (!document.body.contains(vp)) {
            window.removeEventListener('resize', onResizeReels);
            return;
          }
          fitReelsHeight();
        };
        window.addEventListener('resize', onResizeReels);

        const stepReel = (dir) => {
          if (!vp) return;
          vp.scrollBy({ top: dir * vp.clientHeight, behavior: 'smooth' });
        };
        const prevBtn = contentEl.querySelector('#v2-reel-prev');
        const nextBtn = contentEl.querySelector('#v2-reel-next');
        if (prevBtn) prevBtn.addEventListener('click', () => stepReel(-1));
        if (nextBtn) nextBtn.addEventListener('click', () => stepReel(1));

        if (vp) {
          V2.bindReelLikes(vp);

          /* Infinite scroll for Reels: fetch next page when within 4 slides of end */
          const loadMoreReels = async () => {
            if (!hasMore || loadingMore || !document.body.contains(vp)) return;
            loadingMore = true;
            try {
              const next = await fetchFeedPage(offset, tagFilter);
              if (generation !== tabGeneration) return;
              offset += next.posts.length;
              hasMore = next.hasMore && next.posts.length > 0;
              const morePosts = next.posts;
              if (morePosts.length) {
                const tot = Math.max(next.total || displayTotal, renderedCount + morePosts.length);
                const html = morePosts.map((p) => {
                  const idx = renderedCount++;
                  return renderReelSlideHtml(p, idx, tot);
                }).join('');
                vp.insertAdjacentHTML('beforeend', html);
              }
            } catch (_e) { /* retry on next scroll */ }
            finally {
              loadingMore = false;
              if (generation === tabGeneration && !hasMore) contentEl.querySelector('[data-search-more]')?.remove();
            }
          };

          if (searchQuery.trim() && hasMore) {
            const more = document.createElement('button');
            more.type = 'button';
            more.className = 'v2-btn v2-btn-soft sm';
            more.dataset.searchMore = '';
            more.textContent = 'Search older posts';
            more.addEventListener('click', async () => {
              more.disabled = true;
              await loadMoreReels();
              more.disabled = false;
              more.hidden = !hasMore;
            });
            contentEl.append(more);
          }
          vp.addEventListener('scroll', () => {
            if (!hasMore || loadingMore) return;
            const remaining = vp.scrollHeight - vp.scrollTop - vp.clientHeight;
            if (remaining < vp.clientHeight * 4) {
              loadMoreReels();
            }
          }, { passive: true });
        }

        /* Desktop ArrowUp / ArrowDown navigation */
        const onKey = (ev) => {
          if (!document.body.contains(vp)) {
            document.removeEventListener('keydown', onKey);
            return;
          }
          const tag = ev.target && ev.target.tagName;
          if (tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT') return;
          if (ev.key === 'ArrowDown') { ev.preventDefault(); stepReel(1); }
          else if (ev.key === 'ArrowUp') { ev.preventDefault(); stepReel(-1); }
        };
        document.addEventListener('keydown', onKey);
        disposeReels = () => {
          document.removeEventListener('keydown', onKey);
          window.removeEventListener('resize', onResizeReels);
        };
      } catch (_e) {
        if (generation !== tabGeneration) return;
        contentEl.innerHTML = `<div class="v2-empty"><div class="v2-empty-desc">Unable to load Reels stream.</div></div>`;
      }
    };

    const composeBox = container.querySelector('#v2-space-compose');
    const composeSub = container.querySelector('#v2-space-compose-sub');
    const postBtnIco = container.querySelector('#v2-space-post-ico');
    const postBtnLbl = container.querySelector('#v2-space-post-lbl');
    const newPostTopBtn = container.querySelector('#v2-space-new-post-btn');
    const composePhotoBtn = container.querySelector('#v2-space-compose-photo-btn');
    const spPhotoFile = container.querySelector('#v2-sp-photo-file');
    const spPhotoPreview = container.querySelector('#v2-sp-photo-preview');
    const spPhotoPreviewImg = container.querySelector('#v2-sp-photo-preview-img');
    const spPhotoRemove = container.querySelector('#v2-sp-photo-remove');
    const spPhotoPill = container.querySelector('#v2-sp-photo-pill');
    const spPhotoTiers = container.querySelector('#v2-sp-photo-tiers');
    const spPrevMode = container.querySelector('#v2-sp-prev-mode');
    const spStage = container.querySelector('#v2-sp-stage');
    const spReelOverlay = container.querySelector('#v2-sp-reel-overlay');
    const spReelCap = container.querySelector('#v2-sp-reel-cap');

    let spSelectedTier = 'tier_60';
    let spSelectedBudget = 61440;
    let spSelectedFee = 25;
    let spSelectedFile = null;
    let spCompressed = null;
    let spPreviewUrl = null;

    function syncInlineReelCaption() {
      if (!spReelCap) return;
      const txt = (container.querySelector('#v2-space-text')?.value || '').trim();
      const tagStr = composerTags.join(' ');
      spReelCap.textContent = [txt, tagStr].filter(Boolean).join(' ') || 'Your caption & tags appear here in Reels…';
    }

    if (spPrevMode && spStage && spReelOverlay) {
      spPrevMode.addEventListener('click', (ev) => {
        const b = ev.target.closest('[data-prev-mode]');
        if (!b) return;
        const isReels = b.getAttribute('data-prev-mode') === 'reels';
        spPrevMode.querySelectorAll('[data-prev-mode]').forEach((x) => x.classList.toggle('active', x === b));
        spStage.classList.toggle('reels-sim', isReels);
        spReelOverlay.hidden = !isReels;
        syncInlineReelCaption();
      });
    }
    const inlineTextEl = container.querySelector('#v2-space-text');
    if (inlineTextEl) inlineTextEl.addEventListener('input', syncInlineReelCaption);

    function clearInlinePhoto() {
      spSelectedFile = null;
      spCompressed = null;
      if (spPreviewUrl) {
        try { URL.revokeObjectURL(spPreviewUrl); } catch (_) {}
        spPreviewUrl = null;
      }
      if (spPhotoFile) spPhotoFile.value = '';
      if (spPhotoPreviewImg) spPhotoPreviewImg.removeAttribute('src');
      if (spPhotoPreview) spPhotoPreview.hidden = true;
      if (composeSub) composeSub.textContent = '0.10 BCT · On-chain';
      if (postBtnIco) postBtnIco.textContent = 'send';
      if (postBtnLbl) postBtnLbl.textContent = 'Publish';
      if (composePhotoBtn) composePhotoBtn.classList.remove('active');
    }

    async function compressSpacePhoto(file) {
      if (!file || !V2.photoBeta || typeof V2.photoBeta.compressPhoto !== 'function') return;
      spSelectedFile = file;
      spCompressed = null;
      if (spPreviewUrl) { try { URL.revokeObjectURL(spPreviewUrl); } catch (_) {} }
      spPreviewUrl = URL.createObjectURL(file);
      betaPhotoUrls.add(spPreviewUrl);
      if (spPhotoPreviewImg) spPhotoPreviewImg.src = spPreviewUrl;
      if (spPhotoPreview) spPhotoPreview.hidden = false;
      syncInlineReelCaption();
      if (spPhotoPill) spPhotoPill.textContent = 'Compressing binary envelope…';
      if (composeSub) composeSub.textContent = `Photo BETA · Demo ${spSelectedFee} BCT (0 BCT charged)`;
      if (postBtnIco) postBtnIco.textContent = 'verified_user';
      if (postBtnLbl) postBtnLbl.textContent = w ? 'Sign & Publish' : 'Publish Photo';
      if (composePhotoBtn) composePhotoBtn.classList.add('active');
      try {
        const res = await V2.photoBeta.compressPhoto(file, spSelectedBudget);
        spCompressed = res;
        if (res.previewBytes) {
          if (spPreviewUrl) { try { URL.revokeObjectURL(spPreviewUrl); } catch (_) {} }
          spPreviewUrl = URL.createObjectURL(new Blob([res.previewBytes], { type: res.codec.mime }));
          betaPhotoUrls.add(spPreviewUrl);
          if (spPhotoPreviewImg) spPhotoPreviewImg.src = spPreviewUrl;
        }
        const origKb = V2.photoBeta.fmtKB(res.originalBytes);
        const envKb = V2.photoBeta.fmtKB(res.envelopeBytes);
        const sav = res.originalBytes > 0 ? Math.max(0, Math.round((1 - res.envelopeBytes / res.originalBytes) * 1000) / 10) : 0;
        if (spPhotoPill) spPhotoPill.textContent = `${origKb} → ${envKb} (-${sav}%) · ${res.codec.label} ${res.width}×${res.height} · EXIF stripped`;
      } catch (err) {
        clearInlinePhoto();
        V2.toast((err && err.message) || 'Could not compress photo', true);
      }
    }

    function openUnifiedPostModal() {
      if (!V2.openModal) return;
      let mTier = 'tier_60';
      let mBudget = 61440;
      let mFee = 25;
      let mFile = null;
      let mComp = null;
      let mUrl = null;
      const mTags = ['#LockTrace'];
      const body = `
        <form class="v2-stack" id="v2-quick-post-form" style="gap:12px;">
          <div class="v2-row between">
            <span style="font-size:12px;color:var(--v2-text-muted);" id="v2-qm-mode-sub">${w ? '0.10 BCT · On-chain Space post' : 'Photo BETA · Guest sandbox'}</span>
            <span class="mono" id="v2-qm-char" style="font-size:11.5px;color:var(--v2-text-muted);">0 / 280</span>
          </div>
          <textarea class="v2-composer-textarea" id="v2-qm-cap" maxlength="280" placeholder="${w ? 'Write a post or caption for your photo…' : 'Write a caption for your BETA photo…'}"></textarea>

          <div class="v2-row wrap" id="v2-qm-tags-list" style="gap:6px;"></div>
          <div class="v2-row" style="gap:6px;">
            <input class="v2-input mono" id="v2-qm-tag-in" type="text" maxlength="24" placeholder="Add #tag…" style="flex:1;padding:6px 10px;font-size:13px;">
            <button type="button" class="v2-btn v2-btn-secondary xs" id="v2-qm-tag-add">+ Tag</button>
            <button type="button" class="v2-tag-chip" data-qm-quick="$BCT">$BCT</button>
          </div>

          <input type="file" id="v2-qm-file" class="v2-sr-file" accept="image/*">
          <div class="v2-photo-studio" id="v2-qm-prev" hidden>
            <div class="v2-row between wrap" style="gap:6px;">
              <div class="v2-ps-mode-seg" id="v2-qm-prev-mode">
                <button type="button" class="active" data-qm-pmode="feed">Feed Preview</button>
                <button type="button" data-qm-pmode="reels">Reels Preview</button>
              </div>
              <button type="button" class="v2-btn v2-btn-ghost xs" id="v2-qm-rm">
                <span class="material-symbols-outlined" style="font-size:15px;">close</span>
                <span>Remove</span>
              </button>
            </div>
            <div class="v2-ps-stage" id="v2-qm-stage">
              <img id="v2-qm-img" alt="Selected photo">
              <div class="v2-ps-reel-overlay" id="v2-qm-reel-ov" hidden>
                <div class="v2-ps-reel-cap" id="v2-qm-reel-cap"></div>
                <div class="v2-ps-reel-author">${V2.esc(w ? (w.primary_bns || V2.shortAddr(w.address)) : 'BETA-GUEST')} · BETA</div>
              </div>
            </div>
            <div class="v2-ps-tiers" id="v2-qm-tiers">
              <button type="button" class="v2-ps-tier active" data-qm-tier="tier_60" data-qm-budget="61440" data-qm-fee="25">
                <span class="v2-ps-tier-top"><strong>60 KB</strong><em>Compact</em></span>
                <span class="v2-ps-tier-fee mono">25 BCT · 0 BETA</span>
              </button>
              <button type="button" class="v2-ps-tier" data-qm-tier="tier_120" data-qm-budget="122880" data-qm-fee="150">
                <span class="v2-ps-tier-top"><strong>120 KB</strong><em>Standard</em></span>
                <span class="v2-ps-tier-fee mono">150 BCT · 0 BETA</span>
              </button>
              <button type="button" class="v2-ps-tier" data-qm-tier="tier_256" data-qm-budget="262144" data-qm-fee="1000">
                <span class="v2-ps-tier-top"><strong>256 KB</strong><em>High</em></span>
                <span class="v2-ps-tier-fee mono">1000 BCT · 0 BETA</span>
              </button>
            </div>
            <div class="v2-ps-stat-line mono" id="v2-qm-stat">Compressing…</div>
          </div>

          <div class="v2-row between wrap" style="gap:8px;padding-top:4px;">
            <label class="v2-btn v2-btn-secondary sm" for="v2-qm-file" style="gap:6px;cursor:pointer;">
              <span class="material-symbols-outlined" style="font-size:18px;">add_photo_alternate</span>
              <span id="v2-qm-pick-lbl">Add Photo</span>
              <span class="v2-media-beta-tag">BETA</span>
            </label>
            <button type="submit" class="v2-btn v2-btn-primary sm" id="v2-qm-pub">
              <span class="material-symbols-outlined" style="font-size:16px;" id="v2-qm-pub-ico">send</span>
              <span id="v2-qm-pub-lbl">${w ? 'Publish' : 'Publish Photo'}</span>
            </button>
          </div>
        </form>
      `;
      V2.openModal('New Space Post', body);
      const root = document.getElementById('v2-modal-body');
      if (!root) return;
      const form = root.querySelector('#v2-quick-post-form');
      const fIn = root.querySelector('#v2-qm-file');
      const pickLbl = root.querySelector('#v2-qm-pick-lbl');
      const prev = root.querySelector('#v2-qm-prev');
      const stage = root.querySelector('#v2-qm-stage');
      const reelOv = root.querySelector('#v2-qm-reel-ov');
      const reelCap = root.querySelector('#v2-qm-reel-cap');
      const prevMode = root.querySelector('#v2-qm-prev-mode');
      const img = root.querySelector('#v2-qm-img');
      const rm = root.querySelector('#v2-qm-rm');
      const stat = root.querySelector('#v2-qm-stat');
      const tiers = root.querySelector('#v2-qm-tiers');
      const cap = root.querySelector('#v2-qm-cap');
      const charEl = root.querySelector('#v2-qm-char');
      const subEl = root.querySelector('#v2-qm-mode-sub');
      const pub = root.querySelector('#v2-qm-pub');
      const pubIco = root.querySelector('#v2-qm-pub-ico');
      const pubLbl = root.querySelector('#v2-qm-pub-lbl');
      const tagsListEl = root.querySelector('#v2-qm-tags-list');
      const tagIn = root.querySelector('#v2-qm-tag-in');
      const tagAdd = root.querySelector('#v2-qm-tag-add');

      function syncModalReelCap() {
        const txt = (cap.value || '').trim();
        reelCap.textContent = [txt, mTags.join(' ')].filter(Boolean).join(' ') || 'Your caption & tags appear here in Reels…';
      }

      function renderModalTags() {
        tagsListEl.innerHTML = mTags.map((t, i) => `
          <span class="v2-tag-chip" style="gap:4px;">
            <span>${V2.esc(t)}</span>
            <button type="button" data-rm-mtag="${i}" aria-label="Remove tag" style="background:none;border:none;color:inherit;cursor:pointer;padding:0;line-height:1;">×</button>
          </span>
        `).join('');
        tagsListEl.querySelectorAll('[data-rm-mtag]').forEach((b) => {
          b.addEventListener('click', () => {
            mTags.splice(Number(b.getAttribute('data-rm-mtag')), 1);
            renderModalTags();
          });
        });
        syncModalReelCap();
      }
      renderModalTags();

      function addModalTag(raw) {
        const clean = String(raw || '').trim().replace(/^[#$]+/, '');
        if (!/^[a-zA-Z0-9_]{1,24}$/.test(clean)) return V2.toast('Use 1–24 letters, numbers, or underscores.', true);
        if (mTags.length >= 5) return V2.toast('Maximum 5 tags.', true);
        const prefix = String(raw || '').trim().startsWith('$') ? '$' : '#';
        const formatted = prefix + clean;
        if (!mTags.some((x) => x.toLowerCase() === formatted.toLowerCase())) {
          mTags.push(formatted);
          renderModalTags();
        }
      }

      tagAdd.addEventListener('click', () => { addModalTag(tagIn.value); tagIn.value = ''; });
      root.querySelectorAll('[data-qm-quick]').forEach((b) => {
        b.addEventListener('click', () => addModalTag(b.getAttribute('data-qm-quick')));
      });

      prevMode.addEventListener('click', (ev) => {
        const b = ev.target.closest('[data-qm-pmode]');
        if (!b) return;
        const isReels = b.getAttribute('data-qm-pmode') === 'reels';
        prevMode.querySelectorAll('[data-qm-pmode]').forEach((x) => x.classList.toggle('active', x === b));
        stage.classList.toggle('reels-sim', isReels);
        reelOv.hidden = !isReels;
        syncModalReelCap();
      });

      function resetModalPhoto() {
        mFile = null;
        mComp = null;
        fIn.value = '';
        img.removeAttribute('src');
        prev.hidden = true;
        pickLbl.textContent = 'Add Photo';
        subEl.textContent = w ? '0.10 BCT · On-chain Space post' : 'Photo BETA · Guest sandbox';
        pubIco.textContent = 'send';
        pubLbl.textContent = w ? 'Publish' : 'Publish Photo';
      }

      async function runComp(file) {
        if (!file || !V2.photoBeta || typeof V2.photoBeta.compressPhoto !== 'function') return;
        mFile = file;
        mComp = null;
        if (mUrl) { try { URL.revokeObjectURL(mUrl); } catch (_) {} }
        mUrl = URL.createObjectURL(file);
        betaPhotoUrls.add(mUrl);
        img.src = mUrl;
        prev.hidden = false;
        pickLbl.textContent = 'Change Photo';
        syncModalReelCap();
        stat.textContent = 'Compressing binary envelope…';
        subEl.textContent = `Photo BETA · Demo ${mFee} BCT (0 BCT charged)`;
        pubIco.textContent = 'verified_user';
        pubLbl.textContent = w ? 'Sign & Publish' : 'Publish Photo';
        pub.disabled = true;
        try {
          const res = await V2.photoBeta.compressPhoto(file, mBudget);
          mComp = res;
          if (res.previewBytes) {
            if (mUrl) { try { URL.revokeObjectURL(mUrl); } catch (_) {} }
            mUrl = URL.createObjectURL(new Blob([res.previewBytes], { type: res.codec.mime }));
            betaPhotoUrls.add(mUrl);
            img.src = mUrl;
          }
          const origKb = V2.photoBeta.fmtKB(res.originalBytes);
          const envKb = V2.photoBeta.fmtKB(res.envelopeBytes);
          const sav = res.originalBytes > 0 ? Math.max(0, Math.round((1 - res.envelopeBytes / res.originalBytes) * 1000) / 10) : 0;
          stat.textContent = `${origKb} → ${envKb} (-${sav}%) · ${res.codec.label} ${res.width}×${res.height} · EXIF stripped`;
          pub.disabled = false;
        } catch (err) {
          resetModalPhoto();
          pub.disabled = false;
          V2.toast((err && err.message) || 'Compression failed', true);
        }
      }

      cap.addEventListener('input', () => {
        charEl.textContent = `${cap.value.length} / 280`;
        syncModalReelCap();
      });
      fIn.addEventListener('change', () => { if (fIn.files && fIn.files[0]) runComp(fIn.files[0]); });
      rm.addEventListener('click', resetModalPhoto);
      tiers.addEventListener('click', (ev) => {
        const b = ev.target.closest('[data-qm-tier]');
        if (!b) return;
        mTier = b.getAttribute('data-qm-tier') || 'tier_60';
        mBudget = Number(b.getAttribute('data-qm-budget') || 61440);
        mFee = Number(b.getAttribute('data-qm-fee') || 25);
        tiers.querySelectorAll('[data-qm-tier]').forEach((x) => x.classList.toggle('active', x === b));
        subEl.textContent = `Photo BETA · Demo ${mFee} BCT (0 BCT charged)`;
        if (mFile) runComp(mFile);
      });
      form.addEventListener('submit', async (ev) => {
        ev.preventDefault();
        if (mFile) {
          if (!mComp) return V2.toast('Wait for photo compression to finish.', true);
          pub.disabled = true;
          try {
            if (w && typeof V2.signAction === 'function') {
              await V2.signAction(`SPACE_PHOTO_BETA:${w.address}:${mComp.mediaIdHex || 'beta'}:${mTier}`, true);
            }
            await V2.photoBeta.uploadEnvelope(mComp, { tierId: mTier, caption: (cap.value || '').trim(), tags: mTags });
            if (V2.closeModal) V2.closeModal();
            V2.toast(w ? 'Signed & published to Space (BETA)!' : 'Photo published to Space (BETA)!');
            runActiveTab();
          } catch (err) {
            V2.toast((err && err.message) || 'Signing or upload cancelled', true);
            pub.disabled = false;
          }
          return;
        }
        if (!w) return V2.toast('Connect a wallet to publish text posts, or attach a BETA photo.', true);
        const text = [cap.value.trim(), ...mTags.filter((t) => !cap.value.includes(t))].filter(Boolean).join(' ').trim();
        const len = Array.from(text).length;
        if (len < 3 || len > 280) return V2.toast('Use 3 to 280 characters.', true);
        pub.disabled = true;
        try {
          const auth = await V2.signAction(`SPACE_POST:${w.address}:${text}`, true);
          const res = await V2.apiPost('/api/v1/space/post', { author: w.address, content: text, ...auth });
          if (res.success === false) throw new Error(res.message || 'Publish failed');
          if (V2.closeModal) V2.closeModal();
          void V2.refreshBalance(true);
          V2.toast('Published to Space!');
          runActiveTab();
        } catch (err) {
          V2.toast((err && err.message) || 'Publish failed', true);
          pub.disabled = false;
        }
      });
    }

    function toggleSpacePhotoComposer() {
      openUnifiedPostModal();
    }

    if (newPostTopBtn) {
      newPostTopBtn.addEventListener('click', () => {
        if (composeBox && !composeBox.hidden && !reelsMode) {
          composeBox.scrollIntoView({ behavior: 'smooth', block: 'center' });
          container.querySelector('#v2-space-text')?.focus();
        } else {
          openUnifiedPostModal();
        }
      });
    }
    if (spPhotoRemove) spPhotoRemove.addEventListener('click', clearInlinePhoto);
    if (spPhotoFile) {
      spPhotoFile.addEventListener('change', () => {
        if (spPhotoFile.files && spPhotoFile.files[0]) compressSpacePhoto(spPhotoFile.files[0]);
      });
    }
    if (spPhotoTiers) {
      spPhotoTiers.addEventListener('click', (ev) => {
        const btn = ev.target.closest('[data-sp-tier]');
        if (!btn) return;
        spSelectedTier = btn.getAttribute('data-sp-tier') || 'tier_60';
        spSelectedBudget = Number(btn.getAttribute('data-sp-budget') || 61440);
        spSelectedFee = Number(btn.getAttribute('data-sp-fee') || 25);
        spPhotoTiers.querySelectorAll('[data-sp-tier]').forEach((b) => b.classList.toggle('active', b === btn));
        if (composeSub) composeSub.textContent = `Photo BETA · Demo ${spSelectedFee} BCT (0 BCT charged)`;
        if (spSelectedFile) compressSpacePhoto(spSelectedFile);
      });
    }

    const reelsToggleBtn = container.querySelector('#v2-space-reels-toggle');
    const searchBtn = container.querySelector('#v2-space-search-btn');
    const searchBar = container.querySelector('#v2-space-search-bar');
    const searchInput = container.querySelector('#v2-space-search-input');
    const searchClear = container.querySelector('#v2-space-search-clear');
    if (reelsToggleBtn) {
      reelsToggleBtn.classList.toggle('active', reelsMode);
      reelsToggleBtn.setAttribute('aria-pressed', reelsMode ? 'true' : 'false');
    }

    const runActiveTab = () => {
      cleanupTab();
      if (!contentEl.isConnected) return;
      if (composeBox) composeBox.hidden = reelsMode;
      const authorInput = feedOptions.querySelector('[name=author]');
      authorInput.disabled = activeTab === 'mine';
      authorInput.placeholder = authorInput.disabled ? 'Your wallet' : 'Address or BNS';
      filterBar.hidden = !filteredFeed() || activeTab === 'tags';
      if (!filterBar.hidden) {
        const stamp = ms => new Date(ms).toISOString().slice(0,16).replace('T',' ');
        const parts = [searchQuery, activeTagFilter, currentSort !== 'mine' && searchAuthor,
          Number.isFinite(fromDate) && 'From ' + stamp(fromDate) + ' UTC',
          Number.isFinite(toDate) && 'Through ' + stamp(toDate - 60000) + ' UTC'];
        filterBar.innerHTML = '<span>' + V2.esc(parts.filter(Boolean).join(' · ')) +
          '</span><button type="button" class="v2-btn v2-btn-secondary xs">Clear all</button>';
        filterBar.querySelector('button').addEventListener('click', () => searchClear.click());
      }
      searchBtn.classList.toggle('active', !searchBar.hidden || !filterBar.hidden);
      if (activeTab === 'tags') {
        loadTags();
      } else if (reelsMode) {
        loadReels(activeTagFilter);
      } else if (activeTab === 'for_you' || activeTab === 'latest' || activeTab === 'mine') {
        loadFeed(activeTagFilter);
      } else {
        loadNotifs();
      }
    };

    const spaceRange = bindRange(container.querySelector('#space-range'));
    if (searchBtn && searchBar && searchInput) {
      searchBtn.addEventListener('click', () => {
        searchBar.hidden = !searchBar.hidden;
        if (!searchBar.hidden) searchInput.focus();
        searchBtn.setAttribute('aria-expanded', String(!searchBar.hidden));
        searchBtn.classList.toggle('active', !searchBar.hidden || !filterBar.hidden);
      });
      searchBar.addEventListener('submit', (ev) => {
        ev.preventDefault();
        const {from, until, invalid} = spaceRange.read();
        if (invalid) return searchBar.elements.end.focus();
        fromDate = from;
        toDate = until;
        searchQuery = searchInput.value.trim();
        searchAuthor = feedOptions.querySelector('[name=author]').value.trim();
        searchBar.hidden = true;
        searchBtn.setAttribute('aria-expanded','false');
        searchBtn.focus();
        if (!['for_you', 'latest', 'mine'].includes(activeTab)) {
          activeTab = currentSort;
          container.querySelectorAll('[data-sp-tab]').forEach(b =>
            b.classList.toggle('active', b.getAttribute('data-sp-tab') === activeTab));
        }
        runActiveTab();
      });
      if (searchClear) {
        searchClear.addEventListener('click', () => {
          searchQuery = '';
          fromDate = toDate = NaN;
          spaceRange.reset();
          searchBtn.setAttribute('aria-expanded', 'false');
          activeTagFilter = searchAuthor = '';
          feedOptions.querySelector('input').checked = false;
          contentEl.classList.remove('compact-feed');
          searchBar.reset();
          searchBar.hidden = true;
          searchBtn.classList.remove('active');
          runActiveTab();
        });
      }
    }

    container.querySelectorAll('[data-sp-tab]').forEach((btn) => {
      btn.addEventListener('click', () => {
        container.querySelectorAll('[data-sp-tab]').forEach((b) => b.classList.toggle('active', b === btn));
        const t = btn.getAttribute('data-sp-tab');
        activeTab = t;
        activeTagFilter = '';
        feedOptions.firstChild.value = '';
        if (t === 'for_you' || t === 'latest' || t === 'mine') currentSort = t;
        runActiveTab();
      });
    });

    if (reelsToggleBtn) {
      reelsToggleBtn.addEventListener('click', () => {
        reelsMode = !reelsMode;
        try { localStorage.setItem(reelsPrefKey, reelsMode ? '1' : '0'); } catch (_) {}
        reelsToggleBtn.classList.toggle('active', reelsMode);
        reelsToggleBtn.setAttribute('aria-pressed', reelsMode ? 'true' : 'false');
        if (reelsMode && activeTab === 'tags') {
          activeTab = currentSort || 'for_you';
          container.querySelectorAll('[data-sp-tab]').forEach((b) => b.classList.toggle('active', b.getAttribute('data-sp-tab') === activeTab));
        }
        runActiveTab();
      });
    }

    const spText = container.querySelector('#v2-space-text');
    const spChar = container.querySelector('#v2-space-char');
    const selTagsBox = container.querySelector('#v2-space-selected-tags');
    const tagDrawer = container.querySelector('#v2-space-tag-drawer');
    const tagInput = container.querySelector('#v2-space-tag-input');

    const postContent = () => [spText?.value.trim(), ...composerTags].filter(Boolean).join(' ');
    const updatePostCount = () => {
      const length = Array.from(postContent()).length;
      if (spChar) spChar.textContent = length + ' / 280';
      if (spText) spText.setCustomValidity(length > 280 ? 'Shorten the post or remove tags to fit 280 characters.' : '');
    };
    const renderSelectedTags = () => {
      updatePostCount();
      if (!selTagsBox) return;
      selTagsBox.hidden = !composerTags.length;
      selTagsBox.innerHTML = composerTags.map((tg, idx) => `
        <button type="button" class="v2-chip ok" data-rm-tag="${idx}" style="border:none;cursor:pointer;">
          <span class="mono">${V2.esc(tg)}</span>
          <span class="material-symbols-outlined" style="font-size:14px;">close</span>
        </button>
      `).join('');
    };

    const addComposerTag = (raw) => {
      const clean = String(raw || '').trim().replace(/\s+/g, '');
      if (!clean) return;
      const formatted = (clean.startsWith('#') || clean.startsWith('$')) ? clean : ('#' + clean);
      if (!composerTags.includes(formatted) && composerTags.length < 6) {
        composerTags.push(formatted);
        renderSelectedTags();
      }
    };

    if (selTagsBox) {
      selTagsBox.addEventListener('click', (ev) => {
        const rm = ev.target.closest('[data-rm-tag]');
        if (rm) {
          composerTags.splice(Number(rm.getAttribute('data-rm-tag')), 1);
          renderSelectedTags();
        }
      });
    }

    const hashBtn = container.querySelector('#v2-space-hash-btn');
    if (hashBtn && tagDrawer && tagInput) {
      hashBtn.addEventListener('click', () => {
        tagDrawer.hidden = !tagDrawer.hidden;
        if (!tagDrawer.hidden) tagInput.focus();
      });
      container.querySelector('#v2-space-tag-add').addEventListener('click', () => {
        addComposerTag(tagInput.value);
        tagInput.value = '';
        tagInput.focus();
      });
      tagInput.addEventListener('keydown', (ev) => {
        if (ev.key === 'Enter') {
          ev.preventDefault();
          addComposerTag(tagInput.value);
          tagInput.value = '';
        }
      });
    }

    if (spText && spChar) {
      spText.addEventListener('input', updatePostCount);
      container.querySelectorAll('[data-insert-tag]').forEach((chip) => {
        chip.addEventListener('click', () => addComposerTag(chip.getAttribute('data-insert-tag')));
      });
    }

    contentEl.addEventListener('click', async (ev) => {
      const tagBtn = ev.target.closest('[data-filter-tag]');
      if (tagBtn) {
        ev.stopPropagation();
        feedOptions.firstChild.value = '';
        activeTagFilter = tagBtn.getAttribute('data-filter-tag') || '';
        activeTab = currentSort || 'for_you';
        container.querySelectorAll('[data-sp-tab]').forEach((b) => b.classList.toggle('active', b.getAttribute('data-sp-tab') === activeTab));
        runActiveTab();
        return;
      }
      const infoBtn = ev.target.closest('[data-open-reel-info]');
      if (infoBtn && V2.openModal) {
        ev.stopPropagation();
        const key = infoBtn.getAttribute('data-open-reel-info') || '';
        const reelPos = infoBtn.getAttribute('data-reel-pos') || '—';
        const item = contentEl._reelItemsById ? contentEl._reelItemsById.get(key) : null;
        if (!item) return;
        if (item._isBetaPhoto) {
          const raw = item._rawBeta || item;
          const kb = V2.photoBeta ? V2.photoBeta.fmtKB(raw.envelope_bytes) : `${Math.round((raw.envelope_bytes || 0) / 1024)} KB`;
          const origKb = V2.photoBeta ? V2.photoBeta.fmtKB(raw.original_bytes) : '—';
          const codec = String(raw.codec || 'jpeg').toUpperCase();
          const tierMap = { tier_60: '60 KB Compact', tier_120: '120 KB Standard', tier_256: '256 KB High' };
          const tierLbl = tierMap[raw.tier_id] || raw.tier_id || '60 KB Compact';
          const demoFee = Number(raw.demo_fee_bct || 25);
          const authorDisp = (raw.author && raw.author.startsWith('BCT')) ? V2.shortAddr(raw.author) : (raw.author || 'BETA-GUEST');
          const createdStr = raw.created_at ? new Date(Number(raw.created_at) * 1000).toLocaleString() : '—';
          const body = `
            <div class="v2-info-sheet">
              <div class="v2-info-banner beta">
                <span class="material-symbols-outlined">science</span>
                <div>
                  <strong>BETA Sandbox · Off-Chain</strong>
                  <div>Not written to mainnet blocks yet · 0 real BCT charged</div>
                </div>
              </div>
              <div class="v2-info-grid">
                <div class="v2-info-tile">
                  <span>Format & Size</span>
                  <strong class="mono">${V2.esc(codec)} · ${V2.esc(kb)}</strong>
                  <small>${V2.esc(raw.width || '?')} × ${V2.esc(raw.height || '?')} px</small>
                </div>
                <div class="v2-info-tile">
                  <span>Compression</span>
                  <strong class="mono">${raw.savings_pct ? '-' + V2.esc(raw.savings_pct) + '%' : 'Binary'}</strong>
                  <small>${V2.esc(origKb)} → ${V2.esc(kb)}</small>
                </div>
                <div class="v2-info-tile">
                  <span>Tier & Fee</span>
                  <strong>${V2.esc(tierLbl)}</strong>
                  <small class="mono">${V2.esc(demoFee)} BCT demo (0 BCT)</small>
                </div>
                <div class="v2-info-tile">
                  <span>Block & Chunks</span>
                  <strong>BETA Pending</strong>
                  <small class="mono">${V2.esc(raw.chunk_count_32k || 1)} × 32 KB chunks</small>
                </div>
              </div>
              <div class="v2-info-rows">
                <div class="v2-info-row"><span>Stream Index</span><strong class="mono">${V2.esc(reelPos)}</strong></div>
                <div class="v2-info-row"><span>Author</span><strong class="mono">${V2.esc(authorDisp)}</strong></div>
                <div class="v2-info-row"><span>Media ID</span><strong class="mono">${V2.esc(String(raw.media_id || '').slice(0, 16))}…</strong></div>
                <div class="v2-info-row"><span>Envelope</span><strong class="mono">${V2.esc(raw.envelope_byte_hex || '0x83')} (${raw.deflate_used ? 'Deflate-Raw' : 'Raw'})</strong></div>
                <div class="v2-info-row"><span>EXIF / GPS</span><strong>Stripped</strong></div>
                <div class="v2-info-row"><span>Published</span><strong>${V2.esc(createdStr)}</strong></div>
              </div>
              <div class="v2-row between wrap" style="gap:8px;margin-top:4px;">
                <button type="button" class="v2-btn v2-btn-secondary sm" id="v2-info-open-explorer">
                  <span class="material-symbols-outlined" style="font-size:16px;">explore</span>
                  <span>Explorer</span>
                </button>
                <button type="button" class="v2-btn v2-btn-primary sm" id="v2-info-open-inspector">
                  <span class="material-symbols-outlined" style="font-size:16px;">biotech</span>
                  <span>Photo Inspector</span>
                </button>
              </div>
            </div>
          `;
          V2.openModal('Photo & Protocol Info', body);
          const mb = document.getElementById('v2-modal-body');
          mb?.querySelector('#v2-info-open-explorer')?.addEventListener('click', () => { V2.closeModal?.(); V2.navigate('explorer'); });
          mb?.querySelector('#v2-info-open-inspector')?.addEventListener('click', () => { V2.closeModal?.(); V2.navigate('photo-beta'); });
        } else {
          const pid = String(item.id || item.post_id || '');
          const authorAddr = item.author || item.address || '';
          const authorDisp = item.author_bns || item.author_name || V2.shortAddr(authorAddr);
          const royaltyOwner = item.royalty_owner || authorAddr;
          const earned = Number(item.author_earnings || 0);
          const likeCnt = item.likes_count ?? (Array.isArray(item.likes) ? item.likes.length : (item.likes || 0));
          const commentCnt = item.comments_count ?? item.comment_count ?? (Array.isArray(item.comments) ? item.comments.length : 0);
          const blkIdx = item.block_index ?? item.block ?? null;
          const tsVal = item.timestamp || item.created_at;
          const createdStr = tsVal ? new Date(Number(tsVal) * 1000).toLocaleString() : '—';
          const body = `
            <div class="v2-info-sheet">
              <div class="v2-info-banner chain">
                <span class="material-symbols-outlined">verified</span>
                <div>
                  <strong>Confirmed On-Chain · LockTrace Mainnet</strong>
                  <div>Immutably sealed with 20% creator royalty rights</div>
                </div>
              </div>
              <div class="v2-info-grid">
                <div class="v2-info-tile">
                  <span>Block</span>
                  <strong class="mono">${blkIdx !== null ? '#' + V2.esc(blkIdx) : 'Confirmed'}</strong>
                  <small>Layer-1 Mainnet</small>
                </div>
                <div class="v2-info-tile">
                  <span>Publish Fee</span>
                  <strong class="mono">0.10 BCT</strong>
                  <small>80% Treasury · 20% Pool</small>
                </div>
                <div class="v2-info-tile">
                  <span>Creator Earned</span>
                  <strong class="mono">+${V2.esc(V2.fmtNum(earned, 4))} BCT</strong>
                  <small>20% on-chain royalty</small>
                </div>
                <div class="v2-info-tile">
                  <span>Engagement</span>
                  <strong class="mono">${V2.esc(likeCnt)} ♥ · ${V2.esc(commentCnt)} 💬</strong>
                  <small>Verified interactions</small>
                </div>
              </div>
              <div class="v2-info-rows">
                <div class="v2-info-row"><span>Stream Index</span><strong class="mono">${V2.esc(reelPos)}</strong></div>
                <div class="v2-info-row"><span>Author</span><strong class="mono">${V2.esc(authorDisp)}</strong></div>
                <div class="v2-info-row"><span>Royalty Holder</span><strong class="mono">${V2.esc(V2.shortAddr(royaltyOwner))}</strong></div>
                <div class="v2-info-row"><span>Post ID</span><strong class="mono">${V2.esc(pid.slice(0, 18))}${pid.length > 18 ? '…' : ''}</strong></div>
                <div class="v2-info-row"><span>Published</span><strong>${V2.esc(createdStr)}</strong></div>
              </div>
              <div class="v2-row between wrap" style="gap:8px;margin-top:4px;">
                <button type="button" class="v2-btn v2-btn-secondary sm" id="v2-info-open-explorer">
                  <span class="material-symbols-outlined" style="font-size:16px;">explore</span>
                  <span>View in Explorer</span>
                </button>
                <button type="button" class="v2-btn v2-btn-primary sm" id="v2-info-open-history">
                  <span class="material-symbols-outlined" style="font-size:16px;">history</span>
                  <span>Post History</span>
                </button>
              </div>
            </div>
          `;
          V2.openModal('Post & Block Info', body);
          const mb = document.getElementById('v2-modal-body');
          mb?.querySelector('#v2-info-open-explorer')?.addEventListener('click', () => { V2.closeModal?.(); V2.navigate('explorer'); });
          mb?.querySelector('#v2-info-open-history')?.addEventListener('click', () => { V2.closeModal?.(); V2.navigate('post', { postId: pid, history: true, reels: true }); });
        }
        return;
      }

      const betaSocialBtn = ev.target.closest('[data-beta-social]');
      if (betaSocialBtn) {
        ev.stopPropagation();
        const act = betaSocialBtn.getAttribute('data-beta-social');
        if (act === 'like') {
          const liked = betaSocialBtn.classList.toggle('v2-liked');
          betaSocialBtn.setAttribute('aria-pressed', liked ? 'true' : 'false');
          const cntEl = betaSocialBtn.querySelector('[data-beta-like-cnt]');
          if (cntEl) cntEl.textContent = liked ? '1' : '0';
          V2.toast(liked ? 'Liked (BETA preview · 0 BCT)' : 'Like removed (BETA preview)');
        } else if (act === 'comment') {
          V2.toast('Comments for photo posts will activate with full on-chain launch (BETA).');
        } else if (act === 'tip') {
          V2.toast('Connect a wallet and publish with your address to receive on-chain tips (BETA).');
        }
        return;
      }

      const feedTextFocusBtn = ev.target.closest('[data-toggle-feed-text-focus]');
      if (feedTextFocusBtn) {
        if (ev.target.closest('a, [data-filter-tag]')) return;
        ev.stopPropagation();
        const host = feedTextFocusBtn.closest('.v2-post-media');
        if (host) {
          host.classList.remove('v2-photo-clean-mode');
          host.classList.toggle('v2-feed-text-focus');
        }
        return;
      }

      const textFocusBtn = ev.target.closest('[data-toggle-reel-text-focus]');
      if (textFocusBtn) {
        ev.stopPropagation();
        const host = textFocusBtn.closest('.v2-reel-photo-slide');
        if (host) {
          host.classList.remove('v2-photo-clean-mode');
          host.classList.toggle('v2-reel-text-focus');
        }
        return;
      }

      const cleanPhotoBtn = ev.target.closest('[data-toggle-photo-clean]');
      if (cleanPhotoBtn) {
        ev.stopPropagation();
        const host = cleanPhotoBtn.closest('.v2-reel-photo-slide, .v2-post-media');
        if (host) {
          if (host.classList.contains('v2-reel-text-focus')) {
            host.classList.remove('v2-reel-text-focus');
          } else if (host.classList.contains('v2-feed-text-focus')) {
            host.classList.remove('v2-feed-text-focus');
          } else {
            host.classList.toggle('v2-photo-clean-mode');
          }
        }
        return;
      }

      const openPhotoCompBtn = ev.target.closest('[data-open-space-photo-composer]');
      if (openPhotoCompBtn) {
        ev.stopPropagation();
        toggleSpacePhotoComposer(true);
        return;
      }

      const betaPhotoBtn = ev.target.closest('[data-open-beta-photo]');
      if (betaPhotoBtn && V2.photoBeta && typeof V2.photoBeta.openLightbox === 'function') {
        ev.stopPropagation();
        V2.photoBeta.openLightbox(betaPhotoBtn.getAttribute('data-open-beta-photo'));
        return;
      }

      const postBtn = ev.target.closest('[data-open-post]');
      if (postBtn) {
        V2.navigate('post', {postId:postBtn.dataset.openPost, history:postBtn.hasAttribute('data-history'), reels:reelsMode});
        return;
      }

      const likeBtn = ev.target.closest('[data-like-post]');
      if (likeBtn) {
        const pid = likeBtn.getAttribute('data-like-post');
        await V2.likePost(likeBtn, pid);
        return;
      }

    });

    const feedOptions = document.createElement('div');
    feedOptions.className = 'v2-row wrap';
    feedOptions.innerHTML = '<select class="v2-input" aria-label="Feed filter" style="width:auto"><option value="">All topics</option><option value="$">Financial tags</option><option value="@">Mentions</option></select><label><input type="checkbox"> Compact feed</label><select name="rank" aria-label="For You ranking" class="v2-input" style="width:auto"><option value="for_you">For You</option><option value="trending">Popular posts</option></select><label>Author<input class="v2-input" name="author" placeholder="Address or BNS" maxlength="80"></label>';
    searchBar.querySelector('.v2-search-footer').before(feedOptions);
    feedOptions.classList.add('v2-feed-options');
    feedOptions.querySelector('[name=rank]').addEventListener('change', () => {
      currentSort = activeTab = 'for_you';
      container.querySelectorAll('[data-sp-tab]').forEach(b => b.classList.toggle('active',b.dataset.spTab === activeTab));
      runActiveTab();
    });
    feedOptions.firstChild.addEventListener('change', e => { activeTagFilter = e.target.value; runActiveTab(); });
    feedOptions.querySelector('input').addEventListener('change', e => contentEl.classList.toggle('compact-feed', e.target.checked));
    const composeForm = container.querySelector('#v2-space-compose');
    if (composeForm) {
      composeForm.addEventListener('submit', async (ev) => {
        ev.preventDefault();
        const btn = container.querySelector('#v2-space-post-btn');
        if (spSelectedFile) {
          if (!spCompressed || !V2.photoBeta || typeof V2.photoBeta.uploadEnvelope !== 'function') {
            return V2.toast('Wait for photo compression to finish.', true);
          }
          btn.disabled = true;
          try {
            if (w && typeof V2.signAction === 'function') {
              await V2.signAction(`SPACE_PHOTO_BETA:${w.address}:${spCompressed.mediaIdHex || 'beta'}:${spSelectedTier}`, true);
            }
            const cap = (container.querySelector('#v2-space-text')?.value || '').trim();
            const tags = composerTags.length ? composerTags.slice() : ['#LockTrace'];
            await V2.photoBeta.uploadEnvelope(spCompressed, { tierId: spSelectedTier, caption: cap, tags });
            container.querySelector('#v2-space-text').value = '';
            composerTags.length = 0;
            renderSelectedTags();
            if (spChar) spChar.textContent = '0 / 280';
            clearInlinePhoto();
            V2.toast(w ? 'Signed & published to Space (BETA)!' : 'Photo published to Space (BETA)!');
            runActiveTab();
          } catch (err) {
            V2.toast((err && err.message) || 'Photo upload failed', true);
          } finally {
            btn.disabled = false;
          }
          return;
        }
        const text = postContent();
        const length = Array.from(text).length;
        if (length < 3 || length > 280) return V2.toast('Use 3 to 280 characters including tags.', true);
        btn.disabled = true;
        try {
          const bns_name = container.querySelector('#post-identity select')?.value || '';
          const auth = await V2.signAction(`SPACE_POST:${w.address}:${bns_name ? bns_name + ':' : ''}${text}`, true);
          const res = await V2.apiPost('/api/v1/space/post', { author: w.address, content: text, bns_name, ...auth });
          if (res.success === false) throw new Error(res.message || 'Publish failed');
          container.querySelector('#v2-space-text').value = '';
          composerTags.length = 0;
          renderSelectedTags();
          if (spChar) spChar.textContent = '0 / 280';
          void V2.refreshBalance(true);
          V2.toast('Published to Space!');
          runActiveTab();
        } catch (err) {
          V2.toast(err.message || 'Publish failed', true);
        } finally {
          btn.disabled = false;
        }
      });
    }

    void addIdentity(container.querySelector('#post-identity'), w, container.querySelector('#v2-space-id-trigger'));
    if (composeBox) {
      const voices = document.createElement('button');
      voices.type = 'button';
      voices.className = 'v2-btn v2-btn-secondary xs';
      voices.textContent = 'Suggested voices';
      voices.addEventListener('click', () => V2.inspect('Suggested voices', '/api/v1/space/suggested-voices?viewer=' + encodeURIComponent(w.address)));
      composeBox.append(voices);
    }
    if (opts.quote && spText) {
      // Quoting needs the composer; switch to the feed for this visit without changing the saved preference.
      reelsMode = false;
      if (reelsToggleBtn) {
        reelsToggleBtn.classList.remove('active');
        reelsToggleBtn.setAttribute('aria-pressed', 'false');
      }
      runActiveTab();
      spText.value = opts.quote;
      updatePostCount();
      spText.focus();
    } else runActiveTab();
  };

  /* ── 5b. DEDICATED POST VIEW (#post/<id>) ── */
  function personLink(address, handle, anonymous = false) {
    if (anonymous || !address || address === 'anonymous' || handle === 'anonymous') return '<span>Anonymous</span>';
    return `<button type="button" class="v2-person" data-open-profile="${V2.esc(address)}">${V2.esc(handle || V2.shortAddr(address))}</button>`;
  }

  V2.postTimeline = p => {
    const original = p.original_author || p.author;
    const anonymous = p.is_anonymous || original === 'anonymous' || p.author_bns === 'anonymous';
    const author = personLink(original, p.original_author_bns || (original === p.author ? p.author_bns : ''), anonymous);
    const events = [{title:'Published', text:author, time:p.timestamp || p.created_at, block:p.block_index, hash:p.tx_hash}];
    for (const tr of p.royalty_transfers || []) {
      events.push({title:tr.bulk ? 'Rights transferred in bulk' : 'Rights transferred',
        text:personLink(tr.from_address,tr.from_bns,anonymous && tr === p.royalty_transfers[0]) +
          ' → ' + personLink(tr.to_address,tr.to_bns), time:tr.timestamp, block:tr.block_index, hash:tr.tx_hash});
    }
    for (const c of p.comments || []) {
      events.push({title:'Comment', text:personLink(c.commenter || c.author,c.commenter_bns || c.author_bns,c.is_anonymous),
        time:c.timestamp || c.created_at, block:c.block_index, hash:c.tx_hash});
    }
    return events.sort((a,b) => Number(b.time || 0) - Number(a.time || 0)).map(event => {
      const date = new Date(Number(event.time)*1000);
      const stamp = event.time && Number.isFinite(date.getTime()) ? date.toLocaleString() : '';
      return `<li><strong>${event.title}</strong><div>${event.text}</div><small>${V2.esc(stamp)}${event.block != null ? ' · Block #' + V2.esc(event.block) : ''}</small>
        ${event.hash ? `<button type="button" class="v2-tx-link" data-open-tx="${V2.esc(event.hash)}">View transaction <span class="material-symbols-outlined">north_east</span></button>` : ''}</li>`;
    }).join('');
  };

  P.post = async function renderPostPage(container, opts = {}) {
    container.className = 'v2-container narrow';
    const postId = String((opts && opts.postId) || '').trim();
    if (!postId) {
      container.innerHTML = `<div class="v2-empty"><span class="material-symbols-outlined">article</span><div class="v2-empty-title">Post not found</div><button type="button" class="v2-btn v2-btn-primary sm" data-nav="space">Back to Space</button></div>`;
      return;
    }

    container.innerHTML = `<div id="v2-post-detail-wrap" class="v2-stack">${V2.skeletonRows(3)}</div>`;
    const wrap = container.querySelector('#v2-post-detail-wrap');

    let panel = opts.history ? 'history' : 'comments';
    let newest = true;
    const loadDetail = async () => {
      try {
        const isGuest = Boolean(V2.isGuestSharedLocked && V2.isGuestSharedLocked());
        const [res, intRes] = await Promise.all([
          V2.apiGet('/api/v1/space/post/' + encodeURIComponent(postId), { force: true, ttl: 0 }),
          isGuest ? V2.apiGet('/api/v1/frontend/integrity').catch(() => null) : Promise.resolve(null),
          isGuest ? V2.refreshNetwork().catch(() => null) : Promise.resolve(null)
        ]);
        const p = res.data || res.post || res;
        const st = V2.state.stats || {};
        const intOk = intRes?.data?.verified === true && !intRes.data.dev_mode;
        const w = V2.state.wallet;
        const comments = Array.isArray(p.comments) ? p.comments : [];
        const likers = Array.isArray(p.likers_details) ? p.likers_details : [];
        const authorAddr = p.author || p.address || '';
        const authorName = p.author_bns || V2.shortAddr(authorAddr, 10, 8);
        const avUrl = V2.safeAvatarUrl((p.author_avatar && p.author_avatar.image_url) || '');
        const avBg = (p.author_avatar && p.author_avatar.bg_color) || 'var(--v2-surface-high)';
        const earned = Number(p.author_earnings || 0);
        const royaltyOwner = p.royalty_owner || authorAddr;
        const isRoyaltyOwner = Boolean(w && royaltyOwner && royaltyOwner.toLowerCase() === w.address.toLowerCase());
        const remTransfers = p.royalty_transfers_remaining_year ?? '—';
        const isLiked = Boolean(
          (V2.state.likedIds && V2.state.likedIds.has('post:' + postId))
          || (w && (V2.hasAddress(likers, w.address) || V2.hasAddress(p.likes, w.address)))
        );
        const likeCnt = p.likes_count ?? (Array.isArray(p.likes) ? p.likes.length : likers.length);

        const reel = opts.reels ?? prefersReels();
        const original = p.original_author || authorAddr;
        const originalName = p.original_author_bns || (original === authorAddr ? authorName : '');
        const royaltyName = p.royalty_owner_bns || (royaltyOwner === authorAddr ? authorName : '');
        const renderComments = () => comments.map((c,index) => ({c,index})).sort((a,b) =>
          (newest ? -1 : 1) * (Number(a.c.timestamp || a.c.created_at || 0) - Number(b.c.timestamp || b.c.created_at || 0))).map(({c,index}) => {
          const addr = c.commenter || c.author || c.address;
          const avatar = c.is_anonymous ? '' : V2.safeAvatarUrl(c.commenter_avatar?.image_url);
          const color = /^#[0-9a-f]{6}$/i.test(c.commenter_avatar?.bg_color) ? c.commenter_avatar.bg_color : 'var(--v2-surface-container)';
          return `<article class="v2-reply">
            <span class="v2-avatar" style="background:${color}">${avatar ? `<img alt="" src="${V2.esc(avatar)}">` : '<span class="material-symbols-outlined">person</span>'}</span>
            <div><div class="v2-reply-head">${personLink(addr,c.commenter_bns || c.author_bns,c.is_anonymous)}
              <small>${V2.esc(V2.timeAgo(c.timestamp || c.created_at))}</small></div>
              <p>${V2.esc(c.content || c.text || '')}</p>
              ${w && !c.is_anonymous && c.commenter_bns !== 'anonymous' && addr && addr !== 'anonymous' ? `<button type="button" class="v2-person" data-comment-reply="${index}">Reply</button>` : ''}
            </div></article>`;
        }).join('') || '<p class="v2-ledger-empty">No comments yet.</p>';

        wrap.innerHTML = `
          ${isGuest ? `
            <header class="v2-guest-verify-bar">
              <div class="v2-row between wrap" style="gap:8px;">
                <div class="v2-row" style="gap:8px;">
                  <span class="v2-brand-icon" style="width:28px;height:28px;border-radius:8px;">
                    <svg width="15" height="15" viewBox="0 0 36 36" fill="none">
                      <path d="M18 4L30 11V25L18 32L6 25V11L18 4Z" stroke="currentColor" stroke-width="2.6" stroke-linejoin="round"></path>
                      <circle cx="18" cy="18" r="3.4" fill="currentColor"></circle>
                    </svg>
                  </span>
                  <div>
                    <div style="font-weight:700;font-size:13.5px;line-height:1.2;">BlocTag · LockTrace MainNet</div>
                    <div class="mono" style="font-size:11px;color:var(--v2-text-muted);">Block Height #${V2.esc(V2.fmtNum(st.total_blocks ?? 0, 0))} · locktrace.space</div>
                  </div>
                </div>
                <button type="button" class="v2-btn v2-btn-primary xs" id="v2-guest-top-pwa">
                  <span class="material-symbols-outlined" style="font-size:14px;">install_mobile</span>
                  <span>Get App</span>
                </button>
              </div>
              <div class="v2-row wrap" style="gap:6px;">
                <span class="v2-chip ${intOk ? 'ok' : 'info'}">
                  <span class="material-symbols-outlined" style="font-size:13px;">verified_user</span>
                  <span>${intOk ? 'Classic integrity verified' : 'Classic integrity unverified'}</span>
                </span>
                ${p.block_index ? `<span class="v2-chip mono">Sealed Block #${V2.esc(p.block_index)}</span>` : ''}
                ${p.tx_hash ? `<span class="v2-chip mono">Tx ${V2.esc(V2.shortAddr(p.tx_hash, 8, 6))}</span>` : ''}
              </div>
            </header>
          ` : ''}

          <article class="v2-card v2-stack v2-thread-post ${reel ? 'is-reel' : ''}" ${reel ? `style="background:${reelUniqueBg(postId,authorAddr)}"` : ''}>
            <div class="v2-row between wrap">
              <div class="v2-row">
                <span class="v2-avatar" style="background:${V2.esc(avBg)}">${avUrl ? `<img src="${V2.esc(avUrl)}" alt="">` : '<span class="material-symbols-outlined">person</span>'}</span>
                <div>${personLink(authorAddr,authorName,p.is_anonymous)}<br><small>${V2.esc(V2.timeAgo(p.timestamp || p.created_at))}</small></div>
              </div>
              <span class="v2-earn-chip mono">${V2.esc(V2.fmtNum(earned, 4))} BCT earned</span>
            </div>
            <div class="v2-post-body" style="font-size:15.5px;line-height:1.6;">${postBody(p.content || p.text || '')}</div>${V2.postPreview(p.content || p.text)}
            ${original !== authorAddr && !p.is_anonymous ? `<small>Originally by ${personLink(original,originalName)}</small>` : ''}
            <div class="v2-post-actions between wrap" style="padding-top:10px;border-top:1px solid var(--v2-border-subtle);">
              <div class="v2-row" style="gap:8px;">
                <button type="button" class="v2-like-pill ${isLiked ? 'v2-liked' : ''}" id="v2-pd-like-btn" aria-pressed="${isLiked}" aria-label="Like post for 0.01 BCT">
                  <span class="material-symbols-outlined">favorite</span>
                  <span data-like-cnt>${V2.esc(likeCnt)}</span>
                </button>
                ${w ? '<button type="button" class="v2-btn v2-btn-secondary xs" id="quote-post">Quote</button>' : ''}
              </div>
              <div class="v2-row" style="gap:6px;">
                ${(!w || royaltyOwner.toLowerCase() !== w.address.toLowerCase()) ? `
                  <button type="button" class="v2-btn v2-btn-secondary xs" data-tip-addr="${V2.esc(royaltyOwner)}" data-tip-label="${V2.esc(authorName)}">
                    <span class="material-symbols-outlined" style="font-size:15px;color:var(--v2-primary);">payments</span>
                    <span>Tip</span>
                  </button>
                ` : ''}
                ${isRoyaltyOwner ? `
                  <button type="button" class="v2-btn v2-btn-secondary xs" data-transfer-asset="${V2.esc(postId)}" data-transfer-type="post_royalty" data-transfer-title="Post ${V2.esc(postId)}" data-transfer-meta="Earned: ${V2.esc(V2.fmtNum(earned, 4))} BCT · ${V2.esc(remTransfers)}/${V2.esc(p.royalty_transfers_max_year ?? '—')} transfers left">
                    <span class="material-symbols-outlined" style="font-size:15px;">swap_horiz</span>
                    <span>Transfer</span>
                  </button>
                ` : ''}
                <button type="button" class="v2-btn v2-btn-secondary xs" data-share-hash="post/${V2.esc(postId)}" data-share-title="LockTrace Space Post" data-share-text="${V2.esc((p.content || '').slice(0, 100))}">
                  <span class="material-symbols-outlined" style="font-size:15px;">share</span>
                  <span>Share</span>
                </button>
              </div>
            </div>
          </article>

          <section class="v2-card v2-thread">
            <div class="v2-thread-tabs" role="group" aria-label="Post sections">
              <button type="button" data-thread="comments">Comments ${comments.length}</button>
              <button type="button" data-thread="history">History</button>
              <button type="button" data-thread="likes">Likes ${V2.esc(likeCnt)}</button>
            </div>
            <div data-panel="history" hidden>
              <h3>Royalty rights</h3>
              <div class="v2-rights">
                <div>Original author <strong>${personLink(original,originalName,p.is_anonymous)}</strong></div>
                <div>Current holder <strong>${personLink(royaltyOwner,royaltyName)}</strong></div>
              </div>
              <p>${p.royalty_redirected_to_treasury ? 'Royalties go to the treasury because the holder wallet was burned.' : 'The holder receives royalties from new likes and comments.'}</p>
              <small>${V2.esc(remTransfers)} of ${V2.esc(p.royalty_transfers_max_year ?? '—')} transfers available in the rolling 365-day window.</small>
              <h3>Post history</h3>
              <ol class="v2-timeline">${V2.postTimeline(p)}</ol>
            </div>
            <div class="v2-stack" data-panel="likes" hidden>
              ${!likers.length ? '<p class="v2-ledger-empty">No profiles to show.</p>' : ''}
                ${likers.map((lk) => `
                  <button type="button" class="v2-list-item clickable" data-open-profile="${V2.esc(lk.address)}" style="width:100%;text-align:left;">
                    <div class="v2-row">
                      <span class="v2-avatar" style="width:30px;height:30px;background:${V2.esc((lk.avatar && lk.avatar.bg_color) || 'var(--v2-surface-high)')};">
                        ${V2.safeAvatarUrl(lk.avatar && lk.avatar.image_url) ? `<img src="${V2.esc(V2.safeAvatarUrl(lk.avatar.image_url))}" alt="">` : `<span class="material-symbols-outlined" style="font-size:16px;">person</span>`}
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
            <div data-panel="comments">
              ${w ? `<form class="v2-stack" id="v2-pd-comment-form">
                <div class="v2-row wrap" id="comment-identity"></div>
                <textarea class="v2-textarea" id="v2-pd-comment-input" maxlength="300" rows="2" aria-label="Write a comment" placeholder="Write a comment…" required></textarea>
                <div class="v2-row between">
                  <small><span id="comment-size">0</span>/300 · 0.02 BCT</small>
                  <button type="submit" class="v2-btn v2-btn-primary sm" id="v2-pd-comment-btn">Send</button>
                </div>
              </form>` : ''}
              ${comments.length > 1 ? '<button type="button" id="comment-order" class="v2-person"></button>' : ''}
              <div id="thread-comments">${renderComments()}</div>
            </div>
          </section>

          ${V2.isGuestSharedLocked && V2.isGuestSharedLocked() ? `
            <section class="v2-card hero v2-stack" style="text-align:center;align-items:center;">
              <div class="v2-row" style="gap:6px;color:var(--v2-primary);font-weight:700;font-size:14px;">
                <span class="material-symbols-outlined">install_mobile</span>
                <span>Shared Post · Guest Preview</span>
              </div>
              <p class="v2-page-sub" style="margin:0;max-width:360px;">Install the LockTrace App (PWA) to like, comment, tip creators, and explore the full LockTrace Space &amp; Wallet.</p>
              <button type="button" class="v2-btn v2-btn-primary sm" id="v2-pd-pwa-cta">
                <span class="material-symbols-outlined">download</span>
                <span>Install LockTrace App</span>
              </button>
            </section>
          ` : ''}

        `;
        const selectPanel = key => {
          panel = key;
          wrap.querySelectorAll('[data-thread]').forEach(b => b.setAttribute('aria-pressed',String(b.dataset.thread === panel)));
          wrap.querySelectorAll('[data-panel]').forEach(el => { el.hidden = el.dataset.panel !== panel; });
        };
        selectPanel(panel);
        if (opts.history && panel === 'history' && wrap.isConnected) {
          wrap.querySelector('.v2-thread').scrollIntoView({block:'start'});
        }
        wrap.querySelectorAll('[data-thread]').forEach(b => b.addEventListener('click', () => selectPanel(b.dataset.thread)));
        const order = wrap.querySelector('#comment-order');
        if (order) {
          const updateOrder = () => { order.textContent = newest ? 'Newest first ↓' : 'Oldest first ↑'; };
          updateOrder();
          order.addEventListener('click', () => {
            newest = !newest;
            updateOrder();
            wrap.querySelector('#thread-comments').innerHTML = renderComments();
          });
        }
        const commentInput = wrap.querySelector('#v2-pd-comment-input');
        commentInput?.addEventListener('input', () => {
          wrap.querySelector('#comment-size').textContent = String(commentInput.value.length);
        });

        const pwaCta = wrap.querySelector('#v2-pd-pwa-cta');
        if (pwaCta) pwaCta.addEventListener('click', () => V2.openPwaGateModal());
        const guestTopPwa = wrap.querySelector('#v2-guest-top-pwa');
        if (guestTopPwa) guestTopPwa.addEventListener('click', () => V2.openPwaGateModal());

        const lBtn = wrap.querySelector('#v2-pd-like-btn');
        if (lBtn) {
          lBtn.addEventListener('click', async () => {
            if (V2.isGuestSharedLocked && V2.isGuestSharedLocked()) {
              V2.openPwaGateModal('Install the LockTrace App (PWA) to like posts and earn rewards.');
              return;
            }
            if (await V2.likePost(lBtn, postId)) wrap.querySelector('[data-thread=likes]').textContent = 'Likes ' + lBtn.querySelector('[data-like-cnt]').textContent;
          });
        }

        void addIdentity(wrap.querySelector('#comment-identity'), w);
        wrap.querySelectorAll('[data-filter-tag]').forEach(b => b.addEventListener('click', () => V2.navigate('space', {tag:b.dataset.filterTag})));
        wrap.querySelector('#quote-post')?.addEventListener('click', () => V2.navigate('space', {
          quote: '🔁 Quote: ' + (p.author_bns || 'Author') + ' (' + authorAddr + ')\n"' + String(p.content || '').slice(0,140) + '"\n\n'
        }));
        wrap.querySelector('#thread-comments').addEventListener('click', ev => {
          const b = ev.target.closest('[data-comment-reply]');
          if (!b || !commentInput) return;
          const c = comments[Number(b.dataset.commentReply)];
          const prefix = '@' + (c.commenter_bns || c.author_bns || c.commenter || c.author || c.address) + ' ';
          if (!commentInput.value.startsWith(prefix)) {
            if (commentInput.value.length + prefix.length > 300) return V2.toast('Not enough room for a mention.', true);
            commentInput.value = prefix + commentInput.value;
            commentInput.dispatchEvent(new Event('input'));
          }
          commentInput.focus();
        });
        const cForm = wrap.querySelector('#v2-pd-comment-form');
        if (cForm) {
          cForm.addEventListener('submit', async (ev) => {
            ev.preventDefault();
            const txt = wrap.querySelector('#v2-pd-comment-input').value.trim();
            if (!txt) return;
            const cBtn = wrap.querySelector('#v2-pd-comment-btn');
            cBtn.disabled = true;
            try {
              const bns_name = wrap.querySelector('#comment-identity select')?.value || '';
              if (!w || V2.state.wallet !== w) throw new Error('Wallet changed. Reopen this post.');
              const auth = await V2.signAction(`SPACE_COMMENT:${w.address}:${postId}:${bns_name ? bns_name + ':' : ''}${txt}`, true);
              if (V2.state.wallet !== w) throw new Error('Wallet changed. Reopen this post.');
              const r = await V2.apiPost('/api/v1/space/comment', {
                commenter: w.address, bns_name,
                post_id: postId,
                content: txt,
                ...auth
              });
              if (r.success === false) throw new Error(r.message || 'Comment failed');
              void V2.refreshBalance(true);
              V2.toast('Comment published on-chain!');
              await loadDetail();
            } catch (err) { V2.toast(err.message || 'Comment failed', true); }
            finally { cBtn.disabled = false; }
          });
        }
      } catch (_e) {
        wrap.innerHTML = `<div class="v2-empty"><div class="v2-empty-desc">Unable to load post details.</div></div>`;
      }
    };

    await loadDetail();
  };

  /* ── 6. ROOMS ── */
  P.rooms = async function renderRooms(container, opts = {}) {
    container.className = 'v2-container';
    container.innerHTML = `<div id="v2-rooms-body" class="v2-stack">${V2.skeletonRows(4)}</div>`;

    const body = container.querySelector('#v2-rooms-body');
    const roomState = opts.roomState || { query: '', sort: 'active', liked: new Set() };
    const likedTopics = roomState.liked;
    const openParent = (roomId = '') => {
      const previous = V2.state.navHistory.at(-1);
      if (previous?.page === 'rooms' && !previous.opts.topicId &&
          (previous.opts.roomId || '') === roomId) return V2.goBack();
      return V2.navigate('rooms', {roomId, roomState, _isBack:true});
    };

    const avatarFields = `
      <div class="v2-stack">
        <strong>Room avatar</strong>
        <small>Optional at creation. Once sealed, the artwork and background are permanent.</small>
        <input type="hidden" name="art" value="">
        <input type="hidden" name="color" value="#FFFFFF">
        <div class="v2-art-picker">Loading artwork…</div>
      </div>`;
    async function populateArt(form) {
      const host = form.querySelector('.v2-art-picker');
      if (host.dataset.loaded) return;
      host.dataset.loaded = '1';
      try {
        const {data} = await V2.apiGet('/api/v1/avatars/catalog');
        if (!form.isConnected) return;
        V2.avatarPicker(host, data, (id, color) => {
          form.elements.art.value = id;
          form.elements.color.value = color;
        }, true);
      } catch (_) {
        delete host.dataset.loaded;
        host.textContent = 'Avatar catalog unavailable. Reopen to retry.';
      }
    }
    const artSelection = form => {
      const avatar_base_id = form.elements.art.value.toUpperCase();
      const avatar_bg_color = form.elements.color.value.toUpperCase();
      return {avatar_base_id, avatar_bg_color, tag:avatar_base_id ? avatar_base_id + '-' + avatar_bg_color.slice(1) : 'NONE'};
    };
    const openCreateRoomModal = () => {
      if (!V2.state.wallet) { V2.toast('Connect a wallet to create a room.', true); return; }
      V2.openModal('Create Room', `
        <form class="v2-stack" id="v2-create-room-form">
          <div class="v2-field">
            <label class="v2-label" for="v2-rm-name">Room Name</label>
            <input class="v2-input" id="v2-rm-name" type="text" maxlength="40" placeholder="e.g. LockTrace Builders" required>
          </div>
          <div class="v2-field">
            <label class="v2-label" for="v2-rm-desc">Description</label>
            <textarea class="v2-textarea" id="v2-rm-desc" maxlength="240" placeholder="What is this room about?" required></textarea>
          </div>
          ${avatarFields}
          <button type="submit" class="v2-btn v2-btn-primary block" id="v2-rm-submit">Review cost</button>
        </form>
      `);
      const f = document.getElementById('v2-create-room-form');
      if (f) void populateArt(f);
      if (f) {
        f.addEventListener('submit', async (ev) => {
          ev.preventDefault();
          const name = document.getElementById('v2-rm-name').value.trim();
          const desc = document.getElementById('v2-rm-desc').value.trim();
          const btn = document.getElementById('v2-rm-submit');
          btn.disabled = true;
          try {
            const {avatar_base_id, avatar_bg_color, tag} = artSelection(f);
            const w = V2.state.wallet;
            const qRes = await V2.apiGet('/api/v1/rooms/quote?name=' + encodeURIComponent(name) + '&has_avatar=' + Boolean(avatar_base_id), {force:true,ttl:0});
            const q = qRes.data;
            if (!f.isConnected || w !== V2.state.wallet) return;
            if (!q?.available || !q.slug || !Number.isFinite(q.total_cost)) throw new Error('Room unavailable.');
            const balance = await V2.refreshBalance(true);
            if (!balance || balance.balance < q.total_cost) throw new Error('Check your available balance.');
            if (!f.isConnected || w !== V2.state.wallet) return;
            if (tag !== artSelection(f).tag || name !== f.querySelector('#v2-rm-name').value.trim() ||
                desc !== f.querySelector('#v2-rm-desc').value.trim()) throw new Error('Room details changed. Review again.');
            const parent = f.parentElement;
            if (!await V2.review('Create room', [['Name',name], ['Description',desc],
              ['Permanent avatar',tag], ['Base fee',V2.fmtBct(q.base_fee)], ['Total',V2.fmtBct(q.total_cost)],
              ['Remaining',V2.fmtBct(balance.balance - q.total_cost)]])) {
              if (w === V2.state.wallet && container.isConnected && document.getElementById('v2-new-room-btn')) {
                V2.openModal('Create Room', '');
                parent.replaceChildren(f);
                if (!f.querySelector('[data-art]')) {
                  delete f.querySelector('.v2-art-picker').dataset.loaded;
                  void populateArt(f);
                }
              }
              return;
            }
            if (w !== V2.state.wallet) throw new Error('Wallet changed.');
            const auth = await V2.signAction(`ROOM_CREATE:${w.address}:${q.slug}:${desc}:${tag}`, true);
            if (w !== V2.state.wallet) throw new Error('Wallet changed.');
            const r = await V2.apiPost('/api/v1/rooms', {creator:w.address, name, description:desc, avatar_base_id, avatar_bg_color, ...auth});
            if (r.success === false) throw new Error(r.message || 'Room creation failed');
            V2.toast('Room created!');
            V2.closeModal();
            loadRoomList();
          } catch (err) { V2.toast(err.message || 'Room creation failed', true); }
          finally { btn.disabled = false; }
        });
      }
    };

    const upvoteTopic = async (tid, btnEl) => {
      if (!V2.state.wallet) { V2.toast('Connect a wallet to like topics.', true); return; }
      if (btnEl) btnEl.disabled = true;
      try {
        const w = V2.state.wallet;
        const auth = await V2.signAction(`ROOM_UPVOTE:${w.address}:${tid}`, true);
        const r = await V2.apiPost('/api/v1/rooms/topics/' + encodeURIComponent(tid) + '/upvote', { voter: w.address, ...auth });
        if (r.success === false) throw new Error(r.message || 'Like failed');
        if (V2.state.likedIds) V2.state.likedIds.add('topic:' + tid);
        likedTopics.add(String(tid));
        if (btnEl) {
          btnEl.classList.add('v2-liked');
          const cntEl = btnEl.querySelector('[data-like-cnt]');
          const srvCnt = r.data && (r.data.upvotes_count ?? (Array.isArray(r.data.upvotes) ? r.data.upvotes.length : null));
          if (cntEl) cntEl.textContent = srvCnt != null ? String(srvCnt) : String(Number(cntEl.textContent || 0) + 1);
        }
        V2.toast('Topic liked!');
      } catch (err) {
        V2.toast(err.message || 'Like failed', true);
      } finally {
        if (btnEl) btnEl.disabled = false;
      }
    };

    let roomQuery = roomState.query, roomSort = roomState.sort;
    const loadRoomList = async () => {
      body.innerHTML = `
        <div class="v2-room-bar">
          <div style="min-width:0;flex:1;">
            <div class="v2-room-bar-title">Rooms</div>
            <div class="v2-room-bar-sub v2-truncate">Community rooms, on-chain topics &amp; replies</div>
          </div>
          <button type="button" class="v2-btn v2-btn-primary sm" id="v2-new-room-btn" style="white-space:nowrap;flex-shrink:0;">
            <span class="material-symbols-outlined" style="font-size:17px;">add</span>
            <span>New Room</span>
          </button>
        </div>
        <form class="v2-row wrap" id="room-filter">
          <input class="v2-input" style="flex:1;min-width:120px" name="query" type="search" aria-label="Room name" maxlength="64" placeholder="Find rooms" value="${V2.esc(roomQuery)}">
          <select class="v2-input" style="width:auto" name="sort" aria-label="Sort rooms"><option value="active">Active</option><option value="newest">Newest</option><option value="topics">Topics</option></select>
          <button class="v2-btn v2-btn-primary sm">Search</button>
        </form>
        <div id="v2-rooms-list-wrap">${V2.skeletonRows(4)}</div>
      `;
      body.querySelector('#v2-new-room-btn').addEventListener('click', openCreateRoomModal);
      const filter = body.querySelector('#room-filter');
      filter.elements.sort.value = roomSort;
      filter.addEventListener('submit', ev => {
        ev.preventDefault();
        roomQuery = filter.elements.query.value.trim();
        roomSort = filter.elements.sort.value;
        Object.assign(roomState, {query:roomQuery, sort:roomSort});
        loadRoomList();
      });
      const wrap = body.querySelector('#v2-rooms-list-wrap');
      try {
        const res = await V2.apiGet('/api/v1/rooms?' + new URLSearchParams({sort:roomSort,q:roomQuery,limit:100}));
        const rooms = V2.unwrapList(res, 'rooms');
        if (!rooms.length) {
          wrap.innerHTML = `<div class="v2-empty"><span class="material-symbols-outlined">forum</span><div class="v2-empty-title">No rooms yet</div></div>`;
          return;
        }
        wrap.innerHTML = `<div class="v2-grid-2">${rooms.map((r) => {
          const avUrl = V2.safeAvatarUrl((r.avatar && r.avatar.image_url) || r.avatar_url || '');
          return `
            <button type="button" class="v2-card clickable" data-room-id="${V2.esc(r.id || r.room_id)}" style="text-align:left;cursor:pointer;">
              <div class="v2-row between">
                <div class="v2-row" style="min-width:0;flex:1;">
                  <span class="v2-avatar" style="background:${V2.esc(r.avatar?.bg_color || 'var(--v2-surface-high)')}">${avUrl ? `<img src="${V2.esc(avUrl)}" alt="" loading="lazy">` : `<span class="material-symbols-outlined">tag</span>`}</span>
                  <div style="min-width:0;flex:1;">
                    <div class="v2-truncate" style="font-weight:600;font-size:14.5px;">${V2.esc(r.name || r.title || 'Room')}</div>
                    <div style="font-size:11.5px;color:var(--v2-text-muted);">${V2.esc(r.topics_count ?? r.topic_count ?? 0)} topics${Number(r.creator_earnings || 0) > 0 ? ` · <span class="mono" style="color:var(--v2-primary);">+${V2.esc(V2.fmtNum(r.creator_earnings, 2))} BCT</span>` : ''} · ${V2.esc(V2.timeAgo(r.last_activity || r.created_at))}</div>
                  </div>
                </div>
                <span class="material-symbols-outlined" style="color:var(--v2-text-muted);">chevron_right</span>
              </div>
              ${r.description ? `<p style="margin:8px 0 0;font-size:12.5px;color:var(--v2-text-secondary);">${V2.esc(r.description)}</p>` : ''}
            </button>
          `;
        }).join('')}</div>`;
      } catch (_e) {
        wrap.innerHTML = `<div class="v2-empty"><div class="v2-empty-desc">Unable to load rooms.</div></div>`;
      }
    };

    const loadTopicDetail = async (roomId, topicId) => {
      body.innerHTML = V2.skeletonRows(3);
      try {
        const res = await V2.apiGet('/api/v1/rooms/topics/' + encodeURIComponent(topicId), { force: true, ttl: 0 });
        const t = res.data || res;
        const replies = Array.isArray(t.replies) ? t.replies : [];
        const tid = String(t.id || t.topic_id || topicId).trim();
        const myAddr = V2.state.wallet && V2.state.wallet.address;
        const isLiked = likedTopics.has(tid)
          || Boolean(V2.state.likedIds && V2.state.likedIds.has('topic:' + tid))
          || Boolean(myAddr && V2.hasAddress && V2.hasAddress(t.upvotes, myAddr))
          || Boolean(t.liked_by_me || t.upvoted_by_me);
        const upvoteCnt = t.upvotes_count ?? (Array.isArray(t.upvotes) ? t.upvotes.length : (t.upvotes || 0));
        const tEarned = Number(t.author_earnings || 0);
        const tAuthorName = t.author_bns || V2.shortAddr(t.author);
        body.innerHTML = `
          <div class="v2-room-bar">
            <div class="v2-row" style="min-width:0;flex:1;gap:8px;">
              <button type="button" class="v2-icon-btn" id="v2-topic-back" aria-label="Back to Room" title="Back to Room" style="width:34px;height:34px;flex-shrink:0;">
                <span class="material-symbols-outlined" style="font-size:18px;">arrow_back</span>
              </button>
              <div style="min-width:0;flex:1;">
                <div class="v2-room-bar-title v2-truncate">${V2.esc(t.title || 'Topic')}</div>
                <div class="v2-room-bar-sub v2-truncate">${V2.esc(tAuthorName)} · ${V2.esc(V2.timeAgo(t.timestamp || t.created_at))}</div>
              </div>
            </div>
            <div class="v2-row" style="gap:5px;flex-shrink:0;">
              <button type="button" class="v2-like-pill ${isLiked ? 'v2-liked' : ''}" id="v2-topic-upvote" aria-label="Like Topic" title="Like Topic">
                <span class="material-symbols-outlined">favorite</span>
                <span data-like-cnt>${V2.esc(upvoteCnt)}</span>
              </button>
              ${(!myAddr || String(t.author || '').toLowerCase() !== myAddr.toLowerCase()) ? `
                <button type="button" class="v2-icon-btn" data-tip-addr="${V2.esc(t.author || '')}" data-tip-label="${V2.esc(tAuthorName)}" aria-label="Tip Author" title="Tip Author" style="width:34px;height:34px;">
                  <span class="material-symbols-outlined" style="font-size:17px;color:var(--v2-primary);">payments</span>
                </button>
              ` : ''}
              <button type="button" class="v2-icon-btn" data-share-hash="rooms/${V2.esc(roomId)}/${V2.esc(tid)}" data-share-title="${V2.esc(t.title || 'LockTrace Topic')}" data-share-text="${V2.esc((t.content || '').slice(0, 100))}" aria-label="Share Topic" title="Share Topic" style="width:34px;height:34px;">
                <span class="material-symbols-outlined" style="font-size:17px;">share</span>
              </button>
              ${V2.state.wallet ? `
                <button type="button" class="v2-icon-btn" id="v2-toggle-reply-btn" aria-label="Write Reply" title="Write Reply" style="width:34px;height:34px;">
                  <span class="material-symbols-outlined" style="font-size:18px;">reply</span>
                </button>
              ` : ''}
            </div>
          </div>

          <section class="v2-card v2-stack">
            ${tEarned > 0 ? `
              <div class="v2-row between">
                <button type="button" data-open-profile="${V2.esc(t.author || '')}" style="background:none;border:none;color:var(--v2-primary);font-weight:600;font-size:13px;cursor:pointer;padding:0;">${V2.esc(tAuthorName)}</button>
                <span class="v2-earn-chip mono"><span class="material-symbols-outlined">toll</span><span>+${V2.esc(V2.fmtNum(tEarned, 4))} BCT</span></span>
              </div>
            ` : ''}
            <div class="v2-post-body" style="margin:0;">${V2.esc(t.content || '')}</div>
          </section>

          ${V2.state.wallet ? `
            <form class="v2-card compact v2-stack" id="v2-topic-reply-form" hidden>
              <div class="v2-row between" id="v2-reply-target-bar" hidden>
                <span class="v2-chip info" id="v2-reply-target-label" style="font-size:11.5px;">Replying…</span>
                <button type="button" class="v2-icon-btn" id="v2-reply-target-clear" aria-label="Cancel Reply Target" style="width:24px;height:24px;">
                  <span class="material-symbols-outlined" style="font-size:14px;">close</span>
                </button>
              </div>
              <div class="v2-row">
                <input class="v2-input" id="v2-topic-reply-input" type="text" placeholder="Write a reply…" required style="flex:1;min-width:0;">
                <button type="submit" class="v2-btn v2-btn-primary sm" id="v2-topic-reply-btn" style="white-space:nowrap;flex-shrink:0;">Reply</button>
              </div>
            </form>
          ` : ''}

          <section class="v2-card v2-stack">
            <div class="v2-card-title">Replies (${replies.length})</div>
            ${!replies.length ? `<div class="v2-empty"><div class="v2-empty-desc">No replies yet.</div></div>` : (() => {
              const byParent = new Map();
              const topLevel = [];
              const allIds = new Set(replies.map((r) => String(r.reply_id || r.id || '')));
              replies.forEach((rp) => {
                const pid = String(rp.parent_reply_id || '').trim();
                if (pid && allIds.has(pid)) {
                  if (!byParent.has(pid)) byParent.set(pid, []);
                  byParent.get(pid).push(rp);
                } else {
                  topLevel.push(rp);
                }
              });
              const renderReplyRow = (rp, isChild) => {
                const rpid = String(rp.reply_id || rp.id || '');
                const authorLabel = rp.author_bns || V2.shortAddr(rp.author);
                const children = rpid ? (byParent.get(rpid) || []) : [];
                return `
                  <div class="${isChild ? 'v2-reply-child' : 'v2-stack'}" style="gap:6px;">
                    <div class="v2-list-item" style="align-items:flex-start;">
                      <div style="min-width:0;flex:1;">
                        <div class="v2-row" style="gap:6px;">
                          <button type="button" data-open-profile="${V2.esc(rp.author || '')}" style="background:none;border:none;color:var(--v2-primary);font-weight:600;font-size:13px;cursor:pointer;padding:0;">
                            ${V2.esc(authorLabel)}
                          </button>
                          <span style="font-size:11px;color:var(--v2-text-muted);">${V2.esc(V2.timeAgo(rp.timestamp || rp.created_at))}</span>
                        </div>
                        <div style="font-size:13px;color:var(--v2-text-secondary);margin-top:3px;word-break:break-word;">${V2.esc(rp.content || '')}</div>
                      </div>
                      ${V2.state.wallet && rpid ? `
                        <button type="button" class="v2-icon-btn" data-reply-to="${V2.esc(rpid)}" data-reply-author="${V2.esc(authorLabel)}" aria-label="Reply to ${V2.esc(authorLabel)}" title="Reply" style="width:28px;height:28px;flex-shrink:0;">
                          <span class="material-symbols-outlined" style="font-size:16px;">reply</span>
                        </button>
                      ` : ''}
                    </div>
                    ${children.length ? `<div class="v2-reply-thread">${children.map((ch) => renderReplyRow(ch, true)).join('')}</div>` : ''}
                  </div>
                `;
              };
              return topLevel.map((rp) => renderReplyRow(rp, false)).join('');
            })()}
          </section>
        `;
        body.querySelector('#v2-topic-back').addEventListener('click', () => openParent(roomId));
        body.querySelector('#v2-topic-upvote').addEventListener('click', (ev) => {
          upvoteTopic(tid, ev.currentTarget);
        });
        let activeParentReplyId = '';
        const toggleReply = body.querySelector('#v2-toggle-reply-btn');
        const rf = body.querySelector('#v2-topic-reply-form');
        const targetBar = body.querySelector('#v2-reply-target-bar');
        const targetLbl = body.querySelector('#v2-reply-target-label');
        const targetClear = body.querySelector('#v2-reply-target-clear');
        const setReplyTarget = (pid, authorName) => {
          activeParentReplyId = pid || '';
          if (targetBar && targetLbl) {
            targetBar.hidden = !activeParentReplyId;
            targetLbl.textContent = activeParentReplyId ? ('Replying to ' + authorName) : '';
          }
          if (rf) {
            rf.hidden = false;
            if (toggleReply) toggleReply.classList.add('active');
            const inp = body.querySelector('#v2-topic-reply-input');
            if (inp) {
              inp.placeholder = activeParentReplyId ? ('Reply to ' + authorName + '…') : 'Write a reply…';
              inp.focus();
            }
          }
        };
        if (targetClear) {
          targetClear.addEventListener('click', () => {
            activeParentReplyId = '';
            if (targetBar) targetBar.hidden = true;
            const inp = body.querySelector('#v2-topic-reply-input');
            if (inp) inp.placeholder = 'Write a reply…';
          });
        }
        body.querySelectorAll('[data-reply-to]').forEach((rb) => {
          rb.addEventListener('click', (ev) => {
            ev.stopPropagation();
            setReplyTarget(rb.getAttribute('data-reply-to'), rb.getAttribute('data-reply-author') || 'user');
          });
        });
        if (toggleReply && rf) {
          toggleReply.addEventListener('click', () => {
            if (!rf.hidden && !activeParentReplyId) {
              rf.hidden = true;
              toggleReply.classList.remove('active');
            } else {
              setReplyTarget('', '');
            }
          });
        }
        if (rf) {
          rf.addEventListener('submit', async (ev) => {
            ev.preventDefault();
            const txt = body.querySelector('#v2-topic-reply-input').value.trim();
            if (!txt) return;
            const rBtn = body.querySelector('#v2-topic-reply-btn');
            rBtn.disabled = true;
            try {
              const w = V2.state.wallet;
              const canonical = activeParentReplyId
                ? `ROOM_REPLY:${w.address}:${tid}:${txt}:${activeParentReplyId}`
                : `ROOM_REPLY:${w.address}:${tid}:${txt}`;
              const auth = await V2.signAction(canonical, true);
              const payload = { author: w.address, content: txt, ...auth };
              if (activeParentReplyId) payload.parent_reply_id = activeParentReplyId;
              const r = await V2.apiPost('/api/v1/rooms/topics/' + encodeURIComponent(tid) + '/replies', payload);
              if (r.success === false) throw new Error(r.message || 'Reply failed');
              V2.toast(activeParentReplyId ? 'Reply sent!' : 'Reply published!');
              loadTopicDetail(roomId, tid);
            } catch (err) { V2.toast(err.message || 'Reply failed', true); }
            finally { rBtn.disabled = false; }
          });
        }
      } catch (_e) {
        body.innerHTML = `<div class="v2-empty"><div class="v2-empty-desc">Unable to load topic.</div></div>`;
      }
    };

    const loadRoomDetail = async (roomId) => {
      body.innerHTML = V2.skeletonRows(3);
      try {
        const res = await V2.apiGet('/api/v1/rooms/' + encodeURIComponent(roomId), { force: true, ttl: 0 });
        const d = res.data || res;
        const rid = String(d.room_id || d.id || roomId).trim().toUpperCase().slice(0, 32);
        const topics = d.topics || [];
        const myAddr = V2.state.wallet && V2.state.wallet.address;
        const isRoomOwner = Boolean(myAddr && d.creator && String(d.creator).toLowerCase() === myAddr.toLowerCase());
        const roomEarned = Number(d.creator_earnings || 0);
        body.innerHTML = `
          <div class="v2-room-bar">
            <div class="v2-row" style="min-width:0;flex:1;gap:8px;">
              <button type="button" class="v2-icon-btn" id="v2-room-back" aria-label="All Rooms" title="All Rooms" style="width:34px;height:34px;flex-shrink:0;">
                <span class="material-symbols-outlined" style="font-size:18px;">arrow_back</span>
              </button>
              ${V2.safeAvatarUrl(d.avatar?.image_url) ? `<span class="v2-avatar" style="background:${V2.esc(d.avatar.bg_color)}"><img alt="" src="${V2.esc(V2.safeAvatarUrl(d.avatar.image_url))}"></span>` : ''}
              <div style="min-width:0;flex:1;">
                <div class="v2-room-bar-title v2-truncate">${V2.esc(d.name || d.title || 'Room')}</div>
                <div class="v2-room-bar-sub v2-truncate">
                  ${roomEarned > 0 ? `<span class="mono" style="color:var(--v2-primary);">Earned ${V2.esc(V2.fmtNum(roomEarned, 2))} BCT</span>${d.description ? ' · ' : ''}` : ''}${d.description ? V2.esc(d.description) : ''}
                </div>
              </div>
            </div>
            <div class="v2-row" style="gap:5px;flex-shrink:0;">
              ${isRoomOwner ? `
                <button type="button" class="v2-icon-btn" data-transfer-asset="${V2.esc(rid)}" data-transfer-type="room" data-transfer-title="${V2.esc(d.name || rid)}" data-transfer-meta="Creator Earnings: ${V2.esc(V2.fmtNum(roomEarned, 4))} BCT" aria-label="Transfer Room Ownership" title="Transfer Room Ownership" style="width:34px;height:34px;">
                  <span class="material-symbols-outlined" style="font-size:18px;">swap_horiz</span>
                </button>
              ` : ''}
              <button type="button" class="v2-icon-btn" data-share-hash="rooms/${V2.esc(rid)}" data-share-title="${V2.esc(d.name || 'LockTrace Room')}" data-share-text="${V2.esc(d.description || '')}" aria-label="Share Room" title="Share Room" style="width:34px;height:34px;">
                <span class="material-symbols-outlined" style="font-size:17px;">share</span>
              </button>
              ${V2.state.wallet ? `
                <button type="button" class="v2-icon-btn" id="v2-toggle-topic-btn" aria-label="Start a New Topic" title="Start a New Topic" style="width:34px;height:34px;">
                  <span class="material-symbols-outlined" style="font-size:18px;">edit_square</span>
                </button>
              ` : ''}
            </div>
          </div>

          ${V2.state.wallet ? `
            <form class="v2-card v2-stack" id="v2-new-topic-form" hidden>
              <div class="v2-row between">
                <span class="v2-card-title">Start a New Topic</span>
                <button type="button" class="v2-icon-btn" id="v2-close-topic-form" aria-label="Close" style="width:28px;height:28px;">
                  <span class="material-symbols-outlined" style="font-size:16px;">close</span>
                </button>
              </div>
              <input class="v2-input" id="v2-tp-title" type="text" maxlength="100" placeholder="Topic title" required>
              <textarea class="v2-textarea" id="v2-tp-content" maxlength="600" placeholder="Write your message…" style="min-height:68px;" required></textarea>
              <div class="v2-row" style="justify-content:flex-end;">
                <button type="submit" class="v2-btn v2-btn-primary sm" id="v2-tp-submit">Publish Topic</button>
              </div>
            </form>
          ` : ''}

          <section class="v2-card v2-stack">
            <div class="v2-card-title">Topics (${topics.length})</div>
            ${!topics.length ? `<div class="v2-empty"><div class="v2-empty-title">No topics in this room yet</div></div>` : topics.map((t) => {
              const tid = String(t.id || t.topic_id || '');
              const myAddr = V2.state.wallet && V2.state.wallet.address;
              const isLiked = likedTopics.has(tid)
                || Boolean(V2.state.likedIds && V2.state.likedIds.has('topic:' + tid))
                || Boolean(myAddr && V2.hasAddress && V2.hasAddress(t.upvotes, myAddr))
                || Boolean(t.liked_by_me || t.upvoted_by_me);
              const upvoteCnt = t.upvotes_count ?? (Array.isArray(t.upvotes) ? t.upvotes.length : (t.upvotes || 0));
              const replyCnt = t.replies_count ?? t.reply_count ?? 0;
              return `
                <div class="v2-list-item clickable" data-open-topic="${V2.esc(tid)}" data-topic-room="${V2.esc(rid)}" style="cursor:pointer;">
                  <div style="min-width:0;flex:1;">
                    <div class="v2-truncate" style="font-weight:600;font-size:14px;">${V2.esc(t.title || t.subject || 'Topic')}</div>
                    <div class="v2-truncate" style="font-size:11.5px;color:var(--v2-text-muted);">${V2.esc(t.author_bns || V2.shortAddr(t.author))} · ${V2.esc(V2.timeAgo(t.timestamp || t.created_at))}</div>
                  </div>
                  <div class="v2-row" style="gap:6px;flex-shrink:0;">
                    <button type="button" class="v2-like-pill ${isLiked ? 'v2-liked' : ''}" data-upvote-topic="${V2.esc(tid)}" aria-label="Like Topic" title="Like Topic">
                      <span class="material-symbols-outlined">favorite</span>
                      <span data-like-cnt>${V2.esc(upvoteCnt)}</span>
                    </button>
                    <span class="v2-chip">${V2.esc(replyCnt)}</span>
                  </div>
                </div>
              `;
            }).join('')}
          </section>
        `;
        const bar = body.querySelector('#v2-room-back').closest('.v2-room-bar');
        const details = document.createElement('details');
        details.className = 'v2-details';
        details.innerHTML = '<summary>Room ownership history</summary>' + V2.recordView(d.transfer_history || []);
        bar.after(details);
        if (isRoomOwner && !d.avatar_locked) {
          const form = document.createElement('form');
          form.className = 'v2-stack';
          form.innerHTML = avatarFields + '<button class="v2-btn v2-btn-secondary">Seal avatar permanently</button>';
          const studio = document.createElement('details');
          studio.className = 'v2-details';
          studio.innerHTML = '<summary>Choose room avatar</summary>';
          studio.append(form);
          details.before(studio);
          studio.addEventListener('toggle', () => { if (studio.open) void populateArt(form); });
          form.addEventListener('submit', async ev => {
            ev.preventDefault();
            const {avatar_base_id, avatar_bg_color, tag} = artSelection(form);
            if (!avatar_base_id) return V2.toast('Select an avatar.',true);
            if (!Number.isFinite(d.tokenomics?.room_avatar_seal_fee)) return V2.toast('Fee unavailable.',true);
            if (!await V2.review('Permanent room avatar', [['Room',rid],['Avatar',tag],['Fee',V2.fmtBct(d.tokenomics.room_avatar_seal_fee)],['Change','Cannot be undone']])) return;
            try {
              if (myAddr !== V2.state.wallet?.address) throw new Error('Wallet changed.');
              const auth = await V2.signAction(`ROOM_AVATAR:${myAddr}:${rid}:${tag}`,true);
              if (myAddr !== V2.state.wallet?.address) throw new Error('Wallet changed.');
              const result = await V2.apiPost('/api/v1/rooms/' + encodeURIComponent(rid) + '/avatar',{creator:myAddr,avatar_base_id,avatar_bg_color,...auth});
              if (result.success === false) throw new Error(result.message || 'Avatar request failed.');
              V2.toast('Avatar request submitted.');
              loadRoomDetail(rid);
            } catch (e) { V2.toast(e.message,true); }
          });
        }
        body.querySelector('#v2-room-back').addEventListener('click', () => openParent());
        const toggleBtn = body.querySelector('#v2-toggle-topic-btn');
        const closeBtn = body.querySelector('#v2-close-topic-form');
        const tf = body.querySelector('#v2-new-topic-form');
        if (toggleBtn && tf) {
          toggleBtn.addEventListener('click', () => {
            tf.hidden = !tf.hidden;
            toggleBtn.classList.toggle('active', !tf.hidden);
            if (!tf.hidden) {
              const inp = body.querySelector('#v2-tp-title');
              if (inp) inp.focus();
            }
          });
        }
        if (closeBtn && tf) {
          closeBtn.addEventListener('click', () => {
            tf.hidden = true;
            if (toggleBtn) toggleBtn.classList.remove('active');
          });
        }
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
              if (r.success === false) throw new Error(r.message || 'Topic creation failed');
              V2.toast('Topic published!');
              loadRoomDetail(rid);
            } catch (err) { V2.toast(err.message || 'Topic creation failed', true); }
            finally { btn.disabled = false; }
          });
        }
      } catch (_e) {
        body.innerHTML = `<div class="v2-empty"><div class="v2-empty-desc">Unable to load room details.</div></div>`;
      }
    };

    body.addEventListener('click', (ev) => {
      const upBtn = ev.target.closest('[data-upvote-topic]');
      if (upBtn) {
        ev.stopPropagation();
        upvoteTopic(upBtn.getAttribute('data-upvote-topic'), upBtn);
        return;
      }
      const topicBtn = ev.target.closest('[data-open-topic]');
      if (topicBtn) { V2.navigate('rooms', {roomId:topicBtn.dataset.topicRoom, topicId:topicBtn.dataset.openTopic}); return; }
      const card = ev.target.closest('[data-room-id]');
      if (card) V2.navigate('rooms', {roomId:card.dataset.roomId});
    });

    if (opts && opts.roomId && opts.topicId) {
      await loadTopicDetail(opts.roomId, opts.topicId);
    } else if (opts && opts.roomId) {
      await loadRoomDetail(opts.roomId);
    } else {
      await loadRoomList();
    }
  };
})(window);
