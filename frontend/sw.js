const CACHE_NAME = 'locktrace-pwa-v151';
const PRECACHE_ASSETS = [
  '/vendor/locktrace-notes.css?v=151',
  '/vendor/locktrace-notes.js?v=151',
  '/',
  '/index.html',
  '/manifest.json',
  '/vendor/tailwind.min.css?v=2.39.1',
  '/simple-mode/simple-mode.css?v=151',
  '/simple-mode/simple-mode.js?v=151',
  '/icons/icon-192.png',
  '/icons/icon-512.png',
  '/icons/icon-maskable-192.png',
  '/icons/icon-maskable-512.png',
  '/icons/apple-touch-icon.png',
  '/icons/icon-32.png',
  '/icons/icon.svg'
];

// Install: Pre-cache critical decentralized core shell
self.addEventListener('install', (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME).then((cache) => {
      return cache.addAll(PRECACHE_ASSETS);
    }).then(() => self.skipWaiting())
  );
});

// Activate: Clean up previous version caches immediately
self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches.keys().then((keys) => {
      return Promise.all(
        keys.map((key) => {
          if (key.startsWith('locktrace-pwa-v') && key !== CACHE_NAME) {
            return caches.delete(key);
          }
        })
      );
    }).then(() => self.clients.claim())
  );
});

// Fetch: Network-First for HTML shell (respects 403 SHA-256 tamper lock, survives full server shutdown offline!)
self.addEventListener('fetch', (event) => {
  if (event.request.method !== 'GET') return;
  const url = new URL(event.request.url);

  // 1. Never intercept or cache API/P2P RPC, UI v2 (/uiv2, handled by /uiv2/sw.js), integrity metadata, node_runner.py, sw.js itself, or cache-busted ?_nc= probes
  if (
    url.pathname.startsWith('/api/') ||
    url.pathname.startsWith('/p2p/') ||
    url.pathname === '/uiv2' ||
    url.pathname.startsWith('/uiv2/') ||
    url.pathname === '/node_runner.py' ||
    url.pathname === '/sw.js' ||
    url.pathname.includes('integrity.json') ||
    url.searchParams.has('_nc')
  ) {
    return;
  }

  // 2. Only handle same-origin static requests
  if (url.origin !== self.location.origin) {
    return;
  }

  // 3. Navigation / HTML shell, Vendor & SRI-pinned JS/CSS: Network-First with Offline Fallback
  const isAssetNetworkFirst = (
    url.pathname.startsWith('/simple-mode/') ||
    url.pathname.startsWith('/vendor/') ||
    url.pathname.endsWith('.js') ||
    url.pathname.endsWith('.css') ||
    Boolean(event.request.integrity)
  );
  if (event.request.mode === 'navigate' || url.pathname === '/' || url.pathname === '/index.html' || isAssetNetworkFirst) {
    const isNav = event.request.mode === 'navigate' || url.pathname === '/' || url.pathname === '/index.html';
    const allowUnversionedFallback = !isNav && !url.search && !event.request.integrity;
    event.respondWith(
      fetch(event.request).then((networkResponse) => {
        if (networkResponse && networkResponse.status === 200 && networkResponse.type === 'basic') {
          const ct = (networkResponse.headers.get('content-type') || '').toLowerCase();
          // Prevent Netlify SPA fallback (text/html) from poisoning JS/CSS cache entries, and cache navigations under canonical /index.html
          const validType = isNav ? ct.includes('text/html') : !ct.includes('text/html');
          if (validType) {
            const clone = networkResponse.clone();
            const cacheKey = isNav ? '/index.html' : event.request;
            caches.open(CACHE_NAME).then((cache) => cache.put(cacheKey, clone));
          }
        }
        return networkResponse;
      }).catch(() => {
        return caches.match(isNav ? '/index.html' : event.request).then((res) => {
          if (res) return res;
          if (allowUnversionedFallback) return caches.match(url.pathname);
          return null;
        }).then((res) => {
          if (res) return res;
          if (isNav) {
            return caches.match('/index.html').then((r) => r || caches.match('/'));
          }
          return new Response('', { status: 504, statusText: 'Offline' });
        });
      })
    );
    return;
  }

  // 3b. Immutable On-Chain Avatar Assets: Cache-First (0ms repeat load, Content-Type guarded)
  if (url.pathname.startsWith('/avatars/')) {
    event.respondWith(
      caches.match(event.request).then((cachedResponse) => {
        if (cachedResponse) return cachedResponse;
        return fetch(event.request).then((networkResponse) => {
          if (networkResponse && networkResponse.status === 200 && networkResponse.type === 'basic') {
            const ct = (networkResponse.headers.get('content-type') || '').toLowerCase();
            if (ct.startsWith('image/')) {
              const clone = networkResponse.clone();
              caches.open(CACHE_NAME).then((cache) => cache.put(event.request, clone));
            }
          }
          return networkResponse;
        }).catch(() => new Response('', { status: 504, statusText: 'Offline' }));
      })
    );
    return;
  }

  // 4. Stale-While-Revalidate for static icons and manifest (reject HTML fallback poisoning)
  event.respondWith(
    caches.match(event.request).then((cachedResponse) => {
      const fetchPromise = fetch(event.request).then((networkResponse) => {
        if (networkResponse && networkResponse.status === 200 && networkResponse.type === 'basic') {
          const ct = (networkResponse.headers.get('content-type') || '').toLowerCase();
          if (!ct.includes('text/html')) {
            const responseToCache = networkResponse.clone();
            caches.open(CACHE_NAME).then((cache) => {
              cache.put(event.request, responseToCache);
            });
          }
        }
        return networkResponse;
      }).catch(() => cachedResponse || new Response('', { status: 504, statusText: 'Offline' }));
      return cachedResponse || fetchPromise;
    })
  );
});

