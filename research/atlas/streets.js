// Rebuild CSS + BSD notice via cd streetlib && npm ci --ignore-scripts && node prepare.cjs
import {map,tileLayer} from './streetlib/node_modules/leaflet/dist/leaflet-src.esm.js'
import css from './streetlib/style.js'
export function streets(g){
 const c=g.controls
 let active=false
 function enter(lat,lon,zoom=16){
  if(active||!Number.isFinite(lat)||!Number.isFinite(lon))return
  active=true
  const previous=document.activeElement,spin=g.spin,enabled=c.enabled
  c.enabled=false;g.spin=false;g.fly=null;c.autoRotate=false
  const box=document.createElement('section')
  box.id='odinStreet'
  box.setAttribute('aria-label','Street map')
  box.innerHTML=`<style>${css}
   #odinStreet{position:fixed;inset:36px 0 0;z-index:300000;opacity:0;background:#0a1825;transition:opacity .24s}
   #odinStreet .map{position:absolute;inset:0;background:#16293c}
   #odinStreet .tools{position:absolute;z-index:1200;right:10px;top:10px;max-width:calc(100% - 78px);padding:6px;background:#06111deb;color:#ddfaff;border-radius:10px;font:12px system-ui}
   #odinStreet button{cursor:pointer;background:#10344a;color:#bcfffa;border:1px solid #427487;border-radius:6px;font:600 13px system-ui;padding:9px}
   #odinStreet output{display:block;padding:5px 3px 0;max-width:240px}
   #odinStreet .leaflet-control-attribution{white-space:normal;background:white;color:#182936;max-width:90vw}
   #odinStreet .leaflet-control-attribution a{color:#00546d}
   @media(prefers-reduced-motion:reduce){#odinStreet{transition:none}}
   </style><div class="map"></div><div class="tools"><button type="button">← Globe</button> <button type="button">US imagery</button><output></output></div>`
  document.body.append(box)
  const [back,toggle]=box.querySelectorAll('button'),out=box.querySelector('output')
  const m=map(box.querySelector('.map'),{minZoom:3,maxZoom:19,maxBounds:[[-85,-720],[85,720]],zoomAnimation:!g.reduced})
  m.attributionControl.setPrefix(false)
  const road=tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png',{maxZoom:19,updateWhenIdle:true,keepBuffer:1,referrerPolicy:'strict-origin-when-cross-origin',attribution:'© <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener">OpenStreetMap contributors</a>'})
  const photo=tileLayer('https://basemap.nationalmap.gov/arcgis/rest/services/USGSImageryOnly/MapServer/tile/{z}/{y}/{x}',{maxZoom:19,maxNativeZoom:16,updateWhenIdle:true,keepBuffer:1,attribution:'USDA, USGS The National Map · Orthoimagery'})
  let layer=road,failed=false
  function status(){
   const p=m.getCenter().wrap()
   out.textContent=p.lat.toFixed(5)+'°, '+p.lng.toFixed(5)+'° · Z'+m.getZoom()+(failed?' · Some tiles unavailable':layer===photo?' · US coverage only':'')
  }
  for(const l of [road,photo]){
   l.on('loading',()=>{if(l===layer){failed=false;status()}})
   l.on('tileerror',()=>{if(l===layer){failed=true;status()}})
  }
  m.setView([Math.max(-85,Math.min(85,lat)),lon],zoom)
  layer.addTo(m);status()
  toggle.onclick=()=>{
   layer.remove();layer=layer===road?photo:road
   toggle.textContent=layer===road?'US imagery':'Streets'
   layer.addTo(m);status()
  }
  function exit(){
   if(!active)return
   const p=m.getCenter().wrap()
   active=false
   window.removeEventListener('keydown',escape,true)
   m.off('moveend',move);m.remove();box.remove()
   c.enabled=enabled;g.spin=spin
   g.flyTo(p.lat,p.lng,c.minDistance+.12,1)
   previous?.focus?.({preventScroll:true})
  }
  function escape(e){if(e.key==='Escape'){e.preventDefault();e.stopPropagation();exit()}}
  function move(){status();if(m.getZoom()<=4)exit()}
  back.onclick=exit;m.on('moveend',move)
  window.addEventListener('keydown',escape,true)
  back.focus({preventScroll:true})
  requestAnimationFrame(()=>{box.style.opacity=1})
 }
 // Wait until the gesture ends so pinch/pointer capture is released.
 c.addEventListener('end',()=>{
  if(active||!c.enabled||g.camera.position.length()>c.minDistance+.001)return
  const v=g.camera.position.clone().normalize()
  const lat=Math.asin(v.y)*180/Math.PI,lon=Math.atan2(v.x,v.z)*180/Math.PI
  const span=2*(c.minDistance-1)*Math.tan(g.camera.fov*Math.PI/360)
  const z=Math.log2(g.canvas.clientHeight*2*Math.PI*Math.hypot(v.x,v.z)/(256*span))
  enter(lat,lon,Math.max(5,Math.min(12,Math.round(z))))
 })
 return enter
}
