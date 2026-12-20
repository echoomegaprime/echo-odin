const api=async data=>{
 const res=await fetch('/watch-device',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data),credentials:'omit',cache:'no-store',signal:AbortSignal.timeout(12000)})
 if(!res.ok)throw new DOMException('Request refused','HTTP'+res.status)
 return res.json()
}
const rand=n=>crypto.getRandomValues(new Uint8Array(n)),encode=a=>btoa(String.fromCharCode(...a)),code=()=>encode(rand(32)).replaceAll('+','-').replaceAll('/','_').slice(0,43)
const unpack=s=>Uint8Array.from(atob(s.replaceAll('-','+').replaceAll('_','/')),x=>x.charCodeAt(0))
const statusPush=s=>$('pushState').textContent=s
function options(){
 const sel=$('pushPoint'),previous=read('point')||sel.value
 sel.replaceChildren()
 for(const v of places.values())sel.add(new Option(v.point.name,v.key))
 if(places.has(previous))sel.value=previous
}
async function inspectPush(){
 const token=read('device')
 if(!token){statusPush('Background alerts off.');return}
 try{
 const d=await api({op:'status',token})
 if(token!==read('device'))return
 const label=places.get(read('point'))?.point.name||'previously saved point'
 if(d.status==='off'){write('device','');write('point','');statusPush('Subscription expired or removed.');return}
 if(d.status==='confirmed'&&(!d.checked||Math.abs(Date.now()/1000-d.checked)>180))d.status='delayed'
 statusPush(label+(d.solar?' · solar on':' · weather only')+' · '+d.status+' · expires '+new Date(d.expires*1000).toLocaleString()+(d.checked>0?' · checked '+clock(d.checked*1000):''))
 }catch{statusPush('Cannot verify enrollment. Check official sources.')}
}
$('joinPush').onclick=async()=>{
 const point=$('pushPoint').value
 if(!point||!$('pushConsent').checked)return statusPush('Select a saved location and review consent.')
 if(read('device'))return statusPush('Stop the existing enrollment first.')
 if(!sw||!sw.pushManager||!window.Notification)return statusPush('Push unavailable here. Try a supported browser or installed web app.')
 $('joinPush').disabled=true
 try{
 const token=code()
 if(await Notification.requestPermission()!=='granted')throw Error()
 const {key}=await api({op:'key'})
 const sub=await sw.pushManager.subscribe({userVisibleOnly:true,applicationServerKey:unpack(key)})
 if(!write('device',token)||!write('point',point))throw Error()
 await api({op:'join',token,point,solar:$('solarConsent').checked,sub:sub.toJSON()})
 $('pushConsent').checked=false
 statusPush('Queued. Open the setup notification to confirm.')
 }catch(e){statusPush('Setup incomplete · '+e.name+'. Stop and retry in a supported browser outside private mode.')}
 finally{$('joinPush').disabled=false}
}
$('stopPush').onclick=async()=>{
 try{
 const token=read('device')
 if(token)await api({op:'stop',token})
 write('device','');write('point','')
 if(sw?.pushManager)await (await sw.pushManager.getSubscription())?.unsubscribe()
 statusPush('Background alerts off.')
 }catch{statusPush('Could not confirm removal. Retry when online.')}
}
async function verifyDevice(challenge){
 if(!read('device'))return
 try{await api({op:'confirm',token:read('device'),challenge});await inspectPush()}
 catch{statusPush('Confirmation failed or expired. Stop and retry.')}
}
if(location.hash.startsWith('#verify=')){
 const key=location.hash.slice(8)
 history.replaceState(null,'',location.pathname+'#protect')
 $('network').open=true
 verifyDevice(key)
}
navigator.serviceWorker?.addEventListener('message',e=>{if(e.data?.challenge){$('network').open=true;verifyDevice(e.data.challenge)}})
$('network').ontoggle=()=>{if($('network').open){options();inspectPush()}}
setInterval(()=>{if($('network').open&&!document.hidden)inspectPush()},20000)
const stateRoom=s=>$('roomState').textContent=s,encoder=new TextEncoder()
let pendingRoom=false
async function group(op,msg){
 if(pendingRoom)return
 const secret=read('circle'),seat=read('seat')
 if(!secret||!seat)return stateRoom('Create a group or join with a code first.')
 pendingRoom=true
 try{
 const bytes=unpack(secret),key=await crypto.subtle.importKey('raw',bytes,'AES-GCM',false,['encrypt','decrypt'])
 const token=encode(new Uint8Array(await crypto.subtle.digest('SHA-256',bytes))).replaceAll('+','-').replaceAll('/','_').slice(0,43)
 const req={op,seat,token}
 if(op==='share'){
 const name=$('member').value.trim()
 if(!name)return stateRoom('Enter your display name.')
 const iv=rand(12),payload=encoder.encode(JSON.stringify({name,msg,at:Date.now()}))
 req.data=encode([...iv,...new Uint8Array(await crypto.subtle.encrypt({name:'AES-GCM',iv},key,payload))])
 }
 const {rows}=await api(req)
 const list=$('members');list.replaceChildren()
 if(op==='leave'){write('circle','');write('seat','');$('roomCode').value='';$('member').value='';return stateRoom('Left group. Your update was removed.')}
 for(const raw of rows)try{
 const b=unpack(raw)
 const d=JSON.parse(new TextDecoder().decode(await crypto.subtle.decrypt({name:'AES-GCM',iv:b.slice(0,12)},key,b.slice(12))))
 if(!Number.isFinite(d.at)||d.at>Date.now()+60000||Date.now()-d.at>86400000)continue
 add(list,'p',d.name+' · '+d.msg+' · '+new Date(d.at).toLocaleString())
 }catch{}
 stateRoom('Group open · '+list.childElementCount+' updates · checked '+clock(Date.now()))
 }catch{$('members').replaceChildren();stateRoom('Group unavailable. Check your connection and retry.')}
 finally{pendingRoom=false}
}
function enter(secret){
 if(read('circle'))return stateRoom('Leave your current group before switching.')
 if(!/^[A-Za-z0-9_-]{43}$/.test(secret)||!/[AEIMQUYcgkosw048]$/.test(secret))return stateRoom('Check the invite code.')
 if(!write('seat',code())||!write('circle',secret))return stateRoom('Local storage unavailable.')
 $('roomCode').value='';group('read')
}
$('makeRoom').onclick=()=>enter(code())
$('enterRoom').onclick=()=>enter($('roomCode').value.trim())
$('copyRoom').onclick=async()=>{
 if(!read('circle'))return stateRoom('Join a group first.')
 try{await navigator.clipboard.writeText(read('circle'));stateRoom('Invite copied. Share privately.')}
 catch{stateRoom('Clipboard blocked. Enable clipboard access.')}
}
$('exitRoom').onclick=()=>group('leave')
for(const [id,msg] of [['well','I’m safe'],['contact','Check on me'],['received','Message received']])$(id).onclick=()=>group('share',msg)
$('circle').ontoggle=()=>{if($('circle').open)group('read')}
setInterval(()=>{if($('circle').open&&!document.hidden&&read('circle'))group('read')},30000)
