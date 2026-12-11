// Awin Enterprises service worker.
// Pages hamesha network se aate hain (prices/stock purane na dikhein).
// Sirf internet na hone par offline.html dikhta hai.
const CACHE = 'awin-offline-v1';
const OFFLINE_URL = '/offline';

self.addEventListener('install', (e) => {
  e.waitUntil(
    caches.open(CACHE)
      .then((c) => c.addAll([OFFLINE_URL, '/icons/icon-192.png']))
      .then(() => self.skipWaiting())
  );
});

self.addEventListener('activate', (e) => {
  e.waitUntil(
    caches.keys()
      .then((keys) => Promise.all(keys.filter((k) => k.startsWith('awin-offline-') && k !== CACHE).map((k) => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

self.addEventListener('fetch', (e) => {
  if (e.request.method !== 'GET') return;
  if (e.request.url === new URL('/icons/icon-192.png', self.location.origin).href) {
    e.respondWith(caches.match(e.request, { cacheName: CACHE }).then((icon) => icon || fetch(e.request)));
  } else if (e.request.mode === 'navigate') {
    e.respondWith(fetch(e.request, { cache: 'no-store' }).catch(() => caches.match(OFFLINE_URL)));
  }
});
