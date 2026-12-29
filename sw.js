const CACHE = 'osave-shell-v1';
const FILES = ["./index.html","./style.css","./app.js","./manifest.json","./icon-192.png","./icon-512.png","./tiktok-safe-zone.html","./reels-safe-zone.html","./shorts-safe-zone.html","./mp4-cover-frame.html","./tiktok-cover-grabber.html","./reels-cover-extractor.html","./video-crop-preview.html","./tiktok-hook-generator.html","./shorts-title-formatter.html","./repurpose-checklist.html"];
self.addEventListener('install', e => {
  e.waitUntil(caches.open(CACHE).then(c => c.addAll(FILES)).then(() => self.skipWaiting()));
});
self.addEventListener('activate', e => {
  e.waitUntil(caches.keys().then(keys => Promise.all(keys.filter(k => k.startsWith('osave-shell-') && k !== CACHE).map(k => caches.delete(k)))).then(() => self.clients.claim()));
});
self.addEventListener('fetch', e => {
  const u = new URL(e.request.url);
  if (e.request.method !== 'GET' || u.origin !== self.location.origin) return;
  if (e.request.mode === 'navigate') {
    e.respondWith(fetch(e.request).catch(() => caches.match(e.request, {ignoreSearch:true})));
    return;
  }
  e.respondWith(caches.match(e.request).then(r => r || fetch(e.request)));
});