// Helper: Strict same-origin URL sanitizer (blocks protocol-relative //evil.com and cross-origin open redirects)
function _sanitizeSameOriginUrl(rawUrl, fallback = '/') {
  try {
    const candidate = typeof rawUrl === 'string' ? rawUrl.trim() : '';
    if (!candidate || candidate.startsWith('//') || /^\\\\/.test(candidate)) {
      return new URL(fallback, self.location.origin).href;
    }
    const parsed = new URL(candidate, self.location.origin);
    if (parsed.origin === self.location.origin && !parsed.pathname.startsWith('//')) {
      return parsed.href;
    }
  } catch (_e) { }
  return new URL(fallback, self.location.origin).href;
}

// 5. Native Push & Instant Notification Handlers (Mobile PWA & Browser)
self.addEventListener('notificationclick', (event) => {
  event.notification.close();
  const rawUrl = (event.notification.data && event.notification.data.url) ? event.notification.data.url : '/';
  const safeTargetUrl = _sanitizeSameOriginUrl(rawUrl, '/');

  event.waitUntil(
    clients.matchAll({ type: 'window', includeUncontrolled: true }).then((windowClients) => {
      for (const client of windowClients) {
        let isSameOrigin = false;
        try {
          isSameOrigin = (new URL(client.url).origin === self.location.origin);
        } catch (_e) { }
        if (isSameOrigin && 'focus' in client) {
          if ('navigate' in client) {
            client.navigate(safeTargetUrl);
          }
          return client.focus();
        }
      }
      if (clients.openWindow) {
        return clients.openWindow(safeTargetUrl);
      }
    })
  );
});

self.addEventListener('push', (event) => {
  let data = { title: 'LockTrace Mainnet', body: 'New blockchain event received.', url: '/' };
  if (event.data) {
    try {
      const parsedJson = event.data.json();
      if (parsedJson && typeof parsedJson === 'object' && !Array.isArray(parsedJson)) {
        data = Object.assign(data, parsedJson);
      }
    } catch (_e) {
      data.body = event.data.text() || data.body;
    }
  }
  const safeUrl = _sanitizeSameOriginUrl(data.url, '/');
  const safeActionUrl = (typeof data.url === 'string' && data.url.startsWith('#')) ? data.url : safeUrl;
  const options = {
    body: String(data.body || ''),
    icon: '/icons/icon-192.png',
    badge: '/icons/icon-32.png',
    tag: data.tag || 'locktrace-push-' + Date.now(),
    vibrate: [150, 80, 150],
    data: { url: safeUrl },
    renotify: true
  };
  const notifyPromise = self.registration.showNotification(String(data.title || 'LockTrace Mainnet'), options);
  const broadcastPromise = self.clients.matchAll({ type: 'window', includeUncontrolled: true }).then((windowClients) => {
    for (const client of windowClients) {
      client.postMessage({
        type: 'LOCKTRACE_PUSH_EVENT',
        payload: {
          id: data.tag || ('push-' + Date.now()),
          category: data.category || 'transfer',
          title: String(data.title || 'LockTrace Mainnet'),
          body: String(data.body || ''),
          icon: (data.category === 'transfer' ? 'payments' : (data.category === 'space' ? 'forum' : (data.category === 'bns_offer' ? 'gavel' : 'notifications'))),
          time: Number(data.timestamp ? (data.timestamp * 1000) : Date.now()),
          read: false,
          actionUrl: safeActionUrl || '#cuzdanim'
        }
      });
    }
  }).catch(() => { });
  event.waitUntil(Promise.all([notifyPromise, broadcastPromise]));
});
