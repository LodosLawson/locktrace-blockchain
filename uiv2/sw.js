/* LockTrace UI v2 — Minimal PWA Service Worker (Network-First for API, Cache-First for Shell) */
const CACHE_NAME = 'locktrace-uiv2-shell-v32';
const SHELL_ASSETS = [
  '/uiv2/',
  '/uiv2/index.html',
  '/uiv2/manifest.json',
  '/uiv2/css/v2-tokens.css',
  '/uiv2/css/v2-app.css',
  '/vendor/ethers.umd.min.js',
  '/uiv2/js/api.js',
  '/uiv2/js/pages-core.js',
  '/uiv2/js/pages-profile.js',
  '/uiv2/js/pages-pro.js',
  '/uiv2/js/app.js'
];

self.addEventListener('install', (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME).then((cache) => cache.addAll(SHELL_ASSETS)).then(() => self.skipWaiting())
  );
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches.keys().then((keys) =>
      Promise.all(keys.filter((k) => k !== CACHE_NAME).map((k) => caches.delete(k)))
    ).then(() => self.clients.claim())
  );
});

self.addEventListener('fetch', (event) => {
  const req = event.request;
  if (req.method !== 'GET') return;
  const url = new URL(req.url);

  // Never cache live blockchain API responses
  if (url.pathname.startsWith('/api/')) {
    return;
  }

  if (url.pathname.startsWith('/uiv2/')) {
    event.respondWith(
      fetch(req, { cache: 'no-store' })
        .then((res) => {
          if (res && res.status === 200) {
            const copy = res.clone();
            caches.open(CACHE_NAME).then((c) => c.put(req, copy));
          }
          return res;
        })
        .catch(() => caches.match(req))
    );
  }
});
