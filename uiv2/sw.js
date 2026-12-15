/* LockTrace UI v2 — Minimal PWA Service Worker (Network-only API, network-first shell) */
const CACHE_NAME = 'locktrace-uiv2-shell-v39';
const SHELL_ASSETS = [
  '/uiv2/',
  '/uiv2/index.html',
  '/uiv2/manifest.json',
  '/uiv2/css/v2-tokens.css',
  '/uiv2/css/v2-app.css',
  '/vendor/ethers.umd.min.js',
  '/vendor/html5-qrcode.min.js',
  '/uiv2/js/api.js',
  '/uiv2/js/pages-core.js',
  '/uiv2/js/pages-profile.js',
  '/uiv2/js/pages-pro.js',
  '/uiv2/js/app.js'
].map(path => /^\/uiv2\/(css|js)\//.test(path) ? path + '?v=39' : path);

self.addEventListener('push', event => {
  let data;
  try { data = event.data?.json() || {}; } catch (_) { data = {}; }
  const route = String(data.url || '').split('#')[1];
  const fallback = {space:'space', rooms:'rooms', bns_offer:'bns', bridge:'bridge'}[data.category] || 'wallet';
  const page = /^(post|profile|rooms)\/[a-zA-Z0-9_-]+(?:\/[a-zA-Z0-9_-]+)?$/.test(route) ? route : fallback;
  event.waitUntil(self.registration.showNotification(data.title || 'LockTrace', {
    body:String(data.body || 'New activity'), tag:data.tag, data:{page}
  }));
});

self.addEventListener('notificationclick', event => {
  event.notification.close();
  event.waitUntil(self.clients.openWindow('/uiv2/#' + (event.notification.data?.page || 'wallet')));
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

self.addEventListener('fetch', (event) => {
  const req = event.request;
  if (req.method !== 'GET') return;
  const url = new URL(req.url);

  if (url.origin !== self.location.origin) return;
  if (url.pathname === '/vendor/ethers.umd.min.js' || url.pathname === '/vendor/html5-qrcode.min.js') {
    event.respondWith(fetch(req).catch(async () => (await caches.open(CACHE_NAME)).match(req)));
    return;
  }

  // Never cache live blockchain API responses
  if (url.pathname.startsWith('/api/')) {
    return;
  }

  if (url.pathname.startsWith('/uiv2/')) {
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
