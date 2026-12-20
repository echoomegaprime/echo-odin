// Browser-only Google Maps 3D transition. No requests until zoom intent and an approved binding.
export function depth(g,loadLibrary){
 const root=document.createElement('div')
 root.style.cssText='position:fixed;inset:36px 0 0;z-index:175000;background:#041320;opacity:0;pointer-events:none;transition:opacity .45s'
 const back=document.createElement('button')
 back.style.cssText='position:fixed;left:12px;top:48px;z-index:230000;border:1px solid #79dacc;color:#dafaff;background:#0d2033;padding:9px;border-radius:10px'
 back.hidden=true
 document.body.append(root,back)
 let map,busy=false,shown=false,serial=0,timer
 const range=6371000*(g.controls.minDistance-1)
 function exit(failed=false){
  serial++;clearTimeout(timer)
  if(shown&&map?.center){
   const {lat,lng}=map.center
   if(Number.isFinite(lat)&&Number.isFinite(lng))g.flyTo(lat,lng,1.25,1)
  }
  busy=shown=false;g.controls.enabled=true
  root.style.opacity='0';root.style.pointerEvents='none'
  g.lastInteract=performance.now()
  back.hidden=!failed;back.textContent=failed?'3D unavailable · dismiss':'Return to Earth'
  if(map){map.remove();map=null}
 }
 back.onclick=()=>exit()
 async function enter(lat,lng,distance=range){
  if(busy||shown)return
  const id=++serial
  busy=true;g.controls.enabled=false;g.fly=null;g.controls.autoRotate=false
  back.textContent='Loading 3D · Cancel';back.hidden=false
  timer=setTimeout(()=>exit(true),22000)
  try{
   const {Map3DElement}=await loadLibrary()
   if(id!==serial)return
   map=new Map3DElement({center:{lat,lng,altitude:0},range:distance,tilt:0,heading:0,mode:'HYBRID'})
   map.style.cssText='display:block;width:100%;height:100%'
   map.addEventListener('gmp-error',()=>{if(id===serial)exit(true)})
   map.addEventListener('gmp-steadychange',e=>{
    if(id!==serial||shown||!e.isSteady)return
    clearTimeout(timer);shown=true;busy=false
    root.style.opacity='1';root.style.pointerEvents='auto';back.textContent='Return to Earth'
   })
   map.addEventListener('gmp-rangechange',()=>{if(id===serial&&shown&&map.range>range*1.1)exit()})
   root.replaceChildren(map)
  }catch{if(id===serial)exit(true)}
 }
 let interacting=false
 g.controls.addEventListener('start',()=>{interacting=true})
 g.controls.addEventListener('end',()=>{interacting=false})
 g.controls.addEventListener('change',()=>{
  if(!interacting||busy||shown||g.camera.position.length()>g.controls.minDistance+.002)return
  const v=g.camera.position.clone().normalize()
  enter(Math.asin(v.y)*180/Math.PI,Math.atan2(v.x,v.z)*180/Math.PI)
 })
 return enter
}

// Called only for a domain- and API-restricted public browser binding.
export function installDepth(g,browserKey){
 if(!g?.controls||g.mode!=='full'||location.hostname!=='odinthor.echo-op.com'||!browserKey)return
 let ready
 const load=()=>{
  if(!ready)ready=new Promise((resolve,reject)=>{
   if(window.google?.maps?.importLibrary){resolve();return}
   const s=document.createElement('script')
   const params=new URLSearchParams({key:browserKey,v:'beta',loading:'async',callback:'odinDepthReady',libraries:'maps3d'})
   window.odinDepthReady=()=>{delete window.odinDepthReady;resolve()}
   s.src='https://maps.googleapis.com/maps/api/js?'+params
   s.referrerPolicy='strict-origin-when-cross-origin'
   s.onerror=()=>{delete window.odinDepthReady;ready=null;reject(new Error('Maps unavailable'))}
   document.head.append(s)
  })
  return ready.then(()=>window.google.maps.importLibrary('maps3d'))
 }
 return depth(g,load)
}
