const bucket='odin-plan-v2',url=new URL('./',self.location.href).href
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
 const challenge=e.notification.data?.challenge
 if(challenge){
 const open=await self.clients.matchAll({type:'window',includeUncontrolled:true})
 for(const p of open)if(p.url.split('#')[0]===url){p.postMessage({challenge});return p.focus()}
 return self.clients.openWindow(url+'#verify='+encodeURIComponent(challenge))
 }
 const pages=await self.clients.matchAll({type:'window'})
 for(const page of pages)if(page.url.split('#')[0]===url){await page.focus();return}
 await self.clients.openWindow(url+'#protect')
 })())
})
self.addEventListener('push',e=>e.waitUntil((async()=>{
 const d=e.data.json()
 if(!Number.isFinite(d.expires)||Date.now()>=d.expires*1000)return
 if(d.kind==='verify')return self.registration.showNotification('ODIN THOR · confirm setup',{body:'Open to confirm weather alerts. This is a setup message.',data:{challenge:d.challenge},tag:'setup'})
 if(d.kind==='solar')return self.registration.showNotification('ODIN THOR · Space weather',{body:d.event,tag:d.id,timestamp:Date.now()})
 if(d.kind==='nws')return self.registration.showNotification('NWS · '+d.event,{body:'Open Watch for official instructions. Check your watch point.',tag:d.id,timestamp:Date.now()})
})()))
