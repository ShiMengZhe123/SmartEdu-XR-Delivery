const cachePrefix = "smartedu-xr-offline-";
const root = new URL(self.registration.scope).pathname;

self.addEventListener("install", event => event.waitUntil(self.skipWaiting()));
self.addEventListener("activate", event => event.waitUntil(self.clients.claim()));
self.addEventListener("fetch", event => {
  const url = new URL(event.request.url);
  if (event.request.method !== "GET" || url.origin !== self.location.origin || !url.pathname.startsWith(root)) return;
  const [id, ...parts] = url.pathname.slice(root.length).split("/");
  if (!/^[0-9a-f-]{36}$/.test(id) || !parts.length) return;
  event.respondWith((async () => {
    const cacheName = cachePrefix + id;
    if (!(await caches.has(cacheName))) return new Response("离线场馆不存在，请联网重新保存。", {status: 404});
    const cache = await caches.open(cacheName);
    const page = await cache.match(root + id + "/index.html");
    if (!page || Number(page.headers.get("X-XR-Offline-Until")) * 1000 <= Date.now()) {
      await caches.delete(cacheName);
      return new Response("离线场馆已过期，请联网重新保存。", {
        status: 410, headers: {"Content-Type": "text/plain; charset=utf-8"},
      });
    }
    return await cache.match(url.pathname) || new Response("", {status: 404});
  })());
});
