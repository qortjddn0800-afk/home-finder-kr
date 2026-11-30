"use strict";
const cacheName="jipjari-shell-v2";
const shell=["./","./index.html","./style.css","./app.js","./core.js","./deadlines.js","./map.js","./manifest.webmanifest","./icon.svg","./icon-192.png","./icon-512.png"];
self.addEventListener("install",e=>e.waitUntil(caches.open(cacheName).then(c=>c.addAll(shell)).then(()=>self.skipWaiting())));
self.addEventListener("activate",e=>e.waitUntil(caches.keys().then(keys=>Promise.all(keys.filter(k=>k.startsWith("jipjari-shell-")&&k!==cacheName).map(k=>caches.delete(k)))).then(()=>self.clients.claim())));
self.addEventListener("fetch",e=>{
  const url=new URL(e.request.url);
  if(e.request.method!=="GET" || url.origin!==location.origin || !shell.some(path=>new URL(path,self.registration.scope).href===url.href))return;
  e.respondWith(fetch(e.request).then(async response=>{if(response.ok){const c=await caches.open(cacheName);await c.put(e.request,response.clone())}return response}).catch(()=>caches.match(e.request)));
});

