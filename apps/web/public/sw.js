self.addEventListener("install",()=>self.skipWaiting());
self.addEventListener("activate",event=>event.waitUntil(self.clients.claim()));
// Never cache authentication, private media, API responses or movie downloads.
self.addEventListener("fetch",event=>{
 if(event.request.method!=="GET"||new URL(event.request.url).origin!==self.location.origin)return;
 if(event.request.mode==="navigate")event.respondWith(fetch(event.request).catch(()=>new Response("OBITREND Studio requires an internet connection.",{status:503,headers:{"Content-Type":"text/plain; charset=utf-8"}})));
});
