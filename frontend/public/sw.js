const CACHE_NAME = 'house-radar-pwa-v1';

self.addEventListener('install', (event) => {
  self.skipWaiting();
});

self.addEventListener('activate', (event) => {
  event.waitUntil(self.clients.claim());
});

self.addEventListener('fetch', (event) => {
  // Network-first strategy so users always get fresh real estate data
  event.respondWith(
    fetch(event.request).catch(() => caches.match(event.request))
  );
});
