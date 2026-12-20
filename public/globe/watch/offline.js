const bucket='odin-plan-v1',url=new URL('./',self.location.href).href
self.addEventListener('install',e=>e.waitUntil((async()=>{
 const r=await fetch(url,{cache:'no-store'})
 if(!r.ok||!r.headers.get('Content-Type')?.includes('text/html')||!(await r.clone().text()).includes('id="protect"'))throw Error('No verified shell')
 await (await caches.open(bucket)).put(url,r)
 await self.skipWaiting()
})()))
self.addEventListener('activate',e=>e.waitUntil(self.clients.claim()))
self.addEventListener('fetch',e=>{
 if(e.request.mode!=='navigate'||e.request.url.split('#')[0]!==url)return
 e.respondWith(fetch(e.request).catch(async()=>await caches.match(url,{cacheName:bucket})||Response.error()))
})
self.addEventListener('notificationclick',e=>{
 e.notification.close()
 e.waitUntil((async()=>{
 const pages=await self.clients.matchAll({type:'window'})
 for(const page of pages)if(page.url.split('#')[0]===url){await page.focus();return}
 await self.clients.openWindow(url+'#protect')
 })())
})
