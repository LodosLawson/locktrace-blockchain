/* LockTrace UI v2 — PWA Service Worker (Network-first HTML/manifest, cache-first versioned/vendor/images, network-only API) */
const CACHE_NAME = 'locktrace-uiv2-shell-v82';
const SHELL_ASSETS = [
  '/vendor/locktrace-notes.css?v=82',
  '/vendor/locktrace-notes.js?v=82',
  '/uiv2/',
  '/uiv2/index.html',
  '/uiv2/manifest.json',
  '/uiv2/css/v2-tokens.css',
  '/uiv2/css/v2-app.css',
  '/uiv2/js/intro.js',
  '/uiv2/js/api.js',
  '/uiv2/js/qr.js',
  '/uiv2/js/pages-home.js',
  '/uiv2/js/pages-core.js',
  '/uiv2/js/pages-profile.js',
  '/uiv2/js/pages-pro.js',
  '/uiv2/js/photos.js',
  '/uiv2/js/app.js'
].map(path => /^\/uiv2\/(css|js)\//.test(path) ? path + '?v=82' : path);

self.addEventListener('push', event => {
  let data;
  try { data = event.data?.json() || {}; } catch (_) { data = {}; }
  const route = String(data.url || '').split('#')[1];
  const fallback = {space:'space', rooms:'rooms', bns_offer:'bns', bridge:'bridge'}[data.category] || 'wallet';
  const page = /^(post|profile|rooms)\/[a-zA-Z0-9._-]+(?:\/[a-zA-Z0-9._-]+)?$/.test(route) && !route.includes('..') ? route : fallback;
  event.waitUntil((async () => {
    let prefs = {};
    try {
      const cache = await caches.open('locktrace-uiv2-preferences');
      const saved = await cache.match('/uiv2/.notification-options');
      if (saved) prefs = await saved.json();
    } catch (_) { /* Use device defaults if storage is unavailable. */ }
    const options = prefs.quiet ? {silent:true} : prefs.vibrate === false ? {vibrate:[]} : {};
    await self.registration.showNotification(data.title || 'BlocTag', {
      icon: '/icons/icon-192.png',
      badge: '/icons/icon-32.png',
      ...options,
      body: String(data.body || 'New activity'),
      tag: data.tag,
      data: {page}
    });
  })());
});

self.addEventListener('notificationclick', event => {
  event.notification.close();
  const targetUrl = '/uiv2/#' + (event.notification.data?.page || 'wallet');
  event.waitUntil((async () => {
    const winList = await self.clients.matchAll({ type: 'window', includeUncontrolled: true });
    const existing = winList.find(c => {
      try { return new URL(c.url).pathname.startsWith('/uiv2/'); } catch (_) { return false; }
    });
    if (existing) {
      if (typeof existing.navigate === 'function') {
        try { await existing.navigate(targetUrl); } catch (_) {}
      }
      return existing.focus();
    }
    return self.clients.openWindow(targetUrl);
  })());
});

self.addEventListener('install', (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME).then((cache) => cache.addAll(SHELL_ASSETS)).then(() => self.skipWaiting())
  );
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches.keys().then((keys) =>
      Promise.all(keys.filter((k) => k.startsWith('locktrace-uiv2-shell-v') && k !== CACHE_NAME).map((k) => caches.delete(k)))
    ).then(() => self.clients.claim())
  );
});

function cacheFirst(req, validate) {
  return caches.open(CACHE_NAME).then(async (cache) => {
    const cached = await cache.match(req);
    if (cached) return cached;
    const res = await fetch(req);
    if (res.ok && (!validate || validate(res))) {
      await cache.put(req, res.clone()).catch(() => {});
    }
    return res;
  });
}

self.addEventListener('fetch', (event) => {
  const req = event.request;
  if (req.method !== 'GET') return;
  const url = new URL(req.url);

  if (url.origin !== self.location.origin) return;

  // Films are asked for in parts; the browser handles that best by itself.
  if (url.pathname.endsWith('.mp4')) return;

  // Never cache live blockchain API responses.
  if (url.pathname.startsWith('/api/')) {
    return;
  }

  // Cache-first for avatars and app icons (with image Content-Type guard).
  if (url.pathname.startsWith('/avatars/') || url.pathname.startsWith('/icons/')) {
    event.respondWith(
      cacheFirst(req, (res) => (res.headers.get('content-type') || '').toLowerCase().startsWith('image/'))
        .catch(() => Response.error())
    );
    return;
  }

  // Cache-first for immutable SRI-pinned /vendor/* and versioned /uiv2/(css|js)/*?v=* assets.
  if (
    url.pathname.startsWith('/vendor/') ||
    (/^\/uiv2\/(css|js)\//.test(url.pathname) && url.searchParams.has('v'))
  ) {
    event.respondWith(cacheFirst(req).catch(() => Response.error()));
    return;
  }

  // Network-first ONLY for HTML navigations and manifest.json (preserves HTTP 403 tamper lock).
  if (
    req.mode === 'navigate' ||
    url.pathname === '/uiv2/' ||
    url.pathname === '/uiv2/index.html' ||
    url.pathname === '/uiv2/manifest.json'
  ) {
    event.respondWith(
      fetch(req, { cache: 'no-store' })
        .then(async (res) => {
          if (res.ok && SHELL_ASSETS.includes(url.pathname + url.search)) {
            const copy = res.clone();
            await caches.open(CACHE_NAME).then(c => c.put(req, copy)).catch(() => {});
          }
          return res;
        })
        .catch(async () => {
          const cache = await caches.open(CACHE_NAME);
          return (await cache.match(req)) || (req.mode === 'navigate' && await cache.match('/uiv2/')) || Response.error();
        })
    );
  }
});
