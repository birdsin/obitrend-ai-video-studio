// No request caching. Private projects, login callbacks and tokens must never be
// stored by the service worker. Offer a generic message only on offline navigation.
self.addEventListener("install", () => self.skipWaiting());
self.addEventListener("activate", event => event.waitUntil(self.clients.claim()));
self.addEventListener("fetch", event => {
  if (event.request.mode !== "navigate") return;
  const url = new URL(event.request.url);
  if (url.origin !== self.location.origin || url.pathname !== "/" || url.search) return;
  event.respondWith(fetch(event.request).catch(() => new Response(
    "<!doctype html><html lang=en><meta charset=utf-8><meta name=viewport content='width=device-width, initial-scale=1'><title>OBITREND Studio offline</title><h1>You’re offline</h1><p>Reconnect and reload to open OBITREND Studio. Private projects aren’t available offline.</p>",
    {headers: {"Content-Type": "text/html; charset=utf-8", "Cache-Control": "no-store"}}
  )));
});
