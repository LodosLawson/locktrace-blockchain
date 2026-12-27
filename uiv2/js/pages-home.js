/* BlocTag UI v2 — Home: introduction, live numbers, earnings and shortcuts. No inline handlers. */
(function (global) {
  'use strict';

  const V2 = global.LTv2;
  if (!V2) return;
  const P = (V2.pages = V2.pages || {});
  const WBCT = '0xCa6152Ae0E785F90ED65cd706B386E5B83D0EB28';
  const icon = (name, size = 20) => `<span class="material-symbols-outlined" style="font-size:${size}px;" aria-hidden="true">${name}</span>`;
  const bct = n => String(Number(Number(n).toFixed(4)));

  function installCardHtml(plat) {
    if (plat.isStandalone) return '';
    const sub = plat.isIosAltBrowser
      ? 'Open in Safari on iPhone or iPad to add BlocTag to your Home Screen for full-screen speed and isolated vault storage.'
      : plat.isIos
        ? 'Add BlocTag to your iPhone or iPad Home Screen in seconds for full-screen speed, push alerts, and encrypted local key storage.'
        : plat.isAndroid
          ? 'Install BlocTag on your Android Home Screen for full-screen speed, push alerts, and encrypted local key storage.'
          : 'Install BlocTag as a standalone desktop app for instant launch, offline shell verification, and isolated local vault storage.';
    const badge = plat.isMobile ? 'Required on mobile · Free Home Screen PWA' : 'Official Standalone App · Zero Store Middlemen';
    const ctaLabel = plat.isIosAltBrowser ? 'Copy Link for Safari' : 'Install BlocTag App';
    const ctaIcon = plat.isIosAltBrowser ? 'content_copy' : 'install_mobile';
    return `
      <section class="v2-pwa-hero-card" data-install-only>
        <div class="v2-pwa-hero-main">
          <img class="v2-pwa-hero-icon" src="/icons/icon-192.png" width="52" height="52" alt="">
          <div class="v2-pwa-hero-copy">
            <span class="v2-pwa-hero-badge">${icon('verified', 14)}<span>${badge}</span></span>
            <h2>Get the BlocTag App</h2>
            <p>${sub}</p>
          </div>
        </div>
        <div class="v2-pwa-hero-actions">
          <button type="button" class="v2-btn v2-btn-primary" data-action="install-pwa">${icon(ctaIcon)}<span>${ctaLabel}</span></button>
        </div>
      </section>`;
  }

  function heroHtml(w, plat) {
    const mobileWeb = plat.isMobileBrowser;
    const primaryAction = mobileWeb
      ? `<button type="button" class="v2-btn v2-btn-primary" data-action="install-pwa">${icon('install_mobile')}<span>Install BlocTag App</span></button>`
      : w
        ? `<button type="button" class="v2-btn v2-btn-primary" data-home-post>${icon('add_a_photo')}<span>Share a photo</span></button>`
        : `<button type="button" class="v2-btn v2-btn-primary" data-nav="create-wallet">${icon('account_balance_wallet')}<span>Create or import a wallet</span></button>`;
    const desktopInstallBtn = (!plat.isStandalone && !mobileWeb)
      ? `<button type="button" class="v2-btn v2-btn-soft" data-action="install-pwa" data-install-only>${icon('download')}<span>Install App</span></button>`
      : '';
    return `
      <section class="v2-land-hero">
        <div class="v2-land-copy">
          <span class="v2-land-eyebrow"><span class="v2-wallet-dot"></span><span>BlocTag · LockTrace MainNet</span></span>
          <h1>Share it. Own it.<br><em>Get paid for it.</em></h1>
          <p>BlocTag is a social network on its own blockchain. Your posts and photos are written into blocks, and every like and comment pays you directly.</p>
          <div class="v2-land-cta-row">
            ${primaryAction}
            <button type="button" class="v2-btn v2-btn-secondary" data-nav="space">${icon('groups', 18)}<span>Explore Space</span></button>
            ${desktopInstallBtn}
          </div>
        </div>
        <div class="v2-land-shots" data-shots hidden></div>
      </section>`;
  }

  function balanceHtml(w) {
    const usd = !V2.state.hideBalance && V2.state.balance != null ? V2.fmtUsd(V2.state.balance) : '';
    return `
      <section class="v2-card v2-row between wrap" style="gap:14px;">
        <div style="min-width:0;">
          <span class="v2-card-label">Your balance${w.is_burned ? ' · Closed wallet' : ''}</span>
          <div class="v2-balance-amount" style="text-align:left;margin-top:4px;">${V2.balanceDisplay()}</div>
          <div class="v2-balance-sub"><span data-balance-usd>${V2.esc(usd)}</span> · ${V2.esc(w.primary_bns || V2.shortAddr(w.address))}</div>
        </div>
        <div class="v2-row wrap" style="gap:8px;">
          <button type="button" class="v2-btn v2-btn-primary sm" data-nav="send">${icon('north_east', 16)}<span>Send</span></button>
          <button type="button" class="v2-btn v2-btn-secondary sm" data-action="open-receive">Receive</button>
          <button type="button" class="v2-btn v2-btn-secondary sm" data-nav="wallet">Open wallet</button>
        </div>
      </section>`;
  }

  /* Our game lives on its own address, away from the wallet's storage. */
  function gameHtml() {
    return `
      <section class="v2-land-game">
        <img src="/uiv2/media/yaban.jpg?v=1" width="960" height="574" loading="lazy" alt="The traveller of Yaban at the edge of a forest made of blocks">
        <div class="v2-land-game-copy">
          <span class="v2-card-label">Our game</span>
          <h2>Yaban</h2>
          <p>Your plane went down in an endless wild land. Dig, build, hunt and follow your father's map. Free to play, no wallet needed.</p>
          <div class="v2-row wrap" style="gap:10px;">
            <a class="v2-btn v2-btn-primary" href="https://yaban.bloctag.space/" target="_blank" rel="noopener">${icon('sports_esports')}<span>Play now</span></a>
            <a class="v2-btn v2-btn-secondary" href="/download/Yaban.html" download="Yaban.html">${icon('download')}<span>Download<span data-game-size></span></span></a>
          </div>
          <small>The download is one file. Open it in your browser and play without internet.</small>
          <button type="button" class="v2-land-replay" data-replay>${icon('movie', 16)}<span>Watch the opening film</span></button>
        </div>
      </section>`;
  }

  /* What one like or comment pays the owner of a post. Prices and royalty come from the network. */
  function earningsHtml() {
    const c = V2.photos.config();
    const share = V2.photos.royaltyPercent() / 100;
    const rows = [
      ['favorite', 'Like on a photo', c.like_fee_bct], ['chat_bubble', 'Comment on a photo', c.comment_fee_bct],
      ['favorite', 'Like on a text post', 0.01], ['chat_bubble', 'Comment on a text post', 0.02]
    ].filter((_, i) => c.new_split_active || i > 1);
    return `
      <h2 class="v2-land-h2">You keep ${V2.photos.royaltyPercent()}% of every like and comment</h2>
      <div class="v2-land-earn" role="table" aria-label="Earnings per like and comment">
        ${rows.map(([ico, name, fee]) => `
          <div role="row">
            <span role="cell">${icon(ico, 18)} ${name}</span>
            <span role="cell" class="mono">${bct(fee)} BCT</span>
            <strong role="cell" class="mono">+${bct(fee * share)} for you</strong>
          </div>`).join('')}
      </div>
      <p class="v2-page-sub">The rest goes to the people who run the network${c.new_split_active ? '' : ' and to the treasury'}.</p>`;
  }

  const STEPS = [
    ['Create your wallet', 'You get 12 secret words. They stay on your device: no email, no phone number.'],
    ['Share in Space', 'Post a thought or a photo. You see the price before you sign.'],
    ['Earn from your audience', 'Royalties arrive in your wallet with each like and comment.']
  ];
  const SHORTCUTS = [
    ['bns', 'alternate_email', 'BNS names', 'Your own .bct name'], ['bridge', 'sync_alt', 'Bridge', 'BCT to wBCT on Base'],
    ['nodes', 'dns', 'Nodes & staking', 'Run the network and earn'], ['explorer', 'explore', 'Explorer', 'Blocks and transactions'],
    ['system-wallets', 'account_balance', 'System wallets', 'Treasury and vaults'], ['settings', 'tune', 'Settings', 'Security and app']
  ];

  P.home = async function renderHome(container) {
    container.className = 'v2-container v2-land';
    const w = V2.state.wallet;
    const plat = V2.getInstallPlatform ? V2.getInstallPlatform() : { isStandalone: V2.isStandalonePwa(), isMobileBrowser: false };
    const showWalletBar = Boolean(w && !plat.isMobileBrowser);
    const dark = document.documentElement.getAttribute('data-theme') === 'dark';
    container.innerHTML = `
      ${plat.isMobileBrowser ? installCardHtml(plat) : ''}
      ${heroHtml(w, plat)}
      <div data-balance ${showWalletBar ? '' : 'hidden'}>${showWalletBar ? balanceHtml(w) : ''}</div>
      <div class="v2-grid-4 v2-compact-stats" data-stats aria-label="Network now"></div>

      ${gameHtml()}

      <section class="v2-land-split">
        <div data-earn>${earningsHtml()}</div>
        <div>
          <h2 class="v2-land-h2">Start in three steps</h2>
          <ol class="v2-land-steps">${STEPS.map(([title, text]) => `<li><strong>${title}</strong><span>${text}</span></li>`).join('')}</ol>
        </div>
      </section>

      <section class="v2-card v2-stack" data-avatars hidden>
        <div class="v2-card-head">
          <div><h2 class="v2-card-title">Animal avatars</h2><p class="v2-page-sub" style="margin:2px 0 0;">Pick a companion and a color. New color combinations start at 0.10 BCT.</p></div>
          <button type="button" class="v2-btn v2-btn-secondary xs" data-nav="profile">Avatar studio</button>
        </div>
        <div class="v2-land-avatars" data-avatar-row></div>
      </section>

      <div class="v2-land-links">
        ${SHORTCUTS.map(([page, ico, title, text]) => `
          <button type="button" class="v2-list-item clickable" data-nav="${page}">
            <span class="v2-avatar">${icon(ico)}</span>
            <span style="min-width:0;text-align:left;flex:1;"><strong class="v2-truncate">${title}</strong><small class="v2-truncate">${text}</small></span>
          </button>`).join('')}
      </div>

      <section class="v2-card v2-stack">
        <div class="v2-card-head">
          <div>
            <h2 class="v2-card-title">Switch interface</h2>
            <p class="v2-page-sub" style="margin:2px 0 0;">You are using UI v2. Open Classic Pro Mode or Simple Mode anytime.</p>
          </div>
        </div>
        <div class="v2-land-modes">
          <a href="/?classic=1&amp;mode=pro" class="v2-list-item clickable v2-land-mode-link">
            <span class="v2-avatar">${icon('bolt')}</span>
            <span style="min-width:0;text-align:left;flex:1;"><strong class="v2-truncate">Pro Mode</strong><small class="v2-truncate">Full classic protocol dashboard &amp; tools</small></span>
            ${icon('arrow_forward', 18)}
          </a>
          <a href="/?classic=1&amp;mode=simple" class="v2-list-item clickable v2-land-mode-link">
            <span class="v2-avatar">${icon('smartphone')}</span>
            <span style="min-width:0;text-align:left;flex:1;"><strong class="v2-truncate">Simple Mode</strong><small class="v2-truncate">Classic streamlined mobile interface</small></span>
            ${icon('arrow_forward', 18)}
          </a>
        </div>
      </section>

      <section class="v2-card">
        <div class="v2-card-head">
          <h2 class="v2-card-title">Latest on the network</h2>
          <button type="button" class="v2-btn v2-btn-ghost xs" data-nav="explorer">View all</button>
        </div>
        <div class="v2-stack" data-txs>${V2.skeletonRows(4)}</div>
      </section>

      <section class="v2-card v2-stack">
        <div class="v2-row between wrap">
          <h2 class="v2-card-title">Check that you are on the real site</h2>
          <button type="button" class="v2-btn v2-btn-secondary xs" data-nav="site-security">Verify this site</button>
        </div>
        <p class="v2-page-sub" style="margin:0;">Only <strong>locktrace.space</strong> and <strong>bloctag.space</strong> are official. We have <strong>no token on pump.fun</strong> or similar sites. The only external token is wBCT on Base. Never type your 12 words into another site.</p>
        <div class="v2-list-item wrap">
          <div style="min-width:0;"><small style="color:var(--v2-text-muted);">Official wBCT contract on Base</small><div class="mono" style="font-size:11.5px;word-break:break-all;">${WBCT}</div></div>
          <div class="v2-row"><button type="button" class="v2-btn v2-btn-secondary xs" data-copy="${WBCT}">Copy</button><a href="https://basescan.org/token/${WBCT}" target="_blank" rel="noopener" class="v2-btn v2-btn-ghost xs">BaseScan</a></div>
        </div>
      </section>

      <footer class="v2-land-foot">
        <div class="v2-row wrap" style="gap:4px;">
          <a href="/docs/LockTrace_Whitepaper.pdf" target="_blank" rel="noopener">Whitepaper</a>
          <a href="https://x.com/bloctag" target="_blank" rel="noopener">X</a>
          <a href="https://t.me/LOCKTRACESPACE" target="_blank" rel="noopener">Telegram</a>
          <a href="https://github.com/LodosLawson/locktrace-blockchain" target="_blank" rel="noopener">GitHub</a>
          <a href="https://app.uniswap.org/#/swap?chain=base&outputCurrency=${WBCT}" target="_blank" rel="noopener">Uniswap</a>
          <a href="https://dexscreener.com/base/${WBCT}" target="_blank" rel="noopener">DexScreener</a>
        </div>
        <div class="v2-row wrap" style="gap:6px;">
          ${!plat.isStandalone ? `<button type="button" class="v2-land-foot-install" data-action="install-pwa" data-install-only>${icon('install_mobile', 16)}<span>Install App</span></button>` : ''}
          <button type="button" data-toggle-theme><span class="material-symbols-outlined" data-theme-ico style="font-size:16px;" aria-hidden="true">${dark ? 'light_mode' : 'dark_mode'}</span><span data-theme-lbl>${dark ? 'Light' : 'Dark'}</span></button>
        </div>
      </footer>
    `;
    const el = key => container.querySelector('[data-' + key + ']');
    el('home-post')?.addEventListener('click', () => {
      if (V2.isMobileBrowser && V2.isMobileBrowser()) {
        V2.openPwaGateModal('Install the BlocTag app to publish photos and posts on-chain.');
        return;
      }
      let composer = null;
      V2.openModal('New post', '<div id="v2-composer-host"></div>', () => composer?.clear());
      composer = V2.mountComposer(document.getElementById('v2-composer-host'), { onPublished: () => { V2.closeModal(); V2.navigate('space'); } });
    });

    el('replay')?.addEventListener('click', () => global.LTv2Intro?.play());

    const stats = () => {
      const st = V2.state.stats || {};
      const cell = (label, value) => `<div class="v2-stat"><span class="v2-stat-lbl">${label}</span><span class="v2-stat-val mono">${V2.esc(value)}</span></div>`;
      const count = n => (n == null ? '—' : V2.fmtNum(n, 0));
      el('stats').innerHTML = cell('Blocks', count(st.total_blocks)) + cell('BCT price', V2.state.priceUsd ? '$' + Number(V2.state.priceUsd).toFixed(4) : '—') +
        cell('Wallets', count(st.total_wallets)) + cell('Transactions', count(st.total_transactions));
    };
    stats();

    const load = async (task) => { try { await task(); } catch (_) { /* The rest of the page stays usable. */ } };
    await Promise.all([
      load(async () => { if (showWalletBar) { await V2.refreshBalance(); if (container.isConnected) el('balance').innerHTML = balanceHtml(w); } }),
      load(async () => { await V2.refreshNetwork(); if (container.isConnected) stats(); }),
      load(async () => {
        const file = await fetch('/download/Yaban.html', { method: 'HEAD' });
        const bytes = Number(file.headers.get('content-length'));
        if (file.ok && bytes > 1e6 && container.isConnected) el('game-size').textContent = ` (${(bytes / 1e6).toFixed(1)} MB)`;
      }),
      load(async () => { await V2.photos.loadConfig(); if (container.isConnected) el('earn').innerHTML = earningsHtml(); }),
      load(async () => {
        const res = await V2.apiGet('/api/v1/space/feed?limit=30&feed_type=latest');
        const shots = (res.data?.posts || []).filter(p => p.media && !p.blurred).slice(0, 3);
        if (!shots.length || !container.isConnected) return;
        el('shots').hidden = false;
        el('shots').innerHTML = shots.map(p => `
          <button type="button" class="v2-land-shot" data-home-photo="${V2.esc(p.post_id)}" aria-label="Open photo${p.content ? ': ' + V2.esc(p.content) : ''}">
            ${V2.photos.imageHtml(p)}
            <span class="mono">${icon('favorite', 14)} ${V2.esc(p.likes_count ?? 0)}</span>
          </button>`).join('');
        el('shots').addEventListener('click', ev => {
          const shot = ev.target.closest('[data-home-photo]');
          if (shot) V2.navigate('post', { postId: shot.dataset.homePhoto });
        });
      }),
      load(async () => {
        const res = await V2.apiGet('/api/v1/avatars/catalog');
        const list = (res.data?.catalog || []).filter(a => V2.safeAvatarUrl(a.image_url));
        if (!list.length || !container.isConnected) return;
        el('avatars').hidden = false;
        el('avatar-row').innerHTML = list.map(a => `<button type="button" data-nav="profile" title="${V2.esc(a.name)}"><img src="${V2.esc(V2.safeAvatarUrl(a.image_url))}" width="52" height="52" loading="lazy" alt=""><small>${V2.esc(a.name)}</small></button>`).join('');
      }),
      (async () => {
        let html;
        try {
          const list = V2.unwrapList(await V2.apiGet('/api/v1/transactions/latest?limit=5'), 'transactions').slice(0, 5);
          html = list.map(tx => `
            <button type="button" class="v2-list-item clickable" data-open-tx="${V2.esc(tx.tx_hash || tx.hash || '')}" style="width:100%;text-align:left;">
              <div style="min-width:0;">
                <div style="font-size:13.5px;font-weight:600;">${V2.esc(V2.activity(tx, tx.sender || '').label)}</div>
                <div class="mono v2-truncate" style="font-size:11.5px;color:var(--v2-text-muted);">${V2.esc(V2.shortAddr(tx.sender || tx.from))} · ${V2.esc(V2.timeAgo(tx.timestamp))}</div>
              </div>
              <div class="mono" style="font-weight:600;white-space:nowrap;">${V2.esc(V2.fmtBct(tx.amount || 0))}</div>
            </button>`).join('') || '<p class="v2-page-sub">No transactions yet.</p>';
        } catch (_) {
          html = '<p class="v2-page-sub">Transactions could not be loaded. Check your connection.</p>';
        }
        if (container.isConnected) el('txs').innerHTML = html;
      })()
    ]);
  };
})(window);
