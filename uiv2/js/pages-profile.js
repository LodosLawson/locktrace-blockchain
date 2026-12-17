/* ==========================================================================
   LockTrace UI v2 — Dedicated Profile Page & Soulbound Avatar Studio
   Supports viewing your own profile (#profile) AND any user (#profile/<addr>)
   ========================================================================== */

(function (global) {
  'use strict';

  const V2 = global.LTv2;
  const P = (V2.pages = V2.pages || {});

  const CURATED_COLORS = [
    '#10B981', '#3B82F6', '#8B5CF6', '#EC4899',
    '#F59E0B', '#EF4444', '#14B8A6', '#F8FAFC'
  ];

  V2.profileFields = function (data) {
    const posts = Array.isArray(data.recent_posts) ? data.recent_posts : V2.unwrapList(data, 'posts');
    return {
      ...data, posts,
      primary_bns: data.primary_handle ?? data.primary_bns ?? '',
      totalPosts: Number.isSafeInteger(data.social_stats?.total_posts) ? data.social_stats.total_posts : posts.length
    };
  };

  V2.pendingTransfers = function (response, address) {
    const d = response?.data || response;
    if (!d || V2.normalizeAddr(d.address) !== address || !Array.isArray(d.incoming) || !Array.isArray(d.outgoing)) return null;
    return [
      ...d.incoming.filter(p => V2.normalizeAddr(p.to_address) === address),
      ...d.outgoing.filter(p => V2.normalizeAddr(p.from_address) === address)
    ];
  };

  P.profile = async function renderProfile(container, opts = {}) {
    container.className = 'v2-container';
    const myWallet = V2.state.wallet;
    let targetAddr = V2.normalizeAddr((opts && opts.address) || (myWallet && myWallet.address) || '');
    if (targetAddr && !/^BCT[0-9a-f]{40}$/i.test(targetAddr)) {
      container.innerHTML = V2.skeletonRows(2);
      try {
        const profile = await V2.apiGet('/api/v1/profile/' + encodeURIComponent(targetAddr));
        if (!container.isConnected) return;
        targetAddr = V2.normalizeAddr(profile.data?.address);
        if (!targetAddr) throw new Error('Unknown profile');
      } catch (_err) {
        container.innerHTML = '<div class="v2-empty">Unable to resolve this profile.</div>';
        return;
      }
    }
    const isOwn = Boolean(myWallet && targetAddr && myWallet.address.toLowerCase() === targetAddr.toLowerCase());

    if (!targetAddr) {
      container.innerHTML = `
        <section class="v2-card hero v2-balance-hero">
          <span class="v2-avatar" style="width:52px;height:52px;"><span class="material-symbols-outlined" style="font-size:26px;">person</span></span>
          <h1 class="v2-page-title" style="margin-top:6px;">Your Profile</h1>
          <p class="v2-page-sub" style="max-width:360px;">Connect or create a wallet to view your on-chain profile, followers, and Soulbound Avatar Studio.</p>
          <button type="button" class="v2-btn v2-btn-primary" data-nav="create-wallet">Create / Import Wallet</button>
        </section>
      `;
      return;
    }

    container.innerHTML = `
      <div class="v2-page-head">
        <div>
          <h1 class="v2-page-title">${isOwn ? 'My Profile' : 'User Profile'}</h1>
          <p class="v2-page-sub">${isOwn ? 'Your on-chain identity, Space posts, and Soulbound Avatar Studio.' : 'On-chain identity, posts, followers, and owned handles.'}</p>
        </div>
        ${!isOwn ? `<button type="button" class="v2-btn v2-btn-secondary sm" data-nav="profile">My Profile</button>` : ''}
      </div>

      <section class="v2-card hero v2-stack" id="v2-prof-header">${V2.skeletonRows(2)}</section>

      <div style="display:flex;max-width:100%;">
        <div class="v2-pills v2-morph-tabs" role="tablist">
          <button type="button" class="v2-icon-pill active" data-pr-tab="posts" aria-label="Posts" title="Posts">
            <span class="material-symbols-outlined">article</span>
            <span class="v2-ip-lbl">Posts</span>
          </button>
          <button type="button" class="v2-icon-pill" data-pr-tab="followers" aria-label="Followers" title="Followers">
            <span class="material-symbols-outlined">group</span>
            <span class="v2-ip-lbl">Followers</span>
          </button>
          <button type="button" class="v2-icon-pill" data-pr-tab="following" aria-label="Following" title="Following">
            <span class="material-symbols-outlined">person_check</span>
            <span class="v2-ip-lbl">Following</span>
          </button>
          ${isOwn ? `
            <button type="button" class="v2-icon-pill" data-pr-tab="avatars" aria-label="Avatar Studio" title="Avatar Studio">
              <span class="material-symbols-outlined">face_retouching_natural</span>
              <span class="v2-ip-lbl">Avatars</span>
            </button>
          ` : ''}
          <button type="button" class="v2-icon-pill" data-pr-tab="txs" aria-label="Transactions" title="Transactions">
            <span class="material-symbols-outlined">receipt_long</span><span class="v2-ip-lbl">Activity</span>
          </button>
          <button type="button" class="v2-icon-pill" data-pr-tab="handles" aria-label="Handles" title="Handles">
            <span class="material-symbols-outlined">badge</span>
            <span class="v2-ip-lbl">Handles</span>
          </button>
        </div>
      </div>

      <div class="v2-row wrap">
        <input class="v2-input" style="flex:1;min-width:140px" type="search" id="profile-search" aria-label="Search current profile tab" placeholder="Search this tab">
        <button type="button" class="v2-btn v2-btn-secondary sm" id="inspect-profile">Explorer</button>
        <button type="button" class="v2-btn v2-btn-secondary sm" data-share-hash="profile/${V2.esc(targetAddr)}" data-share-title="LockTrace profile">Share</button>
      </div>
      <div class="v2-stack" id="v2-prof-body">${V2.skeletonRows(3)}</div>
    `;

    let profData = null;
    let activeTab = 'posts';
    const headerEl = container.querySelector('#v2-prof-header');
    const bodyEl = container.querySelector('#v2-prof-body');

    const loadHeader = async () => {
      try {
        const [pRes, balRes] = await Promise.all([
          V2.apiGet('/api/v1/profile/' + encodeURIComponent(targetAddr), { force: true, ttl: 0 }),
          isOwn ? V2.refreshBalance() : V2.apiGet('/api/v1/balance/' + encodeURIComponent(targetAddr), { ttl: 10000 }).catch(() => null)
        ]);
        const d = V2.profileFields(pRes.data || pRes);
        if (V2.normalizeAddr(d.address) !== targetAddr) throw new Error('Profile mismatch');
        profData = d;
        const b = balRes && (balRes.data || balRes);
        const balance = isOwn ? V2.balanceText() : V2.fmtBct(b?.balance ?? d.balance);
        const rawBal = Number(b?.balance ?? d.balance);
        // Large balances are shortened in the stat card (full value in the tooltip) instead of being cut off.
        const balanceShort = isOwn ? balance
          : Number.isFinite(rawBal) ? V2.fmtNum(rawBal, rawBal >= 1000 ? 2 : 6) + ' BCT' : balance;
        const followers = Array.isArray(d.followers) ? d.followers : [];
        const following = Array.isArray(d.following) ? d.following : [];
        const avUrl = V2.safeAvatarUrl(d.avatar_url || (d.avatar && d.avatar.image_url) || '');
        const avBg = (d.avatar && d.avatar.bg_color) || 'var(--v2-surface-high)';
        const hasName = Boolean(d.primary_bns || d.name);
        // Without a name the address chip below already identifies the wallet; don't print it twice.
        const displayName = d.primary_bns || d.name || (isOwn ? 'Unnamed wallet' : 'LockTrace user');
        const isFollowing = Boolean(myWallet && followers.some((f) => String(typeof f === 'string' ? f : (f.address || '')).toLowerCase() === myWallet.address.toLowerCase()));

        headerEl.innerHTML = `
          <div class="v2-row between wrap">
            <div class="v2-row" style="min-width:0;">
              ${isOwn ? `
                <button type="button" class="v2-avatar-edit-wrap" id="v2-prof-own-avatar" data-jump-tab="avatars" aria-label="Change Avatar" title="Change Avatar">
                  <span class="v2-avatar" style="width:56px;height:56px;background:${V2.esc(avBg)};">
                    ${avUrl ? `<img src="${V2.esc(avUrl)}" alt="">` : `<span class="material-symbols-outlined" style="font-size:28px;">person</span>`}
                  </span>
                  <span class="v2-avatar-edit-badge"><span class="material-symbols-outlined">edit</span></span>
                </button>
              ` : `
                <span class="v2-avatar" style="width:56px;height:56px;background:${V2.esc(avBg)};">
                  ${avUrl ? `<img src="${V2.esc(avUrl)}" alt="">` : `<span class="material-symbols-outlined" style="font-size:28px;">person</span>`}
                </span>
              `}
              <div style="min-width:0;">
                <div class="v2-row wrap" style="gap:6px;">
                  <span style="font-weight:700;font-size:17px;">${V2.esc(displayName)}</span>
                  ${d.is_validator ? `<span class="v2-chip ok">Validator</span>` : ''}
                  ${d.primary_bns ? `<span class="v2-chip info">BNS</span>` : ''}
                  ${isOwn && !hasName ? `<button type="button" class="v2-chip ok v2-chip-btn" data-nav="bns"><span class="material-symbols-outlined" style="font-size:14px;">alternate_email</span><span>Claim a .bct name</span></button>` : ''}
                </div>
                <button type="button" class="v2-chip" data-copy="${V2.esc(targetAddr)}" style="border:none;cursor:pointer;margin-top:4px;">
                  <span class="mono">${V2.esc(V2.shortAddr(targetAddr, 10, 8))}</span>
                  <span class="material-symbols-outlined" style="font-size:14px;">content_copy</span>
                </button>
              </div>
            </div>
            <div class="v2-row wrap">
              ${isOwn ? `
                <button type="button" class="v2-btn v2-btn-secondary sm" data-action="open-receive">QR</button>
                <button type="button" class="v2-btn v2-btn-primary sm" data-nav="send">Send</button>
              ` : `
                ${myWallet ? `
                  <button type="button" class="v2-btn ${isFollowing ? 'v2-btn-secondary' : 'v2-btn-primary'} sm" id="v2-prof-follow-btn">
                    ${isFollowing ? 'Unfollow' : 'Follow (1 BCT)'}
                  </button>
                ` : ''}
                ${d.primary_bns ? `
                  <button type="button" class="v2-btn v2-btn-secondary sm" data-bns-offer-global="${V2.esc(d.primary_bns)}" title="Make Offer on ${V2.esc(d.primary_bns)}">
                    <span class="material-symbols-outlined" style="font-size:16px;">gavel</span>
                    <span>Offer</span>
                  </button>
                ` : ''}
                <button type="button" class="v2-btn v2-btn-secondary sm" id="v2-prof-send-btn">Send BCT</button>
              `}
            </div>
          </div>

          <div class="v2-grid-4">
            <div class="v2-stat" title="${V2.esc(balance)}"><span class="v2-stat-lbl">Balance</span><span class="v2-stat-val mono v2-truncate" style="font-size:15px;" ${isOwn ? 'data-active-balance' : ''}>${V2.esc(balanceShort)}</span></div>
            <button type="button" class="v2-stat clickable" data-jump-tab="followers" title="View Followers"><span class="v2-stat-lbl">Followers</span><span class="v2-stat-val mono" style="font-size:15px;">${followers.length}</span></button>
            <button type="button" class="v2-stat clickable" data-jump-tab="following" title="View Following"><span class="v2-stat-lbl">Following</span><span class="v2-stat-val mono" style="font-size:15px;">${following.length}</span></button>
            <button type="button" class="v2-stat clickable" data-jump-tab="posts" title="View Posts"><span class="v2-stat-lbl">Posts</span><span class="v2-stat-val mono" style="font-size:15px;">${V2.esc(d.totalPosts)}</span></button>
          </div>
        `;

        const fBtn = headerEl.querySelector('#v2-prof-follow-btn');
        if (fBtn && myWallet) {
          fBtn.addEventListener('click', async () => {
            fBtn.disabled = true;
            try {
              const auth = await V2.signAction(`follow:${myWallet.address}:${targetAddr}`, true);
              const r = await V2.apiPost('/api/v1/space/follow', { follower: myWallet.address, target: targetAddr, ...auth });
              if (r.success === false) throw new Error(r.message || 'Follow failed');
              void V2.refreshBalance(true);
              V2.toast(isFollowing ? 'Unfollowed' : 'Following!');
              await loadHeader();
            } catch (err) { V2.toast(err.message || 'Follow failed', true); }
            finally { fBtn.disabled = false; }
          });
        }

        const sBtn = headerEl.querySelector('#v2-prof-send-btn');
        if (sBtn) {
          sBtn.addEventListener('click', () => {
            V2.navigate('send', { prefillTo: targetAddr });
          });
        }

        headerEl.querySelectorAll('[data-jump-tab]').forEach((statBtn) => {
          statBtn.addEventListener('click', () => {
            const tabKey = statBtn.getAttribute('data-jump-tab');
            const targetTab = container.querySelector(`[data-pr-tab="${tabKey}"]`);
            if (targetTab) {
              targetTab.click();
              targetTab.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
            }
          });
        });
      } catch (_e) {
        headerEl.innerHTML = `<div class="v2-empty"><div class="v2-empty-desc">Unable to load profile header.</div></div>`;
      }
    };

    /* ── Tab 1: Posts ── */
    const search = container.querySelector('#profile-search');
    container.querySelector('#inspect-profile').addEventListener('click', () => V2.navigate('explorer', {query:targetAddr}));
    const matches = text => String(text).toLowerCase().includes(search.value.trim().toLowerCase());
    // Activity tab: four headline figures in the app's stat cards, then the shared activity rows.
    let activityLimit = 10;
    const renderActivity = () => {
      if (!profData) {
        bodyEl.innerHTML = '<div class="v2-empty"><span class="material-symbols-outlined">query_stats</span><div class="v2-empty-title">Activity unavailable</div></div>';
        return;
      }
      const social = profData.social_stats || {};
      const num = (v) => (Number.isFinite(Number(v)) ? Number(v) : null);
      const stat = (label, value, hint) => `
        <div class="v2-stat" title="${V2.esc(hint)}">
          <span class="v2-stat-lbl">${V2.esc(label)}</span>
          <span class="v2-stat-val mono">${V2.esc(value)}</span>
        </div>`;
      const txCount = num(profData.total_tx_count);
      const royalties = num(social.total_royalties_earned);
      const likes = num(social.total_likes_received);
      const staked = num(profData.staked_amount);
      const rows = (profData.recent_transactions || []).filter(tx => matches([tx.tx_type, tx.hash, tx.tx_hash, tx.sender, tx.receiver, V2.activity(tx, targetAddr).label].join(' ')));
      const shown = rows.slice(0, activityLimit);
      bodyEl.innerHTML = `
        <div class="v2-grid-4 v2-compact-stats">
          ${stat('Transactions', txCount == null ? '—' : V2.fmtNum(txCount, 0), 'All confirmed on-chain transactions')}
          ${stat('Royalties earned', royalties == null ? '—' : V2.fmtNum(royalties, 4) + ' BCT', 'Creator royalties from likes, comments and follows')}
          ${stat('Likes received', likes == null ? '—' : V2.fmtNum(likes, 0), 'Likes on this wallet\'s Space posts')}
          ${stat('Staked', staked == null ? '—' : V2.fmtNum(staked, 2) + ' BCT', 'Validator / observer collateral')}
        </div>
        <section class="v2-card">
          <div class="v2-card-head">
            <h2 class="v2-card-title">Recent activity</h2>
            <span class="v2-chip">Showing ${V2.esc(String(shown.length))} of ${V2.esc(txCount == null ? String(rows.length) : V2.fmtNum(txCount, 0))}</span>
          </div>
          <div class="v2-stack" id="v2-prof-activity-rows">
            ${shown.map(tx => V2.txRowHtml(tx, targetAddr)).join('') ||
              '<div class="v2-empty"><span class="material-symbols-outlined">history</span><div class="v2-empty-title">No matching activity</div></div>'}
          </div>
          ${rows.length > shown.length ? '<button type="button" class="v2-btn v2-btn-secondary block" id="v2-prof-activity-more" style="margin-top:12px;">Show more activity</button>' : ''}
        </section>`;
      const more = bodyEl.querySelector('#v2-prof-activity-more');
      if (more) more.addEventListener('click', () => { activityLimit += 15; renderActivity(); });
    };

    const renderPostsTab = () => {
      if (!profData) {
        bodyEl.innerHTML = '<div class="v2-empty">Post history unavailable.</div>';
        return;
      }
      const posts = profData.posts.filter(p => matches(p.content || p.text));
      if (!posts.length) {
        bodyEl.innerHTML = `<div class="v2-empty"><span class="material-symbols-outlined">forum</span><div class="v2-empty-title">No posts yet</div>${isOwn ? `<p class="v2-page-sub" style="margin:0;">Share your first thought on Space. Likes and comments earn you 20% creator royalties.</p><button type="button" class="v2-btn v2-btn-primary sm" data-nav="space"><span class="material-symbols-outlined">edit</span><span>Write your first post</span></button>` : ''}</div>`;
        return;
      }
      const summary = profData.totalPosts > posts.length
        ? '<div class="v2-page-sub">Showing the latest ' + posts.length + ' of ' + profData.totalPosts + ' posts</div>' : '';
      bodyEl.innerHTML = summary + posts.map((p) => {
        const pid = p.id || p.post_id || '';
        const likeCnt = p.likes_count ?? (Array.isArray(p.likes) ? p.likes.length : (p.likes || 0));
        const commentCnt = p.comments_count ?? p.comment_count ?? (Array.isArray(p.comments) ? p.comments.length : 0);
        const earned = Number(p.author_earnings || 0);
        const royaltyOwner = p.royalty_owner || targetAddr;
        const isRoyaltyOwner = Boolean(myWallet && royaltyOwner && royaltyOwner.toLowerCase() === myWallet.address.toLowerCase());
        const isLiked = Boolean(
          (V2.state.likedIds && V2.state.likedIds.has('post:' + pid))
          || (myWallet && V2.hasAddress && V2.hasAddress(p.likes, myWallet.address))
        );
        return `
          <article class="v2-post">
            <div class="v2-row between">
              <span style="font-size:11.5px;color:var(--v2-text-muted);">${V2.esc(V2.timeAgo(p.timestamp || p.created_at))}</span>
              ${earned > 0 ? `<span class="v2-earn-chip mono"><span class="material-symbols-outlined">toll</span><span>+${V2.esc(V2.fmtNum(earned, 4))} BCT</span></span>` : ''}
            </div>
            <div class="v2-post-body clickable" data-open-post="${V2.esc(pid)}" style="cursor:pointer;">${V2.esc(p.content || p.text || '')}</div>
            <div class="v2-post-actions between">
              <div class="v2-row" style="gap:6px;">
                <button type="button" class="v2-btn v2-btn-ghost xs" data-open-post="${V2.esc(pid)}">
                  <span class="material-symbols-outlined" style="font-size:16px;">chat_bubble</span>
                  <span>${V2.esc(commentCnt)}</span>
                </button>
                <button type="button" class="v2-like-pill ${isLiked ? 'v2-liked' : ''}" data-like-post="${V2.esc(pid)}" aria-pressed="${isLiked}" aria-label="Like post for 0.01 BCT" title="Like Post">
                  <span class="material-symbols-outlined">favorite</span>
                  <span data-like-cnt>${V2.esc(likeCnt)}</span>
                </button>
              </div>
              <div class="v2-row" style="gap:4px;">
                ${(!myWallet || royaltyOwner.toLowerCase() !== myWallet.address.toLowerCase()) ? `
                  <button type="button" class="v2-icon-btn xs" data-tip-addr="${V2.esc(royaltyOwner)}" data-tip-label="${V2.esc(V2.shortAddr(royaltyOwner))}" aria-label="Tip Creator" title="Tip Creator">
                    <span class="material-symbols-outlined" style="font-size:16px;color:var(--v2-primary);">payments</span>
                  </button>
                ` : ''}
                ${isRoyaltyOwner ? `
                  <button type="button" class="v2-icon-btn xs" data-transfer-asset="${V2.esc(pid)}" data-transfer-type="post_royalty" data-transfer-title="Post ${V2.esc(pid)}" data-transfer-meta="Earned: ${V2.esc(V2.fmtNum(earned, 4))} BCT" aria-label="Transfer Content Rights" title="Transfer Royalty Rights">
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
      }).join('');
    };

    /* ── Tab 2: Soulbound Avatars Studio (Color Picker + Bonding Curve Quote) ── */
    const renderAvatarsTab = async () => {
      if (activeTab !== 'avatars') return;
      bodyEl.innerHTML = V2.skeletonRows(3);
      try {
        const res = await V2.apiGet('/api/v1/avatars/catalog?address=' + encodeURIComponent(targetAddr), { force: true, ttl: 0 });
        const d = res.data || res;
        if (activeTab !== 'avatars') return;
        const owned = Array.isArray(d.owned_avatars || d.owned) ? (d.owned_avatars || d.owned) : [];
        const items = Array.isArray(d.artworks || d.base_artworks || d.catalog) ? (d.artworks || d.base_artworks || d.catalog) : [];
        const eqId = d.equipped_variant_id || (d.equipped && d.equipped.variant_id) || '';
        let selectedColor = CURATED_COLORS[0];

        bodyEl.innerHTML = `
          ${owned.length ? `
            <section class="v2-card v2-stack">
              <div class="v2-row between"><span class="v2-card-title">My Owned Avatars (${owned.length})</span><span class="v2-chip">Equip/Remove: 0.20 BCT</span></div>
              <div class="v2-grid-2">
                ${owned.map((a) => `
                  <div class="v2-list-item">
                    <div class="v2-row" style="min-width:0;flex:1;">
                      <span class="v2-avatar" style="background:${V2.esc(a.bg_color || '#2a2a2c')};">
                        ${V2.safeAvatarUrl(a.image_url) ? `<img src="${V2.esc(V2.safeAvatarUrl(a.image_url))}" alt="">` : ''}
                      </span>
                      <div style="min-width:0;flex:1;">
                        <div class="v2-truncate" style="font-weight:600;font-size:13px;">${V2.esc(a.name || a.base_id)}</div>
                        <div class="mono v2-truncate" style="font-size:10.5px;color:var(--v2-text-muted);">${V2.esc(a.variant_id || '')}</div>
                      </div>
                    </div>
                    <button type="button" class="v2-btn ${eqId === a.variant_id ? 'v2-btn-secondary' : 'v2-btn-primary'} xs" data-equip-avatar="${V2.esc(eqId === a.variant_id ? '' : a.variant_id)}">
                      ${eqId === a.variant_id ? 'Unequip' : 'Equip'}
                    </button>
                  </div>
                `).join('')}
              </div>
            </section>
          ` : ''}

          <section class="v2-card v2-stack">
            <div class="v2-row between wrap">
              <div>
                <div class="v2-card-title">Soulbound Avatar Studio</div>
                <div style="font-size:12px;color:var(--v2-text-muted);">Base 0.10 BCT · +25% bonding curve per variant · 30% Treasury / 70% Miners &amp; Stakers</div>
              </div>
            </div>
            <div class="v2-row between wrap">
              <span class="v2-label">Background Color</span>
              <div class="v2-swatch-row" id="v2-av-swatches">
                ${CURATED_COLORS.map((c, idx) => `<button type="button" class="v2-swatch ${idx === 0 ? 'active' : ''}" data-av-color="${c}" style="background:${c};" aria-label="${c}"></button>`).join('')}
                <input type="color" id="v2-av-custom-color" value="${selectedColor}" style="width:30px;height:30px;border:none;background:none;cursor:pointer;" title="Custom Color">
              </div>
            </div>
            <div class="v2-grid-2" id="v2-av-catalog-grid">
              ${items.map((a) => `
                <div class="v2-list-item">
                  <div class="v2-row" style="min-width:0;flex:1;">
                    <span class="v2-avatar v2-av-preview" style="background:${selectedColor};">${V2.safeAvatarUrl(a.image_url) ? `<img src="${V2.esc(V2.safeAvatarUrl(a.image_url))}" alt="" loading="lazy">` : ''}</span>
                    <div style="min-width:0;flex:1;">
                      <div class="v2-truncate" style="font-weight:600;font-size:13px;">${V2.esc(a.name || a.base_id)}</div>
                      <div class="mono v2-truncate" style="font-size:11px;color:var(--v2-primary);">${V2.esc(V2.fmtBct(a.current_price ?? a.base_price ?? 0.1))}</div>
                    </div>
                  </div>
                  <button type="button" class="v2-btn v2-btn-primary xs" data-mint-avatar="${V2.esc(a.base_id || a.id)}">Mint</button>
                </div>
              `).join('')}
            </div>
          </section>
        `;

        const updateColor = (hex) => {
          selectedColor = String(hex || '#10B981').toUpperCase();
          bodyEl.dataset.selectedColor = selectedColor;
          bodyEl.querySelectorAll('.v2-av-preview').forEach((el) => { el.style.background = selectedColor; });
          bodyEl.querySelectorAll('[data-av-color]').forEach((b) => b.classList.toggle('active', b.getAttribute('data-av-color') === selectedColor));
        };
        bodyEl.dataset.selectedColor = selectedColor;

        bodyEl.querySelectorAll('[data-av-color]').forEach((b) => {
          b.addEventListener('click', () => updateColor(b.getAttribute('data-av-color')));
        });
        const picker = bodyEl.querySelector('#v2-av-custom-color');
        if (picker) picker.addEventListener('input', () => updateColor(picker.value));
      } catch (_e) {
        if (activeTab !== 'avatars') return;
        bodyEl.innerHTML = `<div class="v2-empty"><div class="v2-empty-desc">Unable to load Avatar Studio.</div></div>`;
      }
    };

    /* ── Tab 3 & 4: Followers / Following (Clickable to Open Profiles) ── */
    const renderFollowListTab = (mode) => {
      const list = (profData && Array.isArray(profData[mode])) ? profData[mode] : [];
      const title = mode === 'followers' ? 'Followers' : 'Following';
      const emptyMsg = mode === 'followers' ? 'No followers yet.' : 'Not following anyone yet.';
      const row = (f) => {
        const addr = typeof f === 'string' ? f : (f.address || '');
        const nm = typeof f === 'string' ? V2.shortAddr(f) : (f.primary_bns || f.bns_name || f.name || V2.shortAddr(addr));
        const avUrl = (typeof f === 'object' && f) ? V2.safeAvatarUrl(f.avatar_url || (f.avatar && f.avatar.image_url) || '') : '';
        const avBg = (typeof f === 'object' && f && (f.avatar_bg || (f.avatar && f.avatar.bg_color))) || 'var(--v2-surface-high)';
        return `
          <button type="button" class="v2-list-item clickable" data-open-profile="${V2.esc(addr)}" style="width:100%;text-align:left;">
            <div class="v2-row" style="min-width:0;flex:1;">
              <span class="v2-avatar" style="width:34px;height:34px;background:${V2.esc(avBg)};">
                ${avUrl ? `<img src="${V2.esc(avUrl)}" alt="" loading="lazy">` : `<span class="material-symbols-outlined" style="font-size:17px;">person</span>`}
              </span>
              <div style="min-width:0;flex:1;">
                <div class="v2-truncate" style="font-weight:600;font-size:13px;">${V2.esc(nm)}</div>
                <div class="mono v2-truncate" style="font-size:11px;color:var(--v2-text-muted);">${V2.esc(V2.shortAddr(addr, 10, 8))}</div>
              </div>
            </div>
            <span class="material-symbols-outlined" style="font-size:16px;color:var(--v2-text-muted);">chevron_right</span>
          </button>
        `;
      };
      bodyEl.innerHTML = `
        <section class="v2-card v2-stack">
          <div class="v2-row between">
            <span class="v2-card-title">${title} (${list.length})</span>
            <span class="v2-chip">Tap user to view profile</span>
          </div>
          ${!list.length
            ? `<div class="v2-empty"><span class="material-symbols-outlined">${mode === 'followers' ? 'group' : 'person_check'}</span><div class="v2-empty-desc">${emptyMsg}</div></div>`
            : list.filter(f => matches(typeof f === "string" ? f : [f.address, f.primary_bns, f.bns_name, f.name].join(" "))).map(row).join('')}
        </section>
      `;
    };

    /* ── Tab 4: Owned BNS Handles & Pending Transfers ── */
    const renderHandlesTab = async () => {
      bodyEl.innerHTML = V2.skeletonRows(2);
      const pendRes = isOwn ? await V2.apiGet('/api/v1/transfers/pending/' + encodeURIComponent(targetAddr),
        { force: true, ttl: 0 }).catch(() => null) : null;
      if (activeTab !== 'handles') return;
      const ownedHandles = Array.isArray(profData?.owned_handles) ? profData.owned_handles : [];
      const pending = V2.pendingTransfers(pendRes, targetAddr);

      bodyEl.innerHTML = `
        <section class="v2-card v2-stack">
          ${isOwn ? '<button type="button" class="v2-btn v2-btn-secondary sm" id="royalty-preview">Review bulk royalty transfer</button>' : ''}
          <div class="v2-row between"><span class="v2-card-title">Owned .bct Handles (${ownedHandles.length})</span><button type="button" class="v2-btn v2-btn-ghost xs" data-nav="bns">Manage BNS</button></div>
          ${!profData ? '<div class="v2-empty">Handles unavailable.</div>' : !ownedHandles.length ? `<div class="v2-empty"><div class="v2-empty-desc">No .bct handles owned.</div></div>` : ownedHandles.map((n) => {
            const full = (n.name || '').endsWith('.bct') ? n.name : (n.name + '.bct');
            const salePrice = Number(n.sale_price || n.price || 0);
            const isForSale = Boolean(n.for_sale || salePrice > 0);
            return `
              <div class="v2-list-item wrap" style="gap:8px;">
                <div style="min-width:0;flex:1;">
                  <div class="mono v2-truncate" style="font-weight:700;">${V2.esc(full)}</div>
                  <div style="font-size:11px;color:var(--v2-text-muted);">${isForSale ? ('For Sale · ' + V2.esc(V2.fmtBct(salePrice))) : 'Registered Handle'}</div>
                </div>
                <div class="v2-row" style="gap:6px;flex-shrink:0;">
                  ${!isOwn ? `
                    ${isForSale ? `<button type="button" class="v2-btn v2-btn-primary xs" data-prof-bns-buy="${V2.esc(full)}" data-prof-bns-price="${salePrice}" data-prof-bns-seller="${V2.esc(targetAddr)}">Buy · ${V2.esc(V2.fmtBct(salePrice))}</button>` : ''}
                    <button type="button" class="v2-btn v2-btn-secondary xs" data-bns-offer-global="${V2.esc(full)}">
                      <span class="material-symbols-outlined" style="font-size:14px;">gavel</span>
                      <span>Make Offer</span>
                    </button>
                  ` : `
                    <span class="v2-chip ${isForSale ? 'ok' : ''}">${isForSale ? ('Listed · ' + V2.fmtBct(salePrice)) : 'Owned'}</span>
                  `}
                </div>
              </div>
            `;
          }).join('')}
        </section>
        ${isOwn ? `
          <section class="v2-card v2-stack">
            <div class="v2-card-title">Pending Asset Transfer Approvals (${pending?.length ?? '—'})</div>
            ${!pending ? '<div class="v2-empty">Transfer status unavailable. Reopen Handles to retry.</div>' : !pending.length ? `<div class="v2-empty"><div class="v2-empty-desc">No pending 2-step transfer proposals.</div></div>` : pending.map((pr) => {
              const pid = String(pr.proposal_id || pr.id || '');
              const isIncoming = String(pr.to_address || '').toLowerCase() === targetAddr.toLowerCase();
              return `
                <div class="v2-list-item wrap" style="gap:8px;">
                  <div style="min-width:0;flex:1;">
                    <div class="v2-truncate" style="font-weight:600;font-size:13px;">${V2.esc(pr.asset_type || 'Asset')} · ${V2.esc(pr.asset_id || pid)}</div>
                    <div class="mono v2-truncate" style="font-size:11px;color:var(--v2-text-muted);">${isIncoming ? ('From: ' + V2.esc(V2.shortAddr(pr.from_address))) : ('To: ' + V2.esc(V2.shortAddr(pr.to_address)))}</div>
                  </div>
                  <div class="v2-row" style="gap:6px;flex-shrink:0;">
                    ${isIncoming ? `
                      <button type="button" class="v2-btn v2-btn-primary xs" data-xfer-act="accept" data-xfer-id="${V2.esc(pid)}">Accept</button>
                      <button type="button" class="v2-btn v2-btn-danger xs" data-xfer-act="reject" data-xfer-id="${V2.esc(pid)}">Reject</button>
                    ` : `
                      <button type="button" class="v2-btn v2-btn-secondary xs" data-xfer-act="cancel" data-xfer-id="${V2.esc(pid)}">Cancel</button>
                    `}
                  </div>
                </div>
              `;
            }).join('')}
          </section>
        ` : ''}
      `;
    };

    search.addEventListener('input', () => {
      activityLimit = 10;
      if (activeTab === 'posts') renderPostsTab();
      else if (activeTab === 'txs') renderActivity();
      else if (['followers','following'].includes(activeTab)) renderFollowListTab(activeTab);
    });
    container.querySelectorAll('[data-pr-tab]').forEach((btn) => {
      btn.addEventListener('click', () => {
        container.querySelectorAll('[data-pr-tab]').forEach((b) => b.classList.toggle('active', b === btn));
        const t = btn.getAttribute('data-pr-tab');
        activeTab = t;
        search.value = '';
        search.hidden = ['avatars','handles'].includes(t);
        if (t === 'txs') return renderActivity();
        if (t === 'posts') renderPostsTab();
        else if (t === 'followers') renderFollowListTab('followers');
        else if (t === 'following') renderFollowListTab('following');
        else if (t === 'avatars') renderAvatarsTab();
        else renderHandlesTab();
      });
    });

    bodyEl.addEventListener('click', async (ev) => {
      if (ev.target.closest('#royalty-preview') && isOwn && myWallet === V2.state.wallet) {
        try {
          const preview = async () => (await V2.apiGet('/api/v1/space/royalty/bulk-preview/' + encodeURIComponent(targetAddr),{force:true,ttl:0})).data;
          const quote = await preview();
          if (!quote || quote.holder !== targetAddr || !Number.isFinite(quote.fee_bct) || !quote.eligible_count)
            throw new Error('No eligible royalties available.');
          V2.openModal('Bulk royalty transfer', `<form id="all-royalties" class="v2-stack">
            <strong>All eligible posts · ${V2.esc(String(quote.eligible_count))}</strong>
            <small>Skipped due to yearly limits · ${V2.esc(String(quote.skipped_limit_count))}</small>
            <details><summary>Post IDs</summary>${V2.recordView(quote.eligible_post_ids)}</details>
            <strong>Fee · ${V2.esc(V2.fmtBct(quote.fee_bct))}</strong>
            <label>New royalty holder<input class="v2-input" name="destination" placeholder="BCT address" required></label>
            <button type="submit" class="v2-btn v2-btn-secondary">Review proposal</button></form>`);
          document.getElementById('all-royalties').addEventListener('submit',async e => {
            e.preventDefault();
            const to = V2.normalizeAddr(e.currentTarget.elements.destination.value);
            try {
              if (!/^BCT[0-9a-f]{40}$/i.test(to) || to === targetAddr) throw new Error('Enter another wallet address.');
              if (!await V2.review('Transfer all eligible royalty rights', [['From',targetAddr],['To',to],
                  ['Eligible now',quote.eligible_count],['Fee',V2.fmtBct(quote.fee_bct)],['Scope','All eligible rights, subject to recipient approval.']])) return;
              const latest = await preview();
              if (myWallet !== V2.state.wallet || latest.fee_bct !== quote.fee_bct ||
                  JSON.stringify(latest.eligible_post_ids) !== JSON.stringify(quote.eligible_post_ids)) throw new Error('Eligibility changed. Review again.');
              const auth = await V2.signAction(`POST_ROYALTY_TRANSFER_ALL:${targetAddr}:${to}`,true);
              await V2.apiPost('/api/v1/space/royalty/transfer-all',{from_address:targetAddr,to_address:to,...auth});
              V2.toast('Proposal sent. Awaiting recipient approval.');
              if (activeTab === 'handles') await renderHandlesTab();
            } catch (error) { V2.toast(error.message,true); }
          });
        } catch (error) { V2.toast(error.message,true); }
        return;
      }
      const postBtn = ev.target.closest('[data-open-post]');
      if (postBtn) { V2.openPostModal(postBtn.getAttribute('data-open-post')); return; }

      const likeBtn = ev.target.closest('[data-like-post]');
      if (likeBtn) {
        const pid = likeBtn.getAttribute('data-like-post');
        await V2.likePost(likeBtn, pid);
        return;
      }

      const profBuyBtn = ev.target.closest('[data-prof-bns-buy]');
      if (profBuyBtn) {
        if (!myWallet) { V2.toast('Connect a wallet to buy handles.', true); return; }
        const nm = profBuyBtn.getAttribute('data-prof-bns-buy');
        const price = Number(profBuyBtn.getAttribute('data-prof-bns-price') || 0);
        const seller = profBuyBtn.getAttribute('data-prof-bns-seller') || '';
        if (!seller) { V2.toast('Seller address unavailable. Refresh and retry.', true); return; }
        profBuyBtn.disabled = true;
        try {
          const auth = await V2.signAction(`BNS_BUY:${nm}:${myWallet.address}:${seller}:${price}`, true);
          const r = await V2.apiPost('/api/v1/bns/market/buy', { name: nm, buyer: myWallet.address, ...auth });
          if (r.success === false) throw new Error(r.message || 'Purchase failed');
          V2.toast(nm + ' purchased!');
          V2.refreshBalance(true);
          await loadHeader();
          if (activeTab === 'handles') await renderHandlesTab();
        } catch (err) { V2.toast(err.message || 'Purchase failed', true); }
        finally { profBuyBtn.disabled = false; }
        return;
      }

      const xferBtn = ev.target.closest('[data-xfer-act]');
      if (xferBtn && myWallet) {
        const act = xferBtn.getAttribute('data-xfer-act');
        const pid = xferBtn.getAttribute('data-xfer-id');
        xferBtn.disabled = true;
        try {
          const canonPrefix = act === 'accept' ? 'ASSET_TRANSFER_ACCEPT' : (act === 'reject' ? 'ASSET_TRANSFER_REJECT' : 'ASSET_TRANSFER_CANCEL');
          const auth = await V2.signAction(`${canonPrefix}:${myWallet.address}:${pid}`, true);
          const bodyKey = act === 'cancel' ? 'sender' : 'recipient';
          const r = await V2.apiPost(`/api/v1/transfers/${encodeURIComponent(pid)}/${act}`, { [bodyKey]: myWallet.address, ...auth });
          if (r.success === false) throw new Error(r.message || 'Action failed');
          V2.toast(act === 'accept' ? 'Transfer accepted!' : (act === 'reject' ? 'Transfer rejected.' : 'Transfer cancelled.'));
          await loadHeader();
          if (activeTab === 'handles') await renderHandlesTab();
        } catch (err) { V2.toast(err.message || 'Transfer action failed', true); }
        finally { xferBtn.disabled = false; }
        return;
      }

      const mintBtn = ev.target.closest('[data-mint-avatar]');
      if (mintBtn && myWallet) {
        const baseId = String(mintBtn.getAttribute('data-mint-avatar') || '').toUpperCase();
        const chosenColor = (bodyEl.dataset.selectedColor || CURATED_COLORS[0]).toUpperCase();
        const variantId = `${baseId}-${chosenColor.replace(/^#/, '')}`;
        mintBtn.disabled = true;
        try {
          const qRes = await V2.apiGet(`/api/v1/avatars/price?base_id=${encodeURIComponent(baseId)}&bg_color=${encodeURIComponent(chosenColor)}&address=${encodeURIComponent(myWallet.address)}`, { force: true, ttl: 0 }).catch(() => null);
          const qPrice = qRes && (qRes.data?.price ?? qRes.price);
          const auth = await V2.signAction(`AVATAR_MINT:${myWallet.address}:${variantId}`, true);
          const r = await V2.apiPost('/api/v1/avatars/mint', {
            buyer: myWallet.address, base_id: baseId, bg_color: chosenColor,
            ...(qPrice != null ? { max_price: Number(qPrice) * 1.05 } : {}),
            auto_equip: true, ...auth
          });
          if (r.success === false) throw new Error(r.message || 'Mint failed');
          V2.toast(`Avatar ${variantId} minted & equipped!`);
          await Promise.all([loadHeader(), renderAvatarsTab()]);
        } catch (err) { V2.toast(err.message || 'Mint failed', true); }
        finally { mintBtn.disabled = false; }
        return;
      }

      const eqBtn = ev.target.closest('[data-equip-avatar]');
      if (eqBtn && myWallet) {
        const vid = String(eqBtn.getAttribute('data-equip-avatar') || '').toUpperCase();
        if (!global.confirm(vid ? 'Equip this avatar on your profile? (Network fee: 0.20 BCT)' : 'Unequip current avatar? (Network fee: 0.20 BCT)')) return;
        eqBtn.disabled = true;
        try {
          const auth = await V2.signAction(`AVATAR_EQUIP:${myWallet.address}:${vid}`, true);
          const r = await V2.apiPost('/api/v1/avatars/equip', { owner: myWallet.address, variant_id: vid, ...auth });
          if (r.success === false) throw new Error(r.message || 'Action failed');
          V2.toast(vid ? 'Avatar equipped!' : 'Avatar unequipped');
          await Promise.all([loadHeader(), renderAvatarsTab()]);
        } catch (err) { V2.toast(err.message || 'Action failed', true); }
        finally { eqBtn.disabled = false; }
      }
    });

    const tabs = container.querySelectorAll('[data-pr-tab]');
    tabs.forEach(tab => { tab.disabled = true; });
    await loadHeader();
    tabs.forEach(tab => { tab.disabled = false; });
    renderPostsTab();
  };
})(window);
