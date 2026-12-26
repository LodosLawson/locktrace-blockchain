/* ==========================================================================
   LockTrace UI v2 — Router, Modals, Vault Unlock & PWA Controller (English)
   Zero Inline Events · Strict CSP Compliant · iOS/Android Scroll-Locked
   ========================================================================== */

(function (global) {
  'use strict';

  const V2 = global.LTv2;
  const reactions = new Map();
  Object.defineProperty(V2.state, 'likedIds', {
    get() {
      const address = V2.state.wallet?.address || '';
      if (!reactions.has(address)) reactions.set(address, new Set());
      return reactions.get(address);
    }
  });

  const tapKey = 'locktrace_uiv2_double_tap_like';
  V2.doubleTapLike = true;
  try { V2.doubleTapLike = localStorage.getItem(tapKey) !== 'off'; } catch (_err) {}
  V2.setDoubleTapLike = function (enabled) {
    V2.doubleTapLike = Boolean(enabled);
    try {
      localStorage.setItem(tapKey, enabled ? 'on' : 'off');
      return true;
      const rnBtn = modalBody().querySelector('#v2-net-release-notes-btn');
      if (rnBtn) rnBtn.addEventListener('click', () => V2.closeModal(), { capture: true });
    } catch (_err) { return false; }
  };
  global.addEventListener?.('storage', ev => {
    if (ev.key !== tapKey && ev.key !== null) return;
    V2.doubleTapLike = ev.newValue !== 'off';
    const toggle = document.getElementById('v2-double-tap-like');
    if (toggle) toggle.checked = V2.doubleTapLike;
    const hint = document.querySelector('[data-reel-hint]');
    if (hint) {
      hint.previousElementSibling.textContent = V2.doubleTapLike ? 'favorite' : 'keyboard_arrow_down';
      hint.textContent = V2.doubleTapLike ? 'Double-tap to like · 0.01 BCT' : 'Swipe up';
    }
  });

  const postingLikes = new Set();
  V2.likePost = async function (button, pid) {
    const address = V2.state.wallet?.address;
    if (!address) { V2.toast('Connect a wallet to like posts.', true); return false; }
    const key = address + ':' + pid;
    const liked = V2.state.likedIds;
    if (!pid || button.disabled || button.classList.contains('v2-liked') ||
        liked.has('post:' + pid) || postingLikes.has(key)) return false;
    postingLikes.add(key);
    button.disabled = true;
    try {
      const auth = await V2.signAction('SPACE_LIKE:' + address + ':' + pid, true);
      if (V2.state.wallet?.address !== address || !button.isConnected) return false;
      const response = await V2.apiPost('/api/v1/space/like', { liker: address, post_id: pid, ...auth });
      const data = response.data;
      if (data?.post_id !== pid) throw new Error('Like status unavailable. Refresh before retrying.');
      liked.add('post:' + pid);
      V2.hideReelHint?.();
      if (V2.state.wallet?.address !== address) return false;
      void V2.refreshBalance(true);
      const confirmed = data.status === 'confirmed';
      V2.toast(confirmed ? 'Post liked!' : 'Like submitted. Awaiting confirmation.');
      if (!button.isConnected) return false;
      button.classList.add('v2-liked');
      button.setAttribute('aria-pressed', 'true');
      const count = button.querySelector('[data-like-cnt]');
      if (count && Number.isInteger(data.likes_count)) count.textContent = String(data.likes_count);
      return true;
    } catch (err) {
      V2.toast(err.message || 'Like failed', true);
      return false;
    } finally {
      postingLikes.delete(key);
      button.disabled = false;
    }
  };

  V2.applyTheme = function applyTheme(theme) {
    const t = theme === 'dark' ? 'dark' : 'light';
    document.documentElement.setAttribute('data-theme', t);
    try { localStorage.setItem('locktrace_uiv2_theme', t); } catch (_e) {}
    const meta = document.querySelector('meta[name="theme-color"]');
    if (meta) meta.setAttribute('content', t === 'dark' ? '#131315' : '#f4f6f8');
    document.querySelectorAll('[data-theme-ico]').forEach((el) => {
      el.textContent = t === 'dark' ? 'light_mode' : 'dark_mode';
    });
    document.querySelectorAll('[data-theme-lbl]').forEach((el) => {
      el.textContent = t === 'dark' ? 'Light' : 'Dark';
    });
    return t;
  };

  V2.toggleTheme = function toggleTheme() {
    const cur = document.documentElement.getAttribute('data-theme') || 'light';
    const next = V2.applyTheme(cur === 'dark' ? 'light' : 'dark');
    V2.toast(next === 'dark' ? 'Dark theme enabled' : 'Light theme enabled');
  };

  V2.isStandalonePwa = function isStandalonePwa() {
    try {
      return Boolean(
        (global.matchMedia && global.matchMedia('(display-mode: standalone)').matches)
        || (global.matchMedia && global.matchMedia('(display-mode: fullscreen)').matches)
        || global.navigator.standalone === true
      );
    } catch (_e) { return false; }
  };

  V2.getInstallPlatform = function getInstallPlatform() {
    const ua = String(global.navigator?.userAgent || '');
    const maxTouch = Number(global.navigator?.maxTouchPoints || 0);
    const isStandalone = V2.isStandalonePwa();
    const isIos = /iPhone|iPad|iPod/i.test(ua) || (/\bMacintosh\b/i.test(ua) && maxTouch > 1);
    const isAndroid = /Android/i.test(ua);
    const isIosAltBrowser = Boolean(isIos && (
      /CriOS|FxiOS|EdgiOS|OPiOS|DuckDuckGo|Brave|GSA\/|Instagram|FBAN|FBAV|FB_IAB|Line\/|TikTok|BytedanceWebview|musical_ly|Twitter|X-Client|Snapchat|LinkedInApp|Telegram|WhatsApp|MicroMessenger/i.test(ua)
      || !(/Safari/i.test(ua) && /AppleWebKit/i.test(ua))
    ));
    const isIosSafari = Boolean(isIos && !isIosAltBrowser);
    const isAndroidInApp = Boolean(isAndroid && /Instagram|FBAN|FBAV|FB_IAB|Line\/|TikTok|BytedanceWebview|musical_ly|Twitter|Snapchat|LinkedInApp|MicroMessenger|;\s*wv\)/i.test(ua));
    const isMacSafari = Boolean(!isIos && /\bMacintosh\b/i.test(ua) && /Safari/i.test(ua) && !/Chrome|Chromium|CriOS|Edg|OPR|Firefox/i.test(ua));
    const isMobile = Boolean(isIos || isAndroid || /IEMobile|Opera Mini|Mobile Safari/i.test(ua));
    const hasPrompt = Boolean(V2.state.deferredInstallPrompt);
    return {
      isStandalone,
      isMobile,
      isMobileBrowser: Boolean(isMobile && !isStandalone),
      isIos,
      isIosSafari,
      isIosAltBrowser,
      isAndroid,
      isAndroidInApp,
      isMacSafari,
      hasPrompt
    };
  };

  V2.isMobileBrowser = function isMobileBrowser() {
    return V2.getInstallPlatform().isMobileBrowser;
  };

  const MOBILE_BROWSER_PREVIEW_ROUTES = new Set(['explorer', 'system-wallets', 'api-docs', 'site-security']);

  V2.isMobileBrowserAllowedRoute = function isMobileBrowserAllowedRoute(target, opts = {}) {
    if (target === 'home' || MOBILE_BROWSER_PREVIEW_ROUTES.has(target)) return true;
    if (target === 'post' && opts && opts.postId) return true;
    if (target === 'rooms' && opts && opts.roomId) return true;
    return false;
  };

  V2.syncInstallUi = function syncInstallUi() {
    const plat = V2.getInstallPlatform();
    document.body.classList.toggle('v2-standalone-pwa', plat.isStandalone);
    document.body.classList.toggle('v2-mobile-browser', plat.isMobileBrowser);
    if (!plat.isMobileBrowser) {
      document.body.classList.remove('v2-mobile-pwa-wall');
    }
    document.querySelectorAll('[data-install-only]').forEach((el) => {
      el.hidden = plat.isStandalone;
    });
    const readyBar = document.getElementById('v2-mpw-android-ready');
    const manualSteps = document.getElementById('v2-mpw-android-manual');
    if (readyBar && manualSteps) {
      readyBar.hidden = !plat.hasPrompt;
      manualSteps.hidden = plat.hasPrompt;
    }
  };

  V2.isGuestSharedLocked = function isGuestSharedLocked() {
    return Boolean(V2.state.guestSharedEntry && (!V2.state.wallet || V2.isMobileBrowser()) && !V2.isStandalonePwa());
  };

  function _uiv2EntryUrl() {
    return global.location.origin + '/uiv2/';
  }

  function _verifiedHostLabel() {
    const h = String(global.location.hostname || '').toLowerCase();
    return h.includes('bloctag.space') ? 'bloctag.space' : 'locktrace.space';
  }

  async function _copyAppUrlForBrowser(btn, copiedLabel, toastMsg) {
    const url = _uiv2EntryUrl();
    let ok = false;
    try {
      if (global.navigator?.clipboard?.writeText) {
        await global.navigator.clipboard.writeText(url);
        ok = true;
      }
    } catch (_e) { ok = false; }
    if (!ok) {
      try {
        const ta = document.createElement('textarea');
        ta.value = url;
        ta.setAttribute('readonly', '');
        ta.className = 'v2-sr-file';
        document.body.appendChild(ta);
        ta.select();
        ta.setSelectionRange(0, url.length);
        ok = Boolean(document.execCommand && document.execCommand('copy'));
        ta.remove();
      } catch (_e2) { ok = false; }
    }
    if (ok) {
      V2.toast(toastMsg);
      if (btn) {
        btn.classList.add('is-copied');
        const ico = btn.querySelector('.material-symbols-outlined');
        const lbl = btn.querySelector('[data-cta-label]') || btn.querySelector('span:last-child');
        if (ico) ico.textContent = 'check_circle';
        if (lbl) lbl.textContent = copiedLabel;
      }
    } else {
      V2.toast('Copy unavailable — enter ' + _verifiedHostLabel() + '/uiv2/ directly', true);
    }
    return ok;
  }

  V2.openIosInstallSheet = function openIosInstallSheet() {
    V2.openModal('Install BlocTag on iPhone', `
      <div class="v2-ios-sheet">
        <div class="v2-pwa-gate-brand">
          <img src="/icons/icon-192.png" width="52" height="52" alt="" class="v2-pwa-gate-logo">
          <div>
            <div class="v2-pwa-gate-name">BlocTag</div>
            <div class="v2-pwa-gate-sub">iOS App Profile · LockTrace MainNet</div>
          </div>
        </div>

        <div class="v2-ios-steps">
          <div class="v2-ios-step-card">
            <span class="v2-ios-step-badge"><span class="material-symbols-outlined">download</span></span>
            <div class="v2-ios-step-body">
              <strong>1. Tap "Allow" to download profile</strong>
              <span>Safari will prompt you to download the <em>BlocTag.mobileconfig</em> app profile.</span>
            </div>
          </div>
          <div class="v2-ios-step-card">
            <span class="v2-ios-step-badge"><span class="material-symbols-outlined">settings</span></span>
            <div class="v2-ios-step-body">
              <strong>2. Open Settings → Profile Downloaded</strong>
              <span>Tap <em>Profile Downloaded</em> at the top of iPhone Settings (or General → VPN &amp; Device Management).</span>
            </div>
          </div>
          <div class="v2-ios-step-card">
            <span class="v2-ios-step-badge"><span class="material-symbols-outlined">check_circle</span></span>
            <div class="v2-ios-step-body">
              <strong>3. Tap "Install"</strong>
              <span>BlocTag appears on your Home Screen and launches full-screen.</span>
            </div>
          </div>
        </div>

        <a href="/download/bloctag.mobileconfig" class="v2-btn v2-btn-primary block" id="v2-ios-profile-btn">
          <span class="material-symbols-outlined">download</span>
          <span>Download iPhone App Profile</span>
        </a>

        <div class="v2-ios-safari-pointer" role="note">
          <span class="material-symbols-outlined v2-ios-arrow-ico" aria-hidden="true">ios_share</span>
          <span>Or use Safari's <strong>Share → Add to Home Screen</strong> directly</span>
        </div>
      </div>
    `);
  };

  V2.openIosSafariRequiredSheet = function openIosSafariRequiredSheet() {
    const appUrl = _uiv2EntryUrl();
    V2.openModal('Open in Safari to Install', `
      <div class="v2-ios-sheet">
        <div class="v2-pwa-gate-brand">
          <img src="/icons/icon-192.png" width="52" height="52" alt="" class="v2-pwa-gate-logo">
          <div>
            <div class="v2-pwa-gate-name">Safari Required on iOS</div>
            <div class="v2-pwa-gate-sub">iPhone &amp; iPad Home Screen installation</div>
          </div>
        </div>

        <p class="v2-page-sub" style="margin:0;">
          Apple iOS requires <strong>Safari</strong> to install full-screen Home Screen apps with isolated local storage. Copy the link below and open it in Safari.
        </p>

        <div class="v2-ios-steps">
          <div class="v2-ios-step-card">
            <span class="v2-ios-step-badge"><span class="material-symbols-outlined">content_copy</span></span>
            <div class="v2-ios-step-body">
              <strong>1. Copy the official app link</strong>
              <span>Or tap <em>Open in Safari</em> from your current browser menu.</span>
            </div>
          </div>
          <div class="v2-ios-step-card">
            <span class="v2-ios-step-badge"><span class="material-symbols-outlined">ios_share</span></span>
            <div class="v2-ios-step-body">
              <strong>2. Paste in Safari → Share → Add to Home Screen</strong>
              <span>Launch BlocTag directly from your Home Screen like a native app.</span>
            </div>
          </div>
        </div>

        <button type="button" class="v2-btn v2-btn-primary block" id="v2-ios-copy-safari-btn">
          <span class="material-symbols-outlined">content_copy</span>
          <span>Copy Link for Safari</span>
        </button>
      </div>
    `);

    const copyBtn = document.getElementById('v2-ios-copy-safari-btn');
    if (copyBtn) {
      copyBtn.addEventListener('click', () => {
        void _copyAppUrlForBrowser(copyBtn, 'Copied — Paste in Safari', 'Link copied — paste in Safari');
      });
    }
  };

  V2.openFallbackInstallModal = function openFallbackInstallModal(plat = V2.getInstallPlatform()) {
    const appUrl = _uiv2EntryUrl();
    let heading = 'Install on Your Device';
    let step1 = ['install_desktop', '1. Open your browser install menu', 'Click the Install icon in the address bar (Chrome / Edge / Brave) or File → Add to Dock (macOS Safari).'];
    let step2 = ['check_circle', '2. Confirm "Install BlocTag"', 'Launch BlocTag in its own standalone window with dedicated local vault storage.'];

    if (plat.isAndroidInApp) {
      heading = 'Open in Chrome to Install';
      step1 = ['open_in_new', '1. Tap the menu (⋮) → Open in Chrome', 'In-app browsers block Home Screen installation on Android.'];
      step2 = ['install_mobile', '2. Tap "Install app" in Chrome', 'BlocTag installs cleanly onto your Android Home Screen in seconds.'];
    } else if (plat.isAndroid) {
      heading = 'Install on Android';
      step1 = ['more_vert', '1. Tap the browser menu (⋮)', 'Open the top-right menu in Chrome or your Android browser.'];
      step2 = ['install_mobile', '2. Tap "Install app" or "Add to Home screen"', 'Confirm to add BlocTag directly to your Home Screen.'];
    } else if (plat.isMacSafari) {
      heading = 'Add BlocTag to macOS Dock';
      step1 = ['ios_share', '1. Click Share (or File) in Safari', 'Open the Share button in the top-right Safari toolbar.'];
      step2 = ['dock_to_bottom', '2. Choose "Add to Dock"', 'Click Add to run BlocTag as a standalone macOS app.'];
    }

    V2.openModal(heading, `
      <div class="v2-ios-sheet">
        <div class="v2-pwa-gate-brand">
          <img src="/icons/icon-192.png" width="52" height="52" alt="" class="v2-pwa-gate-logo">
          <div>
            <div class="v2-pwa-gate-name">BlocTag by LockTrace</div>
            <div class="v2-pwa-gate-sub">Official Standalone App · UI v2</div>
          </div>
        </div>

        <div class="v2-ios-steps">
          <div class="v2-ios-step-card">
            <span class="v2-ios-step-badge"><span class="material-symbols-outlined">${step1[0]}</span></span>
            <div class="v2-ios-step-body">
              <strong>${V2.esc(step1[1])}</strong>
              <span>${V2.esc(step1[2])}</span>
            </div>
          </div>
          <div class="v2-ios-step-card">
            <span class="v2-ios-step-badge"><span class="material-symbols-outlined">${step2[0]}</span></span>
            <div class="v2-ios-step-body">
              <strong>${V2.esc(step2[1])}</strong>
              <span>${V2.esc(step2[2])}</span>
            </div>
          </div>
        </div>

        <button type="button" class="v2-btn v2-btn-secondary sm block" id="v2-fallback-copy-link">
          <span class="material-symbols-outlined">content_copy</span>
          <span>Copy Official App Link</span>
        </button>
      </div>
    `);

    const copyBtn = document.getElementById('v2-fallback-copy-link');
    if (copyBtn) {
      copyBtn.addEventListener('click', () => {
        V2.copyText(appUrl, plat.isAndroidInApp ? 'Link copied — paste in Chrome' : 'Official app link copied');
      });
    }
  };

  V2.triggerPwaInstall = async function triggerPwaInstall(opts = {}) {
    const plat = V2.getInstallPlatform();
    if (plat.isStandalone) {
      V2.closeModal();
      V2.toast('BlocTag is already installed on your device.');
      return;
    }

    const promptEv = V2.state.deferredInstallPrompt;
    if (promptEv) {
      try {
        promptEv.prompt();
        const choice = await promptEv.userChoice;
        V2.state.deferredInstallPrompt = null;
        V2.syncInstallUi();
        if (choice && choice.outcome === 'accepted') {
          V2.closeModal();
          V2.toast('Installing BlocTag App…');
        }
      } catch (_err) {
        V2.state.deferredInstallPrompt = null;
        V2.syncInstallUi();
      }
      return;
    }

    if (plat.isIosAltBrowser) {
      if (opts.inlineWall) {
        await _copyAppUrlForBrowser(opts.buttonEl, 'Copied — Paste in Safari', 'Link copied — paste in Safari');
        return;
      }
      V2.openIosSafariRequiredSheet();
      return;
    }

    if (plat.isIosSafari) {
      if (opts.inlineWall) {
        const stepsEl = document.getElementById('v2-mpw-ios-steps');
        const statusEl = document.getElementById('v2-mpw-ios-status');
        if (stepsEl) stepsEl.classList.add('is-active');
        if (statusEl) statusEl.hidden = false;
        if (!opts.skipAutoDownload) {
          try {
            global.location.assign('/download/bloctag.mobileconfig');
          } catch (_e) { /* user can retry or use Share -> Add to Home Screen */ }
        }
        return;
      }
      V2.openIosInstallSheet();
      if (!opts.skipAutoDownload) {
        try {
          global.location.assign('/download/bloctag.mobileconfig');
        } catch (_e) { /* user can tap the Download button in the sheet */ }
      }
      return;
    }

    if (plat.isAndroidInApp && opts.inlineWall) {
      await _copyAppUrlForBrowser(opts.buttonEl, 'Copied — Paste in Chrome', 'Link copied — open Chrome and paste');
      return;
    }

    if (opts.inlineWall) {
      const manualEl = document.getElementById('v2-mpw-android-manual');
      const readyEl = document.getElementById('v2-mpw-android-ready');
      if (readyEl) readyEl.hidden = true;
      if (manualEl) {
        manualEl.hidden = false;
        manualEl.classList.add('is-active');
      }
      V2.toast('Tap the browser menu (⋮) → Install app');
      return;
    }

    V2.openFallbackInstallModal(plat);
  };

  V2.renderMobilePwaWall = async function renderMobilePwaWall(container) {
    container.className = 'v2-container v2-mpw-wrap';
    const plat = V2.getInstallPlatform();
    const isDark = document.documentElement.getAttribute('data-theme') === 'dark';
    const hostLbl = _verifiedHostLabel();
    const cleanUrl = hostLbl + '/uiv2/';
    const blocks = V2.state.stats?.total_blocks;
    const liveLabel = blocks != null ? ('MainNet · Live · #' + V2.fmtNum(blocks, 0)) : 'MainNet · Live';

    let installCardBody = '';
    if (plat.isIosSafari) {
      installCardBody = `
        <button type="button" class="v2-mpw-cta" id="v2-mpw-primary-btn">
          <span class="material-symbols-outlined" aria-hidden="true">install_mobile</span>
          <span data-cta-label>Install BlocTag for iPhone</span>
        </button>
        <div class="v2-mpw-status-note" id="v2-mpw-ios-status" role="status" hidden>
          <span class="material-symbols-outlined" aria-hidden="true">check_circle</span>
          <span>Tap <strong>"Allow"</strong> on the iOS prompt, then open <strong>Settings</strong>.</span>
        </div>
        <ol class="v2-mpw-steps" id="v2-mpw-ios-steps" aria-label="iPhone installation steps">
          <li class="v2-mpw-step">
            <span class="v2-mpw-step-num mono" aria-hidden="true">1</span>
            <div class="v2-mpw-step-copy"><strong>Tap "Allow"</strong><span>on the iOS download prompt</span></div>
          </li>
          <li class="v2-mpw-step">
            <span class="v2-mpw-step-num mono" aria-hidden="true">2</span>
            <div class="v2-mpw-step-copy"><strong>Settings → Profile Downloaded</strong><span>at the top of iPhone Settings</span></div>
          </li>
          <li class="v2-mpw-step">
            <span class="v2-mpw-step-num mono" aria-hidden="true">3</span>
            <div class="v2-mpw-step-copy"><strong>Tap "Install"</strong><span>BlocTag appears on your Home Screen</span></div>
          </li>
        </ol>
        <details class="v2-mpw-alt">
          <summary>
            <span class="material-symbols-outlined" aria-hidden="true">ios_share</span>
            <span>Prefer Safari Share? Tap Share (↑) → Add to Home Screen</span>
            <span class="material-symbols-outlined v2-mpw-alt-chev" aria-hidden="true">expand_more</span>
          </summary>
          <div class="v2-mpw-alt-body">
            Tap Safari's <strong>Share (↑)</strong> icon in the address bar, scroll down and tap <strong>Add to Home Screen</strong>, then confirm <strong>Add</strong>.
          </div>
        </details>
      `;
    } else if (plat.isIosAltBrowser) {
      installCardBody = `
        <div class="v2-mpw-notice">
          <span class="material-symbols-outlined" aria-hidden="true">explore</span>
          <div>
            <strong>Open in Safari to install on iPhone</strong>
            <span>iOS requires Safari to install Home Screen apps with isolated wallet storage.</span>
          </div>
        </div>
        <button type="button" class="v2-mpw-cta" id="v2-mpw-copy-btn">
          <span class="material-symbols-outlined" aria-hidden="true">content_copy</span>
          <span data-cta-label>Copy Link for Safari</span>
        </button>
        <ol class="v2-mpw-steps compact" aria-label="Open in Safari steps">
          <li class="v2-mpw-step">
            <span class="v2-mpw-step-num mono" aria-hidden="true">1</span>
            <div class="v2-mpw-step-copy"><strong>Copy link</strong><span class="mono">${V2.esc(cleanUrl)}</span></div>
          </li>
          <li class="v2-mpw-step">
            <span class="v2-mpw-step-num mono" aria-hidden="true">2</span>
            <div class="v2-mpw-step-copy"><strong>Open Safari &amp; paste</strong><span>to install BlocTag on your Home Screen</span></div>
          </li>
        </ol>
      `;
    } else if (plat.isAndroidInApp) {
      installCardBody = `
        <div class="v2-mpw-notice">
          <span class="material-symbols-outlined" aria-hidden="true">open_in_browser</span>
          <div>
            <strong>Open in Chrome to install on Android</strong>
            <span>In-app browsers block Home Screen app installation and isolated vault storage.</span>
          </div>
        </div>
        <button type="button" class="v2-mpw-cta" id="v2-mpw-copy-btn">
          <span class="material-symbols-outlined" aria-hidden="true">content_copy</span>
          <span data-cta-label>Copy Link for Chrome</span>
        </button>
        <ol class="v2-mpw-steps compact" aria-label="Open in Chrome steps">
          <li class="v2-mpw-step">
            <span class="v2-mpw-step-num mono" aria-hidden="true">1</span>
            <div class="v2-mpw-step-copy"><strong>Tap ⋮ → Open in Chrome</strong><span>or paste <span class="mono">${V2.esc(cleanUrl)}</span></span></div>
          </li>
          <li class="v2-mpw-step">
            <span class="v2-mpw-step-num mono" aria-hidden="true">2</span>
            <div class="v2-mpw-step-copy"><strong>Tap "Install app"</strong><span>BlocTag launches full-screen from Home Screen</span></div>
          </li>
        </ol>
      `;
    } else {
      installCardBody = `
        <button type="button" class="v2-mpw-cta" id="v2-mpw-primary-btn">
          <span class="material-symbols-outlined" aria-hidden="true">install_mobile</span>
          <span data-cta-label>Install BlocTag App</span>
        </button>
        <div class="v2-mpw-ready-bar" id="v2-mpw-android-ready" ${plat.hasPrompt ? '' : 'hidden'}>
          <span class="material-symbols-outlined" aria-hidden="true">verified</span>
          <span>One-tap Home Screen install ready · Zero store middlemen</span>
        </div>
        <ol class="v2-mpw-steps compact" id="v2-mpw-android-manual" aria-label="Android browser install steps" ${plat.hasPrompt ? 'hidden' : ''}>
          <li class="v2-mpw-step">
            <span class="v2-mpw-step-num mono" aria-hidden="true">1</span>
            <div class="v2-mpw-step-copy"><strong>Tap browser menu (⋮)</strong><span>in the top-right corner of Chrome</span></div>
          </li>
          <li class="v2-mpw-step">
            <span class="v2-mpw-step-num mono" aria-hidden="true">2</span>
            <div class="v2-mpw-step-copy"><strong>Tap "Install app"</strong><span>or Add to Home screen to launch full-screen</span></div>
          </li>
        </ol>
      `;
    }

    container.innerHTML = `
      <div class="v2-mpw">
        <header class="v2-mpw-topbar">
          <button type="button" class="v2-mpw-top-pill" data-nav="site-security" aria-label="Verify site security for ${V2.esc(hostLbl)}">
            <span class="material-symbols-outlined v2-mpw-verified-ico" aria-hidden="true">verified_user</span>
            <span class="mono">${V2.esc(hostLbl)}</span>
            <span class="material-symbols-outlined v2-mpw-pill-chev" aria-hidden="true">chevron_right</span>
          </button>
          <button type="button" class="v2-mpw-top-pill" data-toggle-theme aria-label="Toggle color theme">
            <span class="material-symbols-outlined" data-theme-ico aria-hidden="true">${isDark ? 'light_mode' : 'dark_mode'}</span>
            <span data-theme-lbl>${isDark ? 'Light' : 'Dark'}</span>
          </button>
        </header>

        <section class="v2-mpw-hero" aria-labelledby="v2-mpw-title">
          <div class="v2-mpw-icon-halo">
            <img class="v2-mpw-icon" src="/icons/icon-192.png" width="72" height="72" alt="BlocTag">
          </div>
          <div class="v2-mpw-brand-row">
            <span class="v2-mpw-brand-title">BlocTag</span>
            <span class="v2-mpw-official-pill">
              <span class="v2-mpw-live-dot" aria-hidden="true"></span>
              <span>UI v2 · Official App</span>
            </span>
          </div>
          <h1 class="v2-mpw-headline" id="v2-mpw-title">Own your posts. <span>Earn from every like.</span></h1>
          <p class="v2-mpw-subtitle">Install the BlocTag app to unlock your encrypted wallet, Space Reels, on-chain photos, and BCT rewards.</p>
        </section>

        <section class="v2-mpw-card" aria-label="Install BlocTag">
          ${installCardBody}
        </section>

        <section class="v2-mpw-features" aria-label="Why BlocTag runs as an installed app">
          <div class="v2-mpw-feat">
            <span class="v2-mpw-feat-ico" aria-hidden="true"><span class="material-symbols-outlined">shield_lock</span></span>
            <div class="v2-mpw-feat-copy">
              <strong>Non-Custodial Vault</strong>
              <span>12-word keys stay encrypted on your device</span>
            </div>
          </div>
          <div class="v2-mpw-feat">
            <span class="v2-mpw-feat-ico" aria-hidden="true"><span class="material-symbols-outlined">bolt</span></span>
            <div class="v2-mpw-feat-copy">
              <strong>Instant BCT Royalties</strong>
              <span>Earn directly from likes, comments &amp; photos</span>
            </div>
          </div>
          <div class="v2-mpw-feat">
            <span class="v2-mpw-feat-ico" aria-hidden="true"><span class="material-symbols-outlined">fullscreen</span></span>
            <div class="v2-mpw-feat-copy">
              <strong>Native Full-Screen Feel</strong>
              <span>Zero browser bars, isolated local storage</span>
            </div>
          </div>
        </section>

        <section class="v2-mpw-explore" aria-label="Explore documentation and pages without installing">
          <div class="v2-mpw-explore-head">
            <span>Explore without installing</span>
          </div>
          <div class="v2-mpw-explore-grid">
            <button type="button" class="v2-mpw-explore-item" id="v2-mpw-preview-home-btn">
              <span class="material-symbols-outlined" aria-hidden="true">home</span>
              <span>Home Page</span>
            </button>
            <button type="button" class="v2-mpw-explore-item" data-nav="explorer">
              <span class="material-symbols-outlined" aria-hidden="true">explore</span>
              <span>Explorer</span>
            </button>
            <button type="button" class="v2-mpw-explore-item" data-nav="system-wallets">
              <span class="material-symbols-outlined" aria-hidden="true">account_balance</span>
              <span>System Wallets</span>
            </button>
            <button type="button" class="v2-mpw-explore-item" data-nav="api-docs">
              <span class="material-symbols-outlined" aria-hidden="true">code</span>
              <span>API &amp; Docs</span>
            </button>
            <a href="/docs/LockTrace_Whitepaper.pdf" target="_blank" rel="noopener" class="v2-mpw-explore-item">
              <span class="material-symbols-outlined" aria-hidden="true">description</span>
              <span>Whitepaper</span>
            </a>
            <button type="button" class="v2-mpw-explore-item" data-release-notes aria-haspopup="dialog">
              <span class="material-symbols-outlined" aria-hidden="true">history</span>
              <span>Release Notes</span>
            </button>
          </div>
        </section>

        <footer class="v2-mpw-footer">
          <div class="v2-mpw-foot-bar">
            <span class="v2-mpw-net-pill">
              <span class="v2-mpw-live-dot" aria-hidden="true"></span>
              <span class="mono" data-mpw-net-label>${V2.esc(liveLabel)}</span>
            </span>
            <button type="button" class="v2-mpw-sec-btn" data-nav="site-security">
              <span class="material-symbols-outlined" aria-hidden="true">verified_user</span>
              <span>Verify Site Security</span>
            </button>
          </div>
          <div class="v2-mpw-domains">
            Official domains: <span class="mono">locktrace.space</span> · <span class="mono">bloctag.space</span>
          </div>
        </footer>
      </div>
    `;

    const primaryBtn = container.querySelector('#v2-mpw-primary-btn');
    if (primaryBtn) {
      primaryBtn.addEventListener('click', () => {
        void V2.triggerPwaInstall({ inlineWall: true, buttonEl: primaryBtn });
      });
    }
    const copyBtn = container.querySelector('#v2-mpw-copy-btn');
    if (copyBtn) {
      copyBtn.addEventListener('click', () => {
        void V2.triggerPwaInstall({ inlineWall: true, buttonEl: copyBtn });
      });
    }
    const previewHomeBtn = container.querySelector('#v2-mpw-preview-home-btn');
    if (previewHomeBtn) {
      previewHomeBtn.addEventListener('click', () => {
        void V2.navigate('home', { preview: true });
      });
    }

    V2.refreshNetwork?.().then(() => {
      if (!container.isConnected) return;
      const netLbl = container.querySelector('[data-mpw-net-label]');
      const blk = V2.state.stats?.total_blocks;
      if (netLbl && blk != null) {
        netLbl.textContent = 'MainNet · Live · #' + V2.fmtNum(blk, 0);
      }
    }).catch(() => {});
  };

  V2.openPwaGateModal = function openPwaGateModal(reasonText) {
    const plat = V2.getInstallPlatform();
    const isPreviewPage = V2.state.page === 'post' || (V2.state.page === 'rooms' && Boolean(_currentOpts?.roomId));
    const defaultReason = plat.isMobileBrowser
      ? 'On mobile, BlocTag runs as an installed Home Screen app to deliver a full-screen native experience and protect your local encrypted wallet storage.'
      : 'You are viewing a shared preview in Guest mode. Install the BlocTag app to browse Space, follow creators, send tips, join Rooms, and manage your BCT wallet.';

    const gateTitle = plat.isIosAltBrowser
      ? 'Open in Safari to Install BlocTag'
      : plat.isAndroidInApp
        ? 'Open in Chrome to Install BlocTag'
        : 'Install BlocTag to Continue';

    let gateCtaHtml = `
      <button type="button" class="v2-btn v2-btn-primary block" id="v2-gate-install-btn">
        <span class="material-symbols-outlined">install_mobile</span>
        <span>${plat.isIosSafari ? 'Install BlocTag for iPhone' : 'Install BlocTag App'}</span>
      </button>
    `;
    if (plat.isIosAltBrowser) {
      gateCtaHtml = `
        <div class="v2-pwa-safari-note">
          <span class="material-symbols-outlined">info</span>
          <span>iOS requires <strong>Safari</strong> to add apps to your Home Screen. Tap below to copy the link and paste it in Safari.</span>
        </div>
        <button type="button" class="v2-btn v2-btn-primary block" id="v2-gate-copy-safari-btn">
          <span class="material-symbols-outlined">content_copy</span>
          <span data-cta-label>Copy Link for Safari</span>
        </button>
      `;
    } else if (plat.isAndroidInApp) {
      gateCtaHtml = `
        <div class="v2-pwa-safari-note">
          <span class="material-symbols-outlined">info</span>
          <span>In-app browsers block Home Screen installation. Tap below to copy the link and open it in <strong>Chrome</strong>.</span>
        </div>
        <button type="button" class="v2-btn v2-btn-primary block" id="v2-gate-copy-chrome-btn">
          <span class="material-symbols-outlined">content_copy</span>
          <span data-cta-label>Copy Link for Chrome</span>
        </button>
      `;
    }

    V2.openModal('Install BlocTag App', `
      <div class="v2-pwa-gate">
        <div class="v2-pwa-gate-top">
          <img src="/icons/icon-192.png" width="58" height="58" alt="" class="v2-pwa-gate-logo">
          <span class="v2-pwa-hero-badge"><span class="material-symbols-outlined" style="font-size:14px;">verified</span><span>UI v2 · Official App</span></span>
          <h3 class="v2-pwa-gate-title">${gateTitle}</h3>
          <p class="v2-page-sub" style="margin:0;max-width:360px;">
            ${V2.esc(reasonText || defaultReason)}
          </p>
        </div>

        <div class="v2-pwa-benefits">
          <div class="v2-pwa-benefit-row">
            <span class="material-symbols-outlined">fullscreen</span>
            <div><strong>Full-screen native feel</strong><span>Zero browser bars, smooth Space Reels, and instant launch</span></div>
          </div>
          <div class="v2-pwa-benefit-row">
            <span class="material-symbols-outlined">shield_lock</span>
            <div><strong>Protected local vault</strong><span>Persistent AES-256-GCM key storage isolated from web tabs</span></div>
          </div>
        </div>

        ${gateCtaHtml}

        <button type="button" class="v2-btn v2-btn-ghost sm" id="v2-gate-dismiss-btn">${isPreviewPage ? 'Continue Viewing Preview' : (plat.isMobileBrowser ? 'Back to Install Screen' : 'Continue')}</button>
      </div>
    `);

    const instBtn = document.getElementById('v2-gate-install-btn');
    if (instBtn) {
      instBtn.addEventListener('click', () => {
        void V2.triggerPwaInstall();
      });
    }
    const copySafariBtn = document.getElementById('v2-gate-copy-safari-btn');
    if (copySafariBtn) {
      copySafariBtn.addEventListener('click', () => {
        void _copyAppUrlForBrowser(copySafariBtn, 'Copied — Paste in Safari', 'Link copied — paste in Safari');
      });
    }
    const copyChromeBtn = document.getElementById('v2-gate-copy-chrome-btn');
    if (copyChromeBtn) {
      copyChromeBtn.addEventListener('click', () => {
        void _copyAppUrlForBrowser(copyChromeBtn, 'Copied — Paste in Chrome', 'Link copied — open Chrome and paste');
      });
    }
    const disBtn = document.getElementById('v2-gate-dismiss-btn');
    if (disBtn) disBtn.addEventListener('click', V2.closeModal);
  };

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
    post: 'Post',
    rooms: 'Rooms',
    profile: 'Profile',
    bns: 'BNS Domains',
    explorer: 'Explorer',
    nodes: 'Nodes & Staking',
    bridge: 'Bridge',
    'system-wallets': 'System Wallets',
    'api-docs': 'API & Dev',
    'site-security': 'Site Security',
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

  let modalOpener;
  let _modalOnClose = null;
  let _modalSeq = 0;
  let _pinFailCount = 0;
  let _pinLockUntil = 0;
  const _modalStash = [];
  V2.getModalSeq = () => _modalSeq;
  V2.isModalActive = (seq) => seq === _modalSeq && !backdrop().hidden;

  V2.openModal = function openModal(title, html, opts) {
    const preserve = Boolean(opts && typeof opts === 'object' && opts.preservePrevious && !backdrop().hidden);
    if (preserve) {
      const bodyEl = modalBody();
      const frag = document.createDocumentFragment();
      while (bodyEl.firstChild) frag.appendChild(bodyEl.firstChild);
      _modalStash.push({
        title: modalTitle().textContent,
        fragment: frag,
        onClose: _modalOnClose,
        seq: _modalSeq,
        pendingResolver: _pendingResolver,
        scrollTop: backdrop().querySelector('.v2-modal')?.scrollTop || 0
      });
      _modalOnClose = null;
      _pendingResolver = null;
    } else {
      while (_modalStash.length) {
        const stashed = _modalStash.pop();
        if (stashed.pendingResolver) {
          try { stashed.pendingResolver(null); } catch (_e) {}
        }
        if (stashed.onClose) {
          try { stashed.onClose(); } catch (_e) {}
        }
      }
      if (_pendingResolver) {
        const stale = _pendingResolver;
        _pendingResolver = null;
        try { stale(null); } catch (_e) {}
      }
      if (_modalOnClose) {
        const prevClose = _modalOnClose;
        _modalOnClose = null;
        try { prevClose(); } catch (_e) {}
      }
    }
    _modalSeq += 1;
    if (backdrop().hidden) modalOpener = document.activeElement;
    modalTitle().textContent = title;
    modalBody().innerHTML = html;
    _modalOnClose = typeof opts === 'function' ? opts : (opts && typeof opts.onClose === 'function' ? opts.onClose : null);
    backdrop().hidden = false;
    _lockBgScroll();
    backdrop().querySelector('.v2-modal').scrollTop = 0;
    document.getElementById('v2-modal-close')?.focus({ preventScroll: true });
    return _modalSeq;
  };

  V2.review = (title, fields, action = 'Confirm & Sign') => new Promise(resolve => {
    V2.openModal(title, '<div class="v2-stack">' + fields.map(([label, value]) =>
      '<div class="v2-list-item wrap"><span class="v2-page-sub">' + V2.esc(label) +
      '</span><strong style="overflow-wrap:anywhere">' + V2.esc(String(value)) + '</strong></div>').join('') +
      '<div class="v2-grid-2"><button type="button" class="v2-btn v2-btn-secondary" id="review-cancel">Cancel</button>' +
      '<button type="button" class="v2-btn v2-btn-primary" id="review-sign">' + V2.esc(action) + '</button></div></div>');
    _pendingResolver = resolve;
    document.getElementById('review-cancel').addEventListener('click', V2.closeModal);
    document.getElementById('review-sign').addEventListener('click', () => {
      _pendingResolver = null;
      V2.closeModal();
      resolve(true);
    });
  });

  V2.closeModal = function closeModal() {
    if (document.activeElement && typeof document.activeElement.blur === 'function') {
      try { document.activeElement.blur(); } catch (_e) {}
    }
    if (_modalOnClose) {
      const fn = _modalOnClose;
      _modalOnClose = null;
      try { fn(); } catch (_e) {}
    }
    const r = _pendingResolver;
    _pendingResolver = null;
    if (_modalStash.length > 0) {
      const prev = _modalStash.pop();
      modalTitle().textContent = prev.title;
      modalBody().replaceChildren(prev.fragment);
      _modalOnClose = prev.onClose;
      _modalSeq = prev.seq;
      _pendingResolver = prev.pendingResolver;
      backdrop().hidden = false;
      _lockBgScroll();
      const modalEl = backdrop().querySelector('.v2-modal');
      if (modalEl) modalEl.scrollTop = prev.scrollTop || 0;
      document.getElementById('v2-modal-close')?.focus({ preventScroll: true });
      if (r) r(null);
      return;
    }
    backdrop().hidden = true;
    modalBody().innerHTML = '';
    _unlockBgScroll();
    if (modalOpener?.isConnected) modalOpener.focus({ preventScroll: true });
    modalOpener = null;
    if (r) r(null);
  };

  /* ── PIN Vault Unlock Modal (PBKDF2-600k + AES-256-GCM) ── */
  V2.promptVaultPinUnlock = function promptVaultPinUnlock(w) {
    return new Promise((resolve) => {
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
      `, { preservePrevious: true });
      _pendingResolver = resolve;
      const form = document.getElementById('v2-pin-unlock-form');
      const inp = document.getElementById('v2-pin-input');
      const errEl = document.getElementById('v2-pin-err');
      const btn = document.getElementById('v2-pin-submit');
      if (inp) setTimeout(() => inp.focus(), 60);
      if (form) {
        form.addEventListener('submit', async (ev) => {
          ev.preventDefault();
          const nowMs = Date.now();
          if (_pinLockUntil > nowMs) {
            const waitSec = Math.ceil((_pinLockUntil - nowMs) / 1000);
            errEl.textContent = `Too many failed attempts. Wait ${waitSec}s before retrying.`;
            errEl.hidden = false;
            return;
          }
          const rawPin = inp.value;
          if (!rawPin) return;
          errEl.hidden = true;
          btn.disabled = true;
          btn.textContent = 'Decrypting…';
          try {
            let secrets;
            let usedPin = rawPin;
            try {
              secrets = await V2.decryptSecretsWithPin(w.vaultBundle, rawPin);
            } catch (firstErr) {
              const trimmed = rawPin.trim();
              if (trimmed && trimmed !== rawPin) {
                secrets = await V2.decryptSecretsWithPin(w.vaultBundle, trimmed);
                usedPin = trimmed;
              } else {
                throw firstErr;
              }
            }
            _pinFailCount = 0;
            _pinLockUntil = 0;
            // Silent upgrade of legacy 100k-iteration PBKDF2 vaults to 600k iterations
            if (Number(w.vaultBundle?.iterations || 0) < 600000 && usedPin.length >= 8 && w === V2.state.wallet) {
              Promise.resolve().then(() => V2.changeProtection(w, usedPin, usedPin)).catch(() => {});
            }
            const done = _pendingResolver;
            _pendingResolver = null;
            V2.closeModal();
            if (done) done(secrets);
          } catch (_e) {
            _pinFailCount += 1;
            if (_pinFailCount >= 3) {
              const backoffMs = Math.min(30000, 1000 * (2 ** (_pinFailCount - 3)));
              _pinLockUntil = Date.now() + backoffMs;
            }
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
      `, { preservePrevious: true });
      _pendingResolver = resolve;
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
    if ((document.getElementById('v2-mobile-notif-btn')?.dataset.owner || '') !== (w?.address || '')) void refreshMentions();
    const title = document.getElementById('v2-sidebar-wallet-title');
    const sub = document.getElementById('v2-sidebar-wallet-sub');
    const sideAv = document.getElementById('v2-sidebar-wallet-av');
    const mobAv = document.getElementById('v2-mobile-avatar-btn');

    if (w) {
      if (title) title.textContent = w.primary_bns || w.label || 'Active Wallet';
      if (sub) sub.textContent = V2.state.balance == null ? V2.shortAddr(w.address, 8, 6) :
        V2.state.hideBalance ? V2.balanceText() : V2.compactBalance(V2.state.balanceUnits, V2.state.balance);
      const avHtml = V2.safeAvatarUrl(w.avatar_url)
        ? `<img src="${V2.esc(V2.safeAvatarUrl(w.avatar_url))}" alt="">`
        : `<span style="font-weight:700;font-size:12px;">${V2.esc((w.primary_bns || w.address.slice(3)).slice(0, 2).toUpperCase())}</span>`;
      if (sideAv) {
        sideAv.style.background = V2.safeColor(w.avatar_bg);
        sideAv.innerHTML = avHtml;
      }
      if (mobAv) {
        mobAv.style.background = V2.safeColor(w.avatar_bg);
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
        mobAv.innerHTML = '<span class="material-symbols-outlined" style="font-size:18px;">person</span>';
      }
    }
  };

  /* ── Receive Modal (QR Code + Optional Request Amount) ── */
  V2.matchesMention = function matchesMention(text, names) {
    const handles = new Set(names.filter(Boolean).map(n => String(n).replace(/^@/,'').toLowerCase()));
    return Array.from(String(text || '').matchAll(/(?:^|[^\p{L}\p{N}_.@-])@([\p{L}\p{N}_-]+(?:\.[\p{L}\p{N}_-]+)*)/gu))
      .some(m => handles.has(m[1].toLowerCase()));
  };

  async function recentMentions(w) {
    const [feed, lookup] = await Promise.all([
      V2.apiGet('/api/v1/space/feed?feed_type=latest&limit=50',{ttl:15000}),
      V2.apiGet('/api/v1/bns/lookup/' + encodeURIComponent(w.address),{ttl:120000}).catch(() => null)
    ]);
    const names = [w.address,w.primary_bns,...(lookup?.data?.owned_names || [])];
    return V2.unwrapList(feed,'posts').filter(p => (p.id || p.post_id) &&
      p.author !== w.address && V2.matchesMention(p.content || p.text,names)).map(p => ({
        id:'Space.mention.' + (p.id || p.post_id), group:'Space', time:Number(p.timestamp || p.created_at || 0),
        text:'Mention · ' + String(p.content || p.text).slice(0,120),
        go:() => V2.openPostModal(p.id || p.post_id)
      }));
  }

  async function refreshMentions() {
    const w = V2.state.wallet;
    const button = document.getElementById('v2-mobile-notif-btn');
    if (!button) return;
    if (button.dataset.owner !== w?.address) {
      button.dataset.owner = w?.address || '';
      button.removeAttribute('data-unread');
      button.setAttribute('aria-label','Notifications');
    }
    if (!w || document.hidden || global.navigator?.onLine === false || V2.getApiBase()) return;
    try {
      const mentions = await recentMentions(w);
      if (w !== V2.state.wallet || V2.getApiBase()) return;
      const flags = JSON.parse(localStorage.getItem('v2.alerts.' + w.address) || '{}');
      const count = mentions.filter(m => !flags[m.id]).length;
      if (count) button.dataset.unread = String(count);
      else button.removeAttribute('data-unread');
      button.setAttribute('aria-label',count ? count + ' unread mentions' : 'Notifications');
    } catch (_) { /* Keep the last count until the next successful refresh. */ }
  }

  V2.openAlerts = async function openAlerts() {
    const w = V2.state.wallet;
    if (!w) return V2.toast('Connect a wallet first.',true);
    V2.openModal('Notifications', `<div class="v2-stack" id="alerts">
      <div class="v2-row wrap">
        <select class="v2-input" aria-label="Category"><option>All</option><option>Wallet</option><option>Space</option><option>Rooms</option><option>BNS</option><option>Bridge</option></select>
        <button class="v2-btn v2-btn-secondary xs" data-read>Mark all read</button>
        <button class="v2-btn v2-btn-ghost xs" data-clear>Clear list</button>
      </div>
      <small role="status">Loading recent activity…</small><section class="v2-stack"></section></div>`);
    const host = document.getElementById('alerts');
    const key = 'v2.alerts.' + w.address;
    let flags = {};
    try { flags = JSON.parse(localStorage.getItem(key) || '{}') || {}; } catch (_) {}
    const rows = [];
    const select = host.querySelector('select');
    const status = host.querySelector('small');
    const list = host.querySelector('section');
    const activity = async (path, field, project) => {
      const res = await V2.apiGet('/api/v1/' + path,{ttl:10000});
      for (const item of V2.unwrapList(res, field)) {
        const row = project(item);
        if (row.id) rows.push({...row, id:row.group + '.' + row.id, time:Number(item.timestamp || item.updated_at || item.created_at || 0)});
      }
    };
    const results = await Promise.allSettled([
      recentMentions(w).then(items => rows.push(...items)),
      activity('rooms/notifications/' + w.address,'notifications', n => ({group:'Rooms',id:n.id || [n.room_id,n.topic_id,n.timestamp].join('.'),
        text:n.message || n.body || n.title || n.type, go:() => V2.navigate('rooms',{roomId:n.room_id,topicId:n.topic_id})})),
      activity('transactions/' + w.address + '?limit=60','transactions', t => {
        const a = V2.activity(t,w.address);
        const hash = t.tx_hash || t.hash;
        return {group:/space|photo|follow|like|comment/.test(t.tx_type) ? 'Space' : 'Wallet',id:hash && hash + '.' + t.status,
          text:a.label + ' · ' + (Number.isFinite(a.value) ? V2.fmtBct(a.value) : '—') + ' · ' + t.status, go:() => V2.openTxModal(hash)};
      }),
      activity('bns/my-offers/' + w.address,'received_offers', o => ({group:'BNS',id:o.offer_id && o.offer_id + '.' + o.status,
        text:o.name + ' · ' + o.status, go:() => V2.navigate('bns',{mine:true})})),
      activity('bridge/history/' + w.address,'orders', o => ({group:'Bridge',id:o.bridge_id + '.' + o.status,
        text:o.direction + ' · ' + o.status, go:() => V2.navigate('bridge')}))
    ]);
    if (!host.isConnected || w !== V2.state.wallet) return;
    rows.sort((a,b) => b.time - a.time);
    const paint = () => {
      list.replaceChildren();
      const shown = rows.filter(r => flags[r.id] !== 'hidden' && (select.value === 'All' || r.group === select.value));
      status.textContent = shown.filter(r => !flags[r.id]).length + ' unread' +
        (results.some(r => r.status === 'rejected') ? ' · Some sources unavailable' : '');
      if (!shown.length) list.textContent = 'No recent alerts.';
      for (const item of shown) {
        const row = document.createElement('div');
        row.className = 'v2-row between';
        row.innerHTML = '<button type="button" class="v2-list-item clickable" style="flex:1;text-align:left;overflow-wrap:anywhere"></button>' +
          '<button type="button" class="v2-icon-btn" aria-label="Dismiss">×</button>';
        row.firstChild.textContent = (flags[item.id] ? '' : '● ') + item.group + ' · ' + item.text + (item.time ? ' · ' + V2.timeAgo(item.time) : '');
        row.firstChild.addEventListener('click', () => { flags[item.id] = 'read'; save(); V2.closeModal(); item.go(); });
        row.lastChild.addEventListener('click', () => { flags[item.id] = 'hidden'; save(); });
        list.append(row);
      }
    };
    const save = () => {
      try { localStorage.setItem(key,JSON.stringify(Object.fromEntries(Object.entries(flags).slice(-400)))); } catch (_) {}
      paint();
      void refreshMentions();
    };
    select.addEventListener('change',paint);
    host.querySelector('[data-read]').addEventListener('click', () => { rows.forEach(r => flags[r.id] ||= 'read'); save(); });
    host.querySelector('[data-clear]').addEventListener('click', () => { rows.forEach(r => flags[r.id] = 'hidden'); save(); });
    paint();
  };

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
    const radar = document.createElement('small');
    radar.setAttribute('role','status');
    amtInp.after(radar);
    const opened = Date.now() / 1000 - 30;
    const watch = async () => {
      if (!radar.isConnected || w !== V2.state.wallet) return;
      try {
        const res = await V2.apiGet('/api/v1/transactions/' + w.address + '?limit=30', {force:true,ttl:0});
        const reqAmt = Number(amtInp.value);
        const tx = V2.unwrapList(res,'transactions').find(t => Number(t.timestamp || 0) >= opened && t.tx_type === 'transfer' &&
          V2.normalizeAddr(t.receiver || t.recipient) === w.address && (!reqAmt || Math.abs(V2.activity(t,w.address).value - reqAmt) < 1e-8));
        radar.textContent = tx ? (tx.status === 'confirmed' ? 'Incoming transfer confirmed · ' : 'Awaiting confirmation · ') +
          V2.fmtBct(V2.activity(tx,w.address).value) + ' · ' + V2.shortAddr(tx.sender) : 'Watching for new incoming transfers…';
        if (tx?.status === 'confirmed') { void V2.refreshBalance(true); return; }
      } catch (_) { radar.textContent = 'Payment status unavailable.'; }
      if (radar.isConnected) setTimeout(watch, 12000);
    };
    void watch();
    const qrImg = document.getElementById('v2-recv-qr-img');
    if (amtInp && qrImg) {
      let qrDebounce = 0;
      amtInp.addEventListener('input', () => {
        clearTimeout(qrDebounce);
        qrDebounce = setTimeout(() => {
          if (!qrImg.isConnected) return;
          const val = Number(amtInp.value);
          const payload = (Number.isFinite(val) && val > 0) ? `locktrace:${w.address}?amount=${val}` : w.address;
          qrImg.src = buildQrUrl(payload);
        }, 250);
      });
    }
    const shareBtn = document.getElementById('v2-recv-share-btn');
    if (shareBtn) {
      shareBtn.addEventListener('click', async () => {
        const amount = Number(amtInp.value);
        const text = Number.isFinite(amount) && amount > 0 ? 'locktrace:' + w.address + '?amount=' + amount : w.address;
        if (navigator.share) {
          try { await navigator.share({ title: 'BlocTag payment request', text }); return; }
          catch (err) { if (err.name === 'AbortError') return; }
        }
        V2.copyText(text, 'Payment request copied');
      });
    }
  };

  /* ── Shared Transaction Detail & SPV Merkle Proof Modal ── */
  V2.openTxModal = async function openTxModal(txHash) {
    if (!txHash) return;
    const seq = V2.openModal('Transaction Details', V2.skeletonRows(3));
    try {
      const r = await V2.apiGet('/api/v1/explorer/tx/' + encodeURIComponent(txHash));
      if (!V2.isModalActive(seq)) return;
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
            out.innerHTML = `<div class="v2-list-item"><span style="font-size:12px;">Merkle Proof</span><span class="v2-chip ${md.verified ? 'ok' : 'err'}">${md.verified ? 'VERIFIED (Block #' + V2.esc(String(md.block_index ?? '')) + ')' : 'INVALID'}</span></div>`;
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

    V2.openModal('Account Center', `
      <div class="v2-stack">
        ${activeAddr ? `<section class="v2-card v2-stack">
          <strong>Active account · ${V2.isVaultUnlockedInMemory(activeAddr) ? 'Unlocked in memory' : 'No key in memory'}</strong>
          <button type="button" class="v2-btn v2-btn-soft sm" data-copy="${V2.esc(activeAddr)}">Copy ${V2.esc(V2.shortAddr(activeAddr))}</button>
          <div class="v2-grid-2">
            <button type="button" class="v2-btn v2-btn-secondary sm" data-nav="wallet">Balance & history</button>
            <button type="button" class="v2-btn v2-btn-secondary sm" data-nav="profile">Profile</button>
            <button type="button" class="v2-btn v2-btn-secondary sm" data-nav="settings">Vault & settings</button>
            <button type="button" class="v2-btn v2-btn-secondary sm" data-nav="bns">BNS names</button>
          </div></section>` : ''}
        <strong>Saved on this device (${wallets.length})</strong>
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
      ${!V2.isStandalonePwa() ? `
        <div style="margin-top:12px;">
          <button type="button" class="v2-btn v2-btn-primary sm block" data-action="install-pwa">
            <span class="material-symbols-outlined">install_mobile</span>
            <span>Install BlocTag App</span>
          </button>
        </div>
      ` : ''}
    `);
  };

  /* ── Share Link Helper (Native Mobile Share + Clipboard Fallback) ── */
  V2.shareLink = async function shareLink(title, text, hashPath) {
    const cleanHash = String(hashPath || '').replace(/^#/, '');
    const url = global.location.origin + '/uiv2/#' + cleanHash;
    if (navigator.share) {
      try {
        await navigator.share({ title: title || 'BlocTag', text: text || '', url });
        return;
      } catch (err) {
        if (err && err.name === 'AbortError') return;
      }
    }
    V2.copyText(url, 'Share link copied!');
  };

  /* ── Tip Creator Modal (Non-Custodial Signed BCT Transfer) ── */
  V2.openTipModal = function openTipModal(targetAddr, recipientLabel) {
    if (V2.isGuestSharedLocked()) { V2.openPwaGateModal('Install the BlocTag app to tip creators with BCT.'); return; }
    const w = V2.state.wallet;
    if (!w) { V2.toast('Connect a wallet to send a tip.', true); return; }
    const dest = V2.normalizeAddr(targetAddr);
    if (!dest) { V2.toast('Invalid creator address.', true); return; }
    if (dest.toLowerCase() === w.address.toLowerCase()) {
      V2.toast('You cannot tip your own wallet.', true);
      return;
    }
    const label = recipientLabel || V2.shortAddr(dest, 10, 8);
    V2.openModal('Tip Creator', `
      <form class="v2-stack" id="v2-tip-form">
        <div class="v2-list-item">
          <div style="min-width:0;">
            <div style="font-size:11.5px;color:var(--v2-text-muted);">Recipient</div>
            <div class="v2-truncate" style="font-weight:600;font-size:14px;">${V2.esc(label)}</div>
            <div class="mono v2-truncate" style="font-size:11px;color:var(--v2-text-muted);">${V2.esc(V2.shortAddr(dest, 10, 8))}</div>
          </div>
          <span class="v2-chip ok">Direct BCT</span>
        </div>

        <div class="v2-field">
          <div class="v2-row between">
            <label class="v2-label" for="v2-tip-amt">Tip Amount (BCT · Min 3)</label>
            <span class="mono" style="font-size:11.5px;color:var(--v2-text-muted);">Bal: ${V2.balanceDisplay()}</span>
          </div>
          <input class="v2-input lg mono" id="v2-tip-amt" type="number" step="0.00000001" max="10000000" min="3" value="5" required>
          <div class="v2-row wrap" style="gap:6px;margin-top:4px;">
            <button type="button" class="v2-btn v2-btn-secondary xs" data-tip-preset="3">3 BCT</button>
            <button type="button" class="v2-btn v2-btn-secondary xs" data-tip-preset="5">5 BCT</button>
            <button type="button" class="v2-btn v2-btn-secondary xs" data-tip-preset="10">10 BCT</button>
            <button type="button" class="v2-btn v2-btn-secondary xs" data-tip-preset="25">25 BCT</button>
          </div>
        </div>

        <div class="v2-list-item">
          <span style="font-size:12px;color:var(--v2-text-secondary);">Network Fee (1%)</span>
          <span class="mono" id="v2-tip-fee" style="font-size:12px;font-weight:600;color:var(--v2-primary);">0.05 BCT</span>
        </div>

        <button type="submit" class="v2-btn v2-btn-primary block" id="v2-tip-submit">
          <span class="material-symbols-outlined">payments</span>
          <span>Sign &amp; Send Tip</span>
        </button>
      </form>
    `);

    const form = document.getElementById('v2-tip-form');
    const amtInp = document.getElementById('v2-tip-amt');
    const feeEl = document.getElementById('v2-tip-fee');
    const updateFee = () => {
      const a = Number(amtInp.value || 0);
      const quote = V2.transferQuote(a, dest);
      feeEl.textContent = a > 0 ? V2.fmtBct(quote.fee) + ' · Total debit ' + V2.fmtBct(quote.total) : '—';
    };
    updateFee();
    amtInp.addEventListener('input', updateFee);
    form.querySelectorAll('[data-tip-preset]').forEach((b) => {
      b.addEventListener('click', () => {
        amtInp.value = b.getAttribute('data-tip-preset');
        updateFee();
      });
    });
    form.addEventListener('submit', async (ev) => {
      ev.preventDefault();
      const amount = Number(amtInp.value);
      if (!Number.isFinite(amount) || amount < 3) { V2.toast('Minimum tip is 3.0 BCT.', true); return; }
      const btn = document.getElementById('v2-tip-submit');
      btn.disabled = true;
      try {
        const amtStr = Number(amount).toFixed(8).replace(/\.?0+$/, '') || '0';
        const txNet = String(V2.state.health?.network || 'mainnet').toLowerCase();
        const auth = await V2.signAction(`TX:${txNet}:${w.address}:${dest}:${amtStr}`, true);
        const res = await V2.apiPost('/api/v1/transaction', {
          sender: w.address,
          receiver: dest,
          amount: Number(amtStr),
          ...auth
        });
        if (res.success === false) throw new Error(res.message || 'Tip failed');
        V2.closeModal();
        V2.toast(`Tipped ${amtStr} BCT to ${label}!`);
        V2.refreshBalance(true);
      } catch (err) {
        V2.toast(err.message || 'Tip failed', true);
      } finally {
        btn.disabled = false;
      }
    });
  };

  /* ── Content / Room 2-Step Ownership & Royalty Transfer Modal ── */
  V2.openContentTransferModal = function openContentTransferModal(assetType, assetId, assetTitle, metaText) {
    const w = V2.state.wallet;
    if (!w) { V2.toast('Connect a wallet first.', true); return; }
    const isRoom = assetType === 'room';
    const title = isRoom ? 'Transfer Room Ownership' : 'Transfer Post Royalty Rights';
    const feeDesc = isRoom
      ? 'Transfers room ownership & future creator royalties (0.50 BCT fee). Recipient must approve in Profile → Handles.'
      : 'Transfers future like/comment royalty earnings for this post (0.50 BCT fee · max 3/year). Recipient must approve in Profile → Handles.';

    V2.openModal(title, `
      <form class="v2-stack" id="v2-ctransfer-form">
        <div class="v2-card compact v2-stack" style="gap:4px;">
          <div style="font-weight:600;font-size:13.5px;">${V2.esc(assetTitle || assetId)}</div>
          ${metaText ? `<div style="font-size:11.5px;color:var(--v2-primary);">${V2.esc(metaText)}</div>` : ''}
          <div style="font-size:12px;color:var(--v2-text-muted);">${V2.esc(feeDesc)}</div>
        </div>
        <div class="v2-field">
          <label class="v2-label" for="v2-ct-to">New Owner (BCT Address or name.bct)</label>
          <input class="v2-input mono" id="v2-ct-to" type="text" placeholder="BCT... or alice.bct" required autocomplete="off">
        </div>
        <button type="submit" class="v2-btn v2-btn-primary block" id="v2-ct-submit">
          <span class="material-symbols-outlined">swap_horiz</span>
          <span>Sign &amp; Propose Transfer (0.50 BCT)</span>
        </button>
      </form>
    `);

    const form = document.getElementById('v2-ctransfer-form');
    if (form) {
      form.addEventListener('submit', async (ev) => {
        ev.preventDefault();
        const toAddr = document.getElementById('v2-ct-to').value.trim();
        if (!toAddr) return;
        const btn = document.getElementById('v2-ct-submit');
        btn.disabled = true;
        try {
          const idClean = String(assetId).trim();
          const canonical = isRoom
            ? `ROOM_TRANSFER:${w.address}:${idClean.toUpperCase()}:${toAddr}`
            : `POST_ROYALTY_TRANSFER:${w.address}:${idClean}:${toAddr}`;
          const endpoint = isRoom
            ? `/api/v1/rooms/${encodeURIComponent(idClean)}/transfer`
            : `/api/v1/space/post/${encodeURIComponent(idClean)}/royalty/transfer`;
          const auth = await V2.signAction(canonical, true);
          const res = await V2.apiPost(endpoint, { from_address: w.address, to_address: toAddr, ...auth });
          if (res.success === false) throw new Error(res.message || 'Transfer proposal failed');
          V2.closeModal();
          V2.toast('Transfer proposed! Recipient can accept in Profile → Handles.');
          V2.refreshBalance(true);
        } catch (err) {
          V2.toast(err.message || 'Transfer proposal failed', true);
        } finally {
          btn.disabled = false;
        }
      });
    }
  };

  /* ── Shared BNS Offer Modal (Callable from Profile, BNS, or Anywhere) ── */
  V2.openBnsOfferModal = function openBnsOfferModal(name, opts = {}) {
    if (V2.isGuestSharedLocked && V2.isGuestSharedLocked()) {
      V2.openPwaGateModal('Install the BlocTag app to make offers on .bct handles.');
      return;
    }
    const w = V2.state.wallet;
    if (!w) { V2.toast('Connect a wallet to make an offer.', true); return; }
    const clean = String(name || '').trim().toLowerCase().replace(/^@/, '');
    if (!clean) return;
    const full = clean.endsWith('.bct') ? clean : (clean + '.bct');

    V2.openModal('Make Offer — ' + full, `
      <form class="v2-stack" id="v2-global-bns-offer-form">
        <p class="v2-page-sub" style="margin:0;">Your bid is locked in non-custodial escrow (+0.05 BCT fee) and can be cancelled anytime if not accepted.</p>
        <div class="v2-list-item">
          <span style="font-size:12px;color:var(--v2-text-muted);">Available Balance</span>
          <span class="mono" style="font-weight:700;color:var(--v2-primary);">${V2.balanceDisplay()}</span>
        </div>
        <div class="v2-field">
          <label class="v2-label" for="v2-global-offer-amt">Offer Amount (BCT · Min 0.10)</label>
          <input class="v2-input lg mono" id="v2-global-offer-amt" type="number" step="any" min="0.1" placeholder="10.0" required>
        </div>
        <label>Offer validity<select class="v2-input" id="offer-ttl"><option value="86400">24 hours</option><option value="604800" selected>7 days</option><option value="2592000">30 days</option></select></label>
        <button type="submit" class="v2-btn v2-btn-primary block" id="v2-global-offer-submit">
          <span class="material-symbols-outlined">gavel</span>
          <span>Sign &amp; Submit Offer</span>
        </button>
      </form>
    `);

    const f = document.getElementById('v2-global-bns-offer-form');
    if (f) {
      f.addEventListener('submit', async (ev) => {
        ev.preventDefault();
        const amt = Number(document.getElementById('v2-global-offer-amt').value);
        if (!Number.isFinite(amt) || amt < 0.1) { V2.toast('Minimum offer is 0.10 BCT.', true); return; }
        const rounded = Math.round(amt * 10000) / 10000;
        if (V2.state.balance != null && Number(V2.state.balance) < (rounded + 0.05)) {
          V2.toast(`Insufficient balance. Need ${(rounded + 0.05).toFixed(2)} BCT (incl. 0.05 BCT fee).`, true);
          return;
        }
        const btn = document.getElementById('v2-global-offer-submit');
        btn.disabled = true;
        try {
          const ttl_seconds = Number(document.getElementById("offer-ttl").value);
        const auth = await V2.signAction(`BNS_OFFER:${full}:${w.address}:${rounded}:${ttl_seconds}`, true);
          const r = await V2.apiPost('/api/v1/bns/offer', { name: full, bidder: w.address, amount: rounded, ttl_seconds, ...auth });
          if (r.success === false) throw new Error(r.message || 'Offer failed');
          V2.toast('Escrowed offer submitted for ' + full + '!');
          V2.closeModal();
          V2.refreshBalance(true);
          if (opts && typeof opts.onSuccess === 'function') opts.onSuccess();
        } catch (err) {
          V2.toast(err.message || 'Offer failed', true);
        } finally {
          btn.disabled = false;
        }
      });
    }
  };

  /* ── Open Dedicated Post View Page ── */
  V2.openPostModal = function openPostModal(postId) {
    if (!postId) return;
    V2.closeModal();
    V2.navigate('post', { postId: String(postId) });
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

  const navChoices = {home:['Home','home'],profile:['Profile','person'],bns:['BNS','badge'],bridge:['Bridge','swap_horiz'],
    nodes:['Nodes','hub'],explorer:['Explorer','search'],settings:['Settings','settings']};
  let idleTimer, lockMinutes = 0;
  V2.resetIdleTimer = () => {
    clearTimeout(idleTimer);
    if (lockMinutes > 0) idleTimer = setTimeout(() => {
      if (V2.state.wallet && V2.isVaultUnlockedInMemory(V2.state.wallet.address)) V2.lockSessionVault();
    }, lockMinutes * 60000);
  };
  V2.applyNav = (change = {}) => {
    let prefs = {};
    try { prefs = JSON.parse(localStorage.getItem('v2.nav') || '{}'); } catch (_) {}
    prefs = {...prefs,...change};
    lockMinutes = Number(prefs.lock || 0);
    const id = (!V2.isMobileBrowser() && Object.hasOwn(navChoices,prefs.shortcut)) ? prefs.shortcut : 'home';
    const button = document.querySelector('.v2-bottom-btn:last-child');
    if (button) {
      const [label,icon] = navChoices[id];
      button.dataset.nav = id;
      button.lastElementChild.textContent = label;
      button.querySelector('.material-symbols-outlined').textContent = icon;
      button.setAttribute('aria-label',label);
      button.classList.toggle('active', V2.state.page === id);
      if (V2.state.page === id) button.setAttribute('aria-current', 'page');
      else button.removeAttribute('aria-current');
    }
    document.body.classList.toggle('v2-hide-mobile-back',!!prefs.noBack);
    document.querySelectorAll('.v2-bottom-btn').forEach(b => {
      if (!b.hasAttribute('aria-label')) b.setAttribute('aria-label',b.lastElementChild.textContent);
      b.lastElementChild.hidden = !!prefs.icons;
    });
    if (Object.keys(change).length) {
      try { localStorage.setItem('v2.nav',JSON.stringify(prefs)); } catch (_) { V2.toast('Unable to save navigation.',true); }
    }
    _syncBackButtons();
    return {...prefs,shortcut:id};
  };
  V2.navChoices = navChoices;

  function _syncBackButtons() {
    const hasBack = V2.state.navHistory.length > 0;
    const mBack = document.getElementById('v2-mobile-back-btn');
    const dWrap = document.getElementById('v2-desktop-back-wrap');
    if (mBack) mBack.hidden = !hasBack || document.body.classList.contains('v2-hide-mobile-back');
    // Pages listed in the desktop sidebar are top-level destinations: a "Back" link there only adds noise.
    const page = String(V2.state.page || '');
    const isTopLevel = Boolean(page) && [...document.querySelectorAll('.v2-sidebar [data-nav]')]
      .some((el) => el.getAttribute('data-nav') === page);
    const o = (typeof _currentOpts === 'object' && _currentOpts) || {};
    const isSubView = Boolean(o.address || o.postId || o.roomId || o.topicId || o.name || o.hash);
    if (dWrap) dWrap.hidden = !hasBack || (isTopLevel && !isSubView);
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
    const target = (typeof pageId === 'string' && Object.prototype.hasOwnProperty.call(V2.pages, pageId)) ? pageId : 'wallet';

    /* Guest Shared Post Gate: guests viewing a shared post must install the PWA to browse other pages */
    if (V2.isGuestSharedLocked() && !opts._allowGuestInitial) {
      const samePost = target === 'post' && opts && opts.postId && _currentOpts && opts.postId === _currentOpts.postId;
      const sameRoom = target === 'rooms' && opts && opts.roomId && _currentOpts && opts.roomId === _currentOpts.roomId;
      const allowSec = target === 'site-security';
      if (!samePost && !sameRoom && !allowSec) {
        V2.openPwaGateModal('Install the BlocTag app to explore other pages, profiles, and your BCT wallet.');
        return;
      }
    }

    /* Mobile Browser Mandatory PWA Wall: allow #home (Mandatory Install Screen), #site-security, and shared #post/<id> & #rooms/<id> previews */
    if (V2.isMobileBrowser() && !V2.isMobileBrowserAllowedRoute(target, opts)) {
      const existingView = document.getElementById('v2-view');
      const hasRendered = Boolean(existingView && !existingView.querySelector(':scope > .v2-empty'));
      if (!hasRendered || V2.state.page === 'home') {
        if (V2.state.page !== 'home' || !hasRendered) {
          await V2.navigate('home');
        } else if (global.location.hash !== '#home') {
          try { global.history.replaceState(null, '', '#home'); } catch (_e) {}
        }
        return;
      }
      let activeHash = '#' + (V2.state.page || 'home');
      if (V2.state.page === 'post' && _currentOpts && _currentOpts.postId) {
        activeHash = '#post/' + encodeURIComponent(_currentOpts.postId);
      } else if (V2.state.page === 'rooms' && _currentOpts && _currentOpts.roomId) {
        activeHash = '#rooms/' + encodeURIComponent(_currentOpts.roomId) + (_currentOpts.topicId ? '/' + encodeURIComponent(_currentOpts.topicId) : '');
      }
      if (global.location.hash !== activeHash) {
        try { global.history.replaceState(null, '', activeHash); } catch (_e) {}
      }
      V2.openPwaGateModal();
      return;
    }

    const prevPage = V2.state.page;
    const prevAddr = (_currentOpts && _currentOpts.address) || '';
    const nextAddr = (opts && opts.address) || '';
    const detailChanged = ['postId', 'roomId', 'topicId'].some(key =>
      (_currentOpts[key] || '') !== (opts[key] || ''));
    const isRootSwitch = ROOT_TABS.has(target) && !opts.prefillTo && !opts.roomId;

    if (!opts._isBack) {
      if (isRootSwitch) {
        V2.state.navHistory = [];
      } else if (prevPage && (prevPage !== target || prevAddr !== nextAddr || detailChanged)) {
        V2.state.navHistory.push({ page: prevPage, opts: { ..._currentOpts } });
        if (V2.state.navHistory.length > 30) V2.state.navHistory.shift();
      }
    }

    V2.state.page = target;
    const roomState = _currentOpts.roomState;
    _currentOpts = { ...opts };
    if (target === 'rooms') {
      _currentOpts.roomState = opts.roomState || (prevPage === 'rooms' && opts.roomId && roomState) ||
        { query: '', sort: 'active', liked: new Set() };
    }
    delete _currentOpts._isBack;
    _syncBackButtons();

    let desiredHash = '#' + target;
    if (target === 'post' && opts && opts.postId) desiredHash = '#post/' + encodeURIComponent(opts.postId);
    else if (target === 'profile' && opts && opts.address) desiredHash = '#profile/' + encodeURIComponent(opts.address);
    else if (target === 'rooms' && opts.roomId) {
      desiredHash = '#rooms/' + encodeURIComponent(opts.roomId) + (opts.topicId ? '/' + encodeURIComponent(opts.topicId) : '');
    }
    if (global.location.hash !== desiredHash) {
      try { global.history.replaceState(null, '', desiredHash); }
      catch (_e) { global.location.hash = desiredHash.slice(1); }
    }

    document.querySelectorAll('[data-nav]').forEach((el) => {
      if (el.classList.contains('v2-nav-btn') || el.classList.contains('v2-bottom-btn')) {
        const active = el.getAttribute('data-nav') === target;
        el.classList.toggle('active', active);
        if (active) el.setAttribute('aria-current', 'page');
        else el.removeAttribute('aria-current');
      }
    });

    const isMobileWallHome = V2.isMobileBrowser() && target === 'home' && !(opts && opts.preview);
    const isMobilePreviewDoc = V2.isMobileBrowser() && (
      MOBILE_BROWSER_PREVIEW_ROUTES.has(target)
      || (target === 'home' && Boolean(opts && opts.preview))
    );
    const isMobilePwaWall = isMobileWallHome || isMobilePreviewDoc;
    document.body.classList.toggle('v2-mobile-pwa-wall', isMobilePwaWall);

    document.title = isMobileWallHome
      ? 'Install BlocTag App | LockTrace'
      : ((PAGE_TITLES[target] || 'Wallet') + ' | BlocTag');

    const previous = document.getElementById('v2-view');
    if (!previous) return;
    V2.cleanupPage?.();
    V2.cleanupPage = null;
    // Keep late render callbacks isolated from the next route.
    const view = previous.cloneNode(false);
    previous.replaceWith(view);
    window.scrollTo({ top: 0, behavior: 'instant' });
    const mainEl = document.getElementById('v2-main');
    if (mainEl) mainEl.scrollTop = 0;
    try {
      if (isMobileWallHome) {
        await V2.renderMobilePwaWall(view);
      } else {
        await V2.pages[target](view, { ..._currentOpts });
        if (isMobilePreviewDoc && view.isConnected) {
          const backBar = document.createElement('div');
          backBar.className = 'v2-mpw-sec-backbar';
          const useHistoryBack = Boolean(target === 'site-security' && V2.state.guestSharedEntry && V2.state.navHistory.length);
          backBar.innerHTML = `
            <button type="button" class="v2-mpw-top-pill" ${useHistoryBack ? 'id="v2-mpw-sec-back-btn"' : 'data-nav="home"'}>
              <span class="material-symbols-outlined" aria-hidden="true">arrow_back</span>
              <span>${useHistoryBack ? 'Back to Preview' : 'Back to Install'}</span>
            </button>
            <button type="button" class="v2-mpw-top-pill is-install" data-action="install-pwa">
              <span class="material-symbols-outlined" aria-hidden="true">install_mobile</span>
              <span>Install App</span>
            </button>
          `;
          view.prepend(backBar);
          const secBackBtn = backBar.querySelector('#v2-mpw-sec-back-btn');
          if (secBackBtn) secBackBtn.addEventListener('click', () => V2.goBack());
        }
      }
    } catch (err) {
      if (view.isConnected) V2.toast(err.message || 'Unable to load page.', true);
    }
  };

  /* ── Network Information Modal (Triggered by UI v2 / Version Badge) ── */
  V2.openNetworkInfoModal = async function openNetworkInfoModal() {
    const seq = V2.openModal('Network Information', V2.skeletonRows(4));
    try {
      const [hRes, sRes] = await Promise.all([
        V2.apiGet('/api/v1/health', { force: true, ttl: 0 }).catch(() => null),
        V2.apiGet('/api/v1/stats', { force: true, ttl: 0 }).catch(() => null)
      ]);
      if (!V2.isModalActive(seq)) return;
      const h = (hRes && (hRes.data || hRes)) || {};
      const s = (sRes && (sRes.data || sRes)) || V2.state.stats || {};
      V2.state.health = h;
      if (typeof s.total_blocks !== 'undefined') {
        V2.state.stats = s;
        V2.state.netOnline = true;
        V2.state.netHeight = s.total_blocks;
      }
      V2.syncNetworkBadge();

      const online = Boolean(V2.state.netOnline || h.status === 'healthy');
      const degraded = online && h.status === 'degraded' && !V2.isHistoricalOnly(h);
      const netName = (h.network || 'mainnet').toUpperCase();
      const protoVer = h.version ? ('v' + String(h.version).replace(/^v/i, '')) : 'v2.39.2';
      const blkHash = s.latest_block_hash || '';
      const merkleRoot = s.latest_merkle_root || '';
      const shortHash = (val) => val ? (val.slice(0, 12) + '…' + val.slice(-10)) : '—';

      modalBody().innerHTML = `
        <div class="v2-stack" style="gap:12px;">
          <button type="button" class="v2-btn v2-btn-secondary sm" id="v2-net-release-notes-btn" data-release-notes aria-haspopup="dialog">
            <span class="material-symbols-outlined" aria-hidden="true">history</span>Release Notes
          </button>
          <div class="v2-row between" style="padding:12px 14px;border-radius:var(--v2-radius-lg);background:var(--v2-surface-container);border:1px solid var(--v2-border);">
            <div class="v2-row" style="gap:10px;">
              <span class="v2-wallet-dot ${!online ? 'offline' : degraded ? 'degraded' : ''}"></span>
              <div>
                <div style="font-weight:700;font-size:14px;">LockTrace ${V2.esc(netName)}</div>
                <div style="font-size:11.5px;color:var(--v2-text-muted);">${V2.esc(h.consensus || 'pow-v2-merkle-quorum')}${degraded ? ' · Solvency/health degraded' : ''}</div>
              </div>
            </div>
            <span class="v2-chip ${online && !degraded && h.chain_valid === true ? 'ok' : 'warn'}">${!online ? 'Offline' : degraded ? 'Degraded' : 'Online'}</span>
          </div>

          <div class="v2-net-grid">
            <div class="v2-net-stat">
              <div class="v2-net-stat-label">Protocol</div>
              <div class="v2-net-stat-val mono">${V2.esc(protoVer)}</div>
            </div>
            <div class="v2-net-stat">
              <div class="v2-net-stat-label">Interface</div>
              <div class="v2-net-stat-val mono">UI v2 · Build ${V2.esc(document.querySelector('script[src*="/uiv2/js/app.js?v="]')?.src.split('?v=')[1] || '?')}</div>
            </div>
            <div class="v2-net-stat">
              <div class="v2-net-stat-label">Block Height</div>
              <div class="v2-net-stat-val mono">#${s.total_blocks != null ? V2.fmtNum(s.total_blocks, 0) : '—'}</div>
            </div>
            <div class="v2-net-stat">
              <div class="v2-net-stat-label">Difficulty</div>
              <div class="v2-net-stat-val mono">${s.difficulty != null ? V2.fmtNum(s.difficulty, 0) : '—'}</div>
            </div>
            <div class="v2-net-stat">
              <div class="v2-net-stat-label">Transactions</div>
              <div class="v2-net-stat-val mono">${s.total_transactions != null ? V2.fmtNum(s.total_transactions, 0) : '—'}</div>
            </div>
            <div class="v2-net-stat">
              <div class="v2-net-stat-label">Active Wallets</div>
              <div class="v2-net-stat-val mono">${s.total_wallets != null ? V2.fmtNum(s.total_wallets, 0) : '—'}</div>
            </div>
            <div class="v2-net-stat">
              <div class="v2-net-stat-label">Mempool</div>
              <div class="v2-net-stat-val mono">${s.pending_transactions != null ? V2.fmtNum(s.pending_transactions, 0) : '0'} pending</div>
            </div>
            <div class="v2-net-stat">
              <div class="v2-net-stat-label">Storage</div>
              <div class="v2-net-stat-val mono">${V2.esc(h.storage_engine || s.storage_engine || 'sqlite-wal')}</div>
            </div>
          </div>

          <div class="v2-stack" style="gap:6px;">
            <div class="v2-list-item clickable" ${blkHash ? `data-copy="${V2.esc(blkHash)}"` : ''} style="padding:10px 12px;">
              <div style="min-width:0;">
                <div style="font-size:11px;color:var(--v2-text-muted);text-transform:uppercase;letter-spacing:.04em;">Latest Block Hash</div>
                <div class="mono" style="font-size:12px;font-weight:500;">${V2.esc(shortHash(blkHash))}</div>
              </div>
              <span class="material-symbols-outlined" style="font-size:16px;color:var(--v2-text-muted);">content_copy</span>
            </div>
            <div class="v2-list-item clickable" ${merkleRoot ? `data-copy="${V2.esc(merkleRoot)}"` : ''} style="padding:10px 12px;">
              <div style="min-width:0;">
                <div style="font-size:11px;color:var(--v2-text-muted);text-transform:uppercase;letter-spacing:.04em;">Latest Merkle Root</div>
                <div class="mono" style="font-size:12px;font-weight:500;">${V2.esc(shortHash(merkleRoot))}</div>
              </div>
              <span class="material-symbols-outlined" style="font-size:16px;color:var(--v2-text-muted);">content_copy</span>
            </div>
            <div class="v2-list-item" style="padding:10px 12px;">
              <div style="min-width:0;">
                <div style="font-size:11px;color:var(--v2-text-muted);text-transform:uppercase;letter-spacing:.04em;">Node Endpoint</div>
                <div class="mono" style="font-size:12px;font-weight:500;">${V2.esc(global.location.origin)}</div>
              </div>
              <span class="v2-chip ${h.chain_valid === true ? 'ok' : 'warn'}">${h.chain_valid === true ? 'Chain Valid' : h.chain_valid === false ? 'Chain Invalid' : 'Unknown'}</span>
            </div>
          </div>

          <div class="v2-row" style="gap:8px;padding-top:2px;">
            <button type="button" class="v2-btn v2-btn-primary sm" style="flex:1;" data-nav="site-security">
              <span class="material-symbols-outlined" style="font-size:17px;">verified_user</span>
              <span>Site Security</span>
            </button>
            <button type="button" class="v2-btn v2-btn-soft sm" style="flex:1;" data-nav="explorer">
              <span class="material-symbols-outlined" style="font-size:17px;">explore</span>
              <span>Explorer</span>
            </button>
          </div>
        </div>
      `;
    } catch (_e) {
      modalBody().innerHTML = `<div class="v2-empty"><div class="v2-empty-desc">Unable to load live network information.</div></div>`;
    }
  };

  /* ── Global Event Delegation (Zero Inline Handlers) ── */
  document.addEventListener('click', (ev) => {
    const precision = ev.target.closest('.v2-precision');
    if (precision) {
      const host = precision.parentElement;
      const expanded = precision.getAttribute('aria-pressed') !== 'true';
      V2.paintPrecision(precision, expanded);
      if (host.hasAttribute('data-full')) host.firstElementChild.textContent = expanded ? host.dataset.full : host.dataset.short;
      else V2.syncBalance();
      return;
    }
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
      V2.copyText(copyEl.getAttribute('data-copy'), 'Copied to clipboard', { sensitive: copyEl.hasAttribute('data-copy-sensitive') });
      return;
    }

    const relNotesEl = ev.target.closest('[data-release-notes]');
    if (relNotesEl) {
      V2.closeModal();
    }

    const actionEl = ev.target.closest('[data-action]');
    if (actionEl) {
      const act = actionEl.getAttribute('data-action');
      if (act === 'install-pwa') {
        ev.preventDefault();
        V2.triggerPwaInstall();
      } else if (act === 'open-receive') {
        if (V2.isMobileBrowser()) { V2.openPwaGateModal('Install the BlocTag app to manage your BCT wallet and receive transfers.'); return; }
        V2.openReceiveModal();
      } else if (act === 'open-wallets') {
        if (V2.isMobileBrowser()) { V2.openPwaGateModal('Install the BlocTag app to create or manage your encrypted BCT wallet.'); return; }
        V2.openWalletsModal();
      } else if (act === 'open-network-info') {
        V2.openNetworkInfoModal();
      }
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
      const address = remW.getAttribute('data-remove-wallet');
      if (!global.confirm('Remove ' + V2.shortAddr(address) + ' from this device? Make sure you have a recovery backup. On-chain funds will remain unchanged.')) return;
      const active = V2.state.wallet?.address === address;
      try { V2.removeWallet(address); }
      catch (_err) { V2.toast('Wallet removal could not be saved.', true); return; }
      if (active) V2.navigate('wallet');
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
      return;
    }

    const tipEl = ev.target.closest('[data-tip-addr]');
    if (tipEl) {
      ev.preventDefault();
      ev.stopPropagation();
      V2.openTipModal(tipEl.getAttribute('data-tip-addr'), tipEl.getAttribute('data-tip-label') || '');
      return;
    }

    const shareEl = ev.target.closest('[data-share-hash]');
    if (shareEl) {
      ev.preventDefault();
      ev.stopPropagation();
      V2.shareLink(
        shareEl.getAttribute('data-share-title') || 'BlocTag',
        shareEl.getAttribute('data-share-text') || '',
        shareEl.getAttribute('data-share-hash') || ''
      );
      return;
    }

    const themeBtn = ev.target.closest('[data-toggle-theme]');
    if (themeBtn) {
      ev.preventDefault();
      V2.toggleTheme();
      return;
    }

    const bnsOfferEl = ev.target.closest('[data-bns-offer-global]');
    if (bnsOfferEl) {
      ev.preventDefault();
      ev.stopPropagation();
      V2.openBnsOfferModal(bnsOfferEl.getAttribute('data-bns-offer-global'));
      return;
    }

    const xferEl = ev.target.closest('[data-transfer-asset]');
    if (xferEl) {
      ev.preventDefault();
      ev.stopPropagation();
      V2.openContentTransferModal(
        xferEl.getAttribute('data-transfer-type') || 'post_royalty',
        xferEl.getAttribute('data-transfer-asset') || '',
        xferEl.getAttribute('data-transfer-title') || '',
        xferEl.getAttribute('data-transfer-meta') || ''
      );
    }
  });

  function init() {
    try {
      const savedTheme = localStorage.getItem('locktrace_uiv2_theme');
      V2.applyTheme(savedTheme === 'dark' ? 'dark' : 'light');
    } catch (_e) { /* ignore */ }

    V2.loadWallets();
    V2.syncInstallUi();
    V2.syncWalletChrome();
    V2.applyNav();
    for (const action of ['pointerdown','keydown']) document.addEventListener(action, V2.resetIdleTimer,{passive:true});
    document.addEventListener('visibilitychange', () => {
      if (document.hidden && lockMinutes === -1) V2.lockSessionVault();
    });
    V2.resetIdleTimer();
    const shortcut = document.querySelector('.v2-bottom-btn:last-child');
    let hold;
    shortcut?.addEventListener('pointerdown', () => {
      if (V2.isMobileBrowser()) return;
      hold = setTimeout(() => {
        suppressClick = true;
        V2.openModal('Choose shortcut', Object.entries(navChoices).map(([id,[label]]) =>
          '<button class="v2-list-item clickable" data-shortcut="' + id + '">' + label + '</button>').join(''));
        modalBody().querySelectorAll('[data-shortcut]').forEach(btn => btn.addEventListener('click', () => {
          V2.applyNav({shortcut:btn.dataset.shortcut});
          V2.closeModal();
        }));
      },650);
    });
    let suppressClick = false;
    for (const event of ['pointerup','pointercancel','pointerleave']) shortcut?.addEventListener(event,() => {
      clearTimeout(hold);
      setTimeout(() => { suppressClick = false; },400);
    });
    shortcut?.addEventListener('click', ev => {
      if (suppressClick) { ev.stopPropagation(); ev.preventDefault(); suppressClick = false; }
    });
    V2.startNetworkHeartbeat();

    const sidebarWalletBtn = document.getElementById('v2-sidebar-wallet-btn');
    if (sidebarWalletBtn) sidebarWalletBtn.addEventListener('click', V2.openWalletsModal);

    const mobileWalletBtn = document.getElementById('v2-mobile-wallet-btn');
    if (mobileWalletBtn) {
      mobileWalletBtn.addEventListener('click', () => {
        if (V2.isMobileBrowser() || V2.isGuestSharedLocked()) {
          V2.openPwaGateModal('Install the BlocTag app to create or connect your encrypted BCT wallet.');
          return;
        }
        V2.openWalletsModal();
      });
    }

    void refreshMentions();
    global.setInterval(refreshMentions,45000);
    document.addEventListener('visibilitychange',refreshMentions);
    const mobileNotifBtn = document.getElementById('v2-mobile-notif-btn');
    if (mobileNotifBtn) {
      mobileNotifBtn.addEventListener('click', async () => {
        if (V2.isMobileBrowser() || V2.isGuestSharedLocked()) {
          V2.openPwaGateModal('Install the BlocTag app to receive real-time alerts.');
          return;
        }
        const w = V2.state.wallet;
        if (!w) { V2.toast('Connect a wallet to view alerts.', true); return; }
        await V2.openAlerts();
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
      // Preserve native activation when moving quickly between controls.
      if (ev.target.closest?.('button, a, label, input, textarea, select, [role="button"], [contenteditable]')) {
        lastTouchEnd = 0;
        return;
      }
      const now = Date.now();
      if (now - lastTouchEnd <= 300) ev.preventDefault();
      lastTouchEnd = now;
    }, { passive: false });

    /* ── Bottom-Nav Keyboard Lock (Prevents Floating Above Soft Keyboard) ── */
    const viewport = global.visualViewport;
    const keyboard = global.navigator.virtualKeyboard;
    const root = document.documentElement;
    let keyboardFrame;
    const updateKeyboard = () => {
      cancelAnimationFrame(keyboardFrame);
      keyboardFrame = requestAnimationFrame(() => {
        const active = document.activeElement;
        const editing = active?.matches('textarea, input:not([readonly]), [contenteditable="true"]');
        const visibleTop = viewport?.offsetTop || 0;
        const visibleHeight = viewport?.height || global.innerHeight;
        const inset = Math.max(0, global.innerHeight - visibleHeight - visibleTop,
          keyboard?.boundingRect?.height || 0);
        const open = inset > 80 || global.innerHeight - visibleHeight > 100;
        document.body.classList.toggle('v2-kbd-open', open);
        root.style.setProperty('--v2-kbd-bottom', (open ? inset : 0) + 'px');
        root.style.setProperty('--v2-kbd-top', (open ? visibleTop : 0) + 'px');
        if (open && editing) {
          const rect = active.getBoundingClientRect();
          if (rect.bottom > global.innerHeight - inset - 8 || rect.top < visibleTop + 8) {
            active.scrollIntoView({block:'center', behavior:'instant'});
          }
        }
      });
    };
    document.addEventListener('focusin', updateKeyboard);
    document.addEventListener('focusout', updateKeyboard);
    global.addEventListener('resize', updateKeyboard);
    viewport?.addEventListener('resize', updateKeyboard);
    viewport?.addEventListener('scroll', updateKeyboard);
    keyboard?.addEventListener('geometrychange', updateKeyboard);
    updateKeyboard();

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
      if (ev.key === 'Tab' && modalBg && !modalBg.hidden) {
        const items = [...modalBg.querySelectorAll('button, input, select, textarea, a[href], [tabindex="0"]')]
          .filter(el => !el.disabled && el.getClientRects().length);
        const first = items[0], last = items[items.length - 1];
        if (first && (!modalBg.contains(document.activeElement) || document.activeElement === (ev.shiftKey ? first : last))) {
          ev.preventDefault();
          (ev.shiftKey ? last : first).focus();
        }
      }
      if (ev.key === 'Escape' && modalBg && !modalBg.hidden) V2.closeModal();
    });

    global.addEventListener('beforeinstallprompt', (ev) => {
      ev.preventDefault();
      V2.state.deferredInstallPrompt = ev;
      V2.syncInstallUi();
    });

    global.addEventListener('appinstalled', () => {
      V2.state.deferredInstallPrompt = null;
      V2.syncInstallUi();
      V2.toast('BlocTag installed! Launch it from your Home Screen.');
    });

    try {
      const dmQuery = global.matchMedia && global.matchMedia('(display-mode: standalone)');
      dmQuery?.addEventListener?.('change', () => {
        V2.syncInstallUi();
        V2.applyNav();
        if (V2.state.page === 'home') {
          void V2.navigate(V2.state.wallet && !V2.isMobileBrowser() ? 'wallet' : 'home');
        }
      });
    } catch (_e) { /* ignore */ }

    if ('serviceWorker' in navigator) {
      navigator.serviceWorker.register('/uiv2/sw.js', { scope: '/uiv2/' }).catch(() => V2.toast('Offline mode unavailable.', true));
    }

    const parseHashRoute = (rawHash) => {
      try { return decodeRoute(rawHash); }
      catch (_err) {
        V2.toast('Invalid link. Opening Home.', true);
        return { page: (V2.state.wallet && !V2.isMobileBrowser()) ? 'wallet' : 'home', opts: {} };
      }
    };
    const decodeRoute = (rawHash) => {
      const h = String(rawHash || '').replace(/^#/, '');
      if (!h) return { page: (V2.state.wallet && !V2.isMobileBrowser()) ? 'wallet' : 'home', opts: {} };
      const parts = h.split('/').filter(Boolean);
      const base = parts[0] || 'wallet';
      if (base === 'post' && parts[1]) return { page: 'post', opts: { postId: decodeURIComponent(parts[1]) } };
      if (base === 'profile' && parts[1]) return { page: 'profile', opts: { address: decodeURIComponent(parts[1]) } };
      if (base === 'rooms' && parts[1]) {
        return {
          page: 'rooms',
          opts: {
            roomId: decodeURIComponent(parts[1]),
            topicId: parts[2] ? decodeURIComponent(parts[2]) : ''
          }
        };
      }
      return { page: (typeof base === 'string' && Object.prototype.hasOwnProperty.call(V2.pages, base)) ? base : 'wallet', opts: {} };
    };

    global.addEventListener('hashchange', () => {
      const r = parseHashRoute(global.location.hash);
      if (r.page !== V2.state.page || ['postId', 'address', 'roomId', 'topicId'].some(key =>
          (r.opts[key] || '') !== (_currentOpts[key] || ''))) {
        V2.navigate(r.page, r.opts);
      }
    });

    const initial = parseHashRoute(global.location.hash);
    if ((initial.page === 'post' || (initial.page === 'rooms' && initial.opts.roomId)) && (!V2.state.wallet || V2.isMobileBrowser()) && !V2.isStandalonePwa()) {
      V2.state.guestSharedEntry = true;
      document.body.classList.add('v2-guest-shared');
    }
    V2.navigate(initial.page, { ...(initial.opts || {}), _allowGuestInitial: true });
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
  else init();
})(window);
