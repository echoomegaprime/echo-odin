self.addEventListener('push',e=>e.waitUntil((async()=>{
 const d=e.data.json()
 if(!Number.isFinite(d.expires)||Date.now()>=d.expires*1000)return
 if(d.kind==='verify')return self.registration.showNotification('ODIN THOR · confirm setup',{body:'Open to confirm weather alerts. This is a setup message.',data:{challenge:d.challenge},tag:'setup'})
 if(d.kind==='solar')return self.registration.showNotification('ODIN THOR · Space weather',{body:d.event,tag:d.id,timestamp:Date.now()})
 if(d.kind==='nws')return self.registration.showNotification('NWS · '+d.event,{body:'Open Watch for official instructions. Check your watch point.',tag:d.id,timestamp:Date.now()})
})()))
