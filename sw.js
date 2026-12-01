// Minimal PWA service worker: cache-first for static assets, network-first for pages with offline fallback.
// Bump VERSION on each deploy that changes this file's strategy; hashed _next assets are immutable.
const VERSION = 'v2';
const CACHE = `portfolio-${VERSION}`;
const PRECACHE = ['/', '/manifest.webmanifest', '/icons/icon-192.png', '/icons/icon-512.png', '/profile.png'];

self.addEventListener('install', (e) => {
	e.waitUntil(caches.open(CACHE).then((c) => c.addAll(PRECACHE)).then(() => self.skipWaiting()));
});

self.addEventListener('activate', (e) => {
	e.waitUntil(
		caches.keys().then((keys) => Promise.all(keys.filter((k) => k !== CACHE).map((k) => caches.delete(k)))).then(() => self.clients.claim())
	);
});

self.addEventListener('fetch', (e) => {
	const req = e.request;
	if (req.method !== 'GET' || new URL(req.url).origin !== location.origin) return;
	if (req.mode === 'navigate') {
		e.respondWith(
			fetch(req).then((res) => { const copy = res.clone(); caches.open(CACHE).then((c) => c.put(req, copy)); return res; })
				.catch(() => caches.match(req).then((r) => r || caches.match('/')))
		);
		return;
	}
	const url = new URL(req.url);
	// Hashed build assets never change: cache-first. Everything else (covers, screenshots, icons) is
	// stale-while-revalidate, so replaced images are picked up instead of served stale forever.
	if (url.pathname.startsWith('/_next/static/')) {
		e.respondWith(caches.match(req).then((hit) => hit || fetch(req).then((res) => { if (res.ok) { const copy = res.clone(); caches.open(CACHE).then((c) => c.put(req, copy)); } return res; })));
		return;
	}
	e.respondWith(
		caches.open(CACHE).then((c) =>
			c.match(req).then((hit) => {
				const net = fetch(req).then((res) => { if (res.ok) c.put(req, res.clone()); return res; }).catch(() => hit);
				return hit || net;
			})
		)
	);
});
