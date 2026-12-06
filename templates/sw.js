const CACHE_NAME = 'locktrace-pwa-v128';
const PRECACHE_ASSETS = [
  '/',
  '/index.html',
  '/manifest.json',
  '/vendor/tailwind.min.css',
  '/simple-mode/simple-mode.css',
  '/simple-mode/simple-mode.js',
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
          if (key !== CACHE_NAME) {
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

  // 1. Never intercept or cache API or P2P RPC requests, nor integrity metadata
  if (url.pathname.startsWith('/api/') || url.pathname.startsWith('/p2p/') || url.pathname.includes('integrity.json')) {
    return;
  }

  // 2. Only handle same-origin static requests
  if (url.origin !== self.location.origin) {
    return;
  }

  // 3. Navigation / HTML shell & Simple Mode JS/CSS: Network-First with Offline Fallback
  if (event.request.mode === 'navigate' || url.pathname === '/' || url.pathname === '/index.html' || url.pathname.startsWith('/simple-mode/')) {
    const isNav = event.request.mode === 'navigate' || url.pathname === '/' || url.pathname === '/index.html';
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
        return caches.match(isNav ? '/index.html' : event.request).then((res) => res || caches.match(url.pathname)).then((res) => {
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
        });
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

// 5. Native Push & Instant Notification Handlers (Mobile PWA & Browser)
self.addEventListener('notificationclick', (event) => {
  event.notification.close();
  let safeTargetUrl = '/';
  try {
    const rawUrl = (event.notification.data && event.notification.data.url) ? event.notification.data.url : '/';
    const parsed = new URL(rawUrl, self.location.origin);
    // Strict same-origin validation (Anti-Open Redirect)
    if (parsed.origin === self.location.origin) {
      safeTargetUrl = parsed.pathname + parsed.search + parsed.hash;
    }
  } catch (_e) {
    safeTargetUrl = '/';
  }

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
      data = Object.assign(data, event.data.json());
    } catch (_e) {
      data.body = event.data.text() || data.body;
    }
  }
  const options = {
    body: data.body,
    icon: '/icons/icon-192.png',
    badge: '/icons/icon-32.png',
    tag: data.tag || 'locktrace-push-' + Date.now(),
    vibrate: [150, 80, 150],
    data: { url: data.url || '/' },
    renotify: true
  };
  const notifyPromise = self.registration.showNotification(data.title, options);
  const broadcastPromise = self.clients.matchAll({ type: 'window', includeUncontrolled: true }).then((windowClients) => {
    for (const client of windowClients) {
      client.postMessage({
        type: 'LOCKTRACE_PUSH_EVENT',
        payload: {
          id: data.tag || ('push-' + Date.now()),
          category: data.category || 'transfer',
          title: data.title,
          body: data.body,
          icon: (data.category === 'transfer' ? 'payments' : (data.category === 'space' ? 'forum' : (data.category === 'bns_offer' ? 'gavel' : 'notifications'))),
          time: Number(data.timestamp ? (data.timestamp * 1000) : Date.now()),
          read: false,
          actionUrl: data.url || '#cuzdanim'
        }
      });
    }
  }).catch(() => { });
  event.waitUntil(Promise.all([notifyPromise, broadcastPromise]));
});
