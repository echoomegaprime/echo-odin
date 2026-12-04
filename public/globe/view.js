import {axes, corridorWidths, junction} from './geometry.js';
import { normalizeEarthquakeSnapshot } from './vendor/gev/src/layers/earthquakes/records.js';
const byId = id => document.getElementById(id);
const MINUTE = 60_000;
const registry = { events: [], zones: [] };
const feeds = { events: { at: null }, zones: { at: null } };
const switches = { events: byId('show-events'), zones: byId('show-zones'), axis: byId('show-axis'), thor: byId('show-thor') };
let selected = null;
let renderer = null;
let usingFlat = true;
const numbers = new Intl.NumberFormat('en', { maximumFractionDigits: 1 });
function utc(ms) {
  return Number.isFinite(ms) ? new Date(ms).toISOString().slice(0, 16).replace('T', ' ') + ' UTC' : 'Time unavailable';
}
function metric(value, digits = 2) {
  return Number.isFinite(value) ? value.toFixed(digits) : '—';
}
function readingTime(value) {
  if (typeof value === 'number' && Number.isFinite(value)) return value;
  const ms = typeof value === 'string' ? Date.parse(value) : NaN;
  return Number.isFinite(ms) ? ms : null;
}
async function readJSON(url) {
  const response = await fetch(url, { cache: 'no-store', credentials: 'omit', signal: AbortSignal.timeout(10000) });
  if (!response.ok) throw Error('HTTP ' + response.status);
  return response.json();
}
function entities() {
  const threshold = Number(byId('minimum').value);
  return { events: registry.events.filter(event => event.mag >= threshold), zones: registry.zones,
    eventsVisible: switches.events.checked, zonesVisible: switches.zones.checked, axisVisible: switches.axis.checked, thorVisible: switches.thor.checked };
}
function node(tag, cls, value) {
  const el = document.createElement(tag);
  el.className = cls;
  if (value != null) el.textContent = value;
  return el;
}
function svg(tag, attrs) {
  const el = document.createElementNS('http://www.w3.org/2000/svg', tag);
  Object.entries(attrs).forEach(([k, v]) => el.setAttribute(k, String(v)));
  return el;
}
function drawFlat(data) {
  const frag = document.createDocumentFragment();
  for (const axis of axes) {
    if (!data[axis.id+'Visible']) continue;
    for (const lon of axis.meridians) {
      for (const width of corridorWidths) {
        frag.append(svg('rect', { x: (180 + lon - width) * 2, y: 0, width: 4 * width, height: 360, fill: axis.color, opacity: width === 10 ? .1 : .33 }));
      }
      frag.append(svg('line',{ x1: (180+lon)*2, x2: (180+lon)*2, y1:0,y2:360,stroke:axis.color,'stroke-width':.8 }));
    }
  }
  if (data.thorVisible) {
    const x=(180+junction.lon)*2, y=(90-junction.lat)*2;
    const mark=svg('g',{'data-key':junction.key, 'aria-label':junction.title});
    mark.append(svg('circle',{cx:x,cy:y,r:4.5,fill:'#c995ff',stroke:'#201329','stroke-width':1.4}));
    const label=svg('text',{x:x-7,y:y-6,'text-anchor':'end',fill:'#f0dbff','font-size':8,stroke:'#19131f','stroke-width':2,'paint-order':'stroke'});
    label.textContent='Antarctic junction'; mark.append(label);
    mark.addEventListener('click',()=>choose(junction)); frag.append(mark);
  }
  const markers = [...(data.eventsVisible ? data.events : []), ...(data.zonesVisible ? data.zones : [])];
  for (const obj of markers) {
    const x = 2 * (180 + obj.lon), y = 2 * (90 - obj.lat);
    const pin = obj.kind === 'zone'
      ? svg('path', { d: 'M '+x+' '+(y-4.6)+' l 4.6 4.6 -4.6 4.6 -4.6 -4.6 Z', fill: '#89efe2' })
      : svg('circle', { cx: x, cy:y, r: Math.max(2.2,obj.mag*.66), fill: '#ffac65' });
    pin.setAttribute('stroke', '#1c2827'); pin.setAttribute('stroke-width', '1.1');
    pin.dataset.key = obj.key;
    const title = svg('title', {}); title.textContent = obj.title; pin.append(title);
    pin.addEventListener('click', () => choose(obj)); frag.append(pin);
  }
  byId('flat-pins').replaceChildren(frag);
}
function row(obj) {
  const zone = obj.kind === 'zone';
  const btn = node('button', zone ? 'zone-row' : 'event-row');
  btn.type = 'button'; btn.dataset.key = obj.key;
  btn.setAttribute('aria-pressed', String(selected?.key === obj.key));
  const label = node('span', 'row-text', zone ? obj.name : (obj.place || 'Unnamed location'));
  label.append(node('span', 'small', zone ? obj.status : utc(obj.time)));
  if (zone) btn.append(label, node('span','zone-value',metric(obj.saturation)));
  else btn.append(node('span', 'tag', 'M'+metric(obj.mag,1)), label);
  btn.addEventListener('click', () => choose(obj, true));
  return btn;
}
function updateSelection(obj) {
  selected = obj;
  byId('selection').hidden = !obj;
  if (!obj) return;
  if (obj.kind === 'junction') {
    byId('detail-kind').textContent='ODIN–THOR · MODEL GEOMETRY';
    byId('detail-title').textContent=obj.title;
    byId('detail-body').textContent='78°S, 110°E · Pinned reference point in the research model. Thor’s meridian is 29.5°E and its antipode is 150.5°W.';
    byId('event-source').hidden=true; byId('event-source').removeAttribute('href'); return;
  }
  const isZone = obj.kind === 'zone';
  byId('detail-kind').textContent = isZone ? 'ODIN · MODEL OUTPUT' : 'USGS · OBSERVED EARTHQUAKE';
  byId('detail-title').textContent = obj.title;
  const pos = numbers.format(Math.abs(obj.lat))+'°'+(obj.lat<0?'S':'N')+' / '+numbers.format(Math.abs(obj.lon))+'°'+(obj.lon<0?'W':'E');
  byId('detail-body').textContent = isZone
    ? obj.status+' · saturation '+metric(obj.saturation)+' · 24h model max '+metric(obj.saturation_24h_max)+' · '+pos
    : utc(obj.time)+' · depth '+metric(obj.depthKm,1)+' km · '+pos;
  const link=byId('event-source');
  link.hidden = isZone || !obj.usgsId;
  if (link.hidden) link.removeAttribute('href');
  else link.href = 'https://earthquake.usgs.gov/earthquakes/eventpage/'+encodeURIComponent(String(obj.usgsId));
}
function choose(obj, focus=false) {
  updateSelection(obj);
  document.querySelectorAll('.event-row,.zone-row').forEach(el => el.setAttribute('aria-pressed',String(el.dataset.key === obj?.key)));
  if (obj && focus && !usingFlat) renderer?.focus(obj);
}
function stamp(kind) {
  const feed = feeds[kind], el = byId(kind+'-status');
  if (!feed.at && !feed.ready && !feed.failed) return;
  const isStale = !feed.at || Date.now()-feed.at > (kind === 'events' ? 30 : 20)*MINUTE || feed.failed;
  const suffix = !feed.ready ? 'Feed unavailable · retrying' : (feed.failed ? 'Refresh failed · last received ' : isStale ? 'Stale · ' : 'Updated ') + utc(feed.at);
  const prefix = kind === 'events' && feed.ready ? entities().events.length + ' matching · ' : '';
  el.textContent = prefix + suffix; el.dataset.stale = String(Boolean(isStale));
}
function paint() {
  const data = entities();
  if (selected?.kind === 'junction') { updateSelection(data.thorVisible ? junction : null); }
  else if (selected) {
    const group = selected.kind === 'zone' ? data.zones : data.events;
    const next = group.find(x=>x.key===selected.key);
    updateSelection((selected.kind === 'zone' ? data.zonesVisible : data.eventsVisible) ? next : null);
  }
  for (const key of ['events','zones']) {
    const rows = data[key].map(row);
    if (!rows.length && feeds[key].ready) rows.push(node('p','empty',key==='events'?'No events meet this magnitude in the feed.':'No zones were included in the snapshot.'));
    byId(key).replaceChildren(...rows);
    stamp(key);
  }
  drawFlat(data);
  if (renderer) renderer.draw(data);
}
async function pollEvents() {
  const urls=['https://earthquake.usgs.gov/earthquakes/feed/v1.0/summary/2.5_day.geojson','/earthquakes.geojson'];
  for (const url of urls) {
    try {
      const payload = await readJSON(url);
      const rows = normalizeEarthquakeSnapshot(payload);
      if (!rows) throw Error('Invalid earthquake feature collection');
      registry.events = rows.sort((a,b)=>(b.time ?? 0)-(a.time ?? 0)).map(e=>({...e,kind:'quake',key:'quake:'+e.stableId,title:'M'+metric(e.mag,1)+' · '+(e.place||'Unnamed location')}));
      feeds.events = {ready:true,at:readingTime(payload.metadata?.generated),failed:false}; paint(); return;
    } catch (err) { console.warn('odin_globe_feed', {feed:'usgs',source:url.startsWith('https')?'USGS':'site',error:err.name}); }
  }
  feeds.events.failed=true; paint();
}
async function pollZones() {
  try {
    const snap=await readJSON('/snapshot.json');
    if (!Array.isArray(snap.zones) || !snap.zones.every(z=>typeof z?.name==='string' && Number.isFinite(z.lat) && Number.isFinite(z.lon) && Math.abs(z.lat)<=90 && Math.abs(z.lon)<=180)) throw Error('Invalid model zones');
    registry.zones=snap.zones.map(z=>({...z,kind:'zone',key:'zone:'+z.name,title:z.name,status:typeof z.status==='string'?z.status:'Unknown state'}));
    feeds.zones={ready:true,failed:false,at:readingTime(snap.updated_utc)};
    const detail=[];
    if (typeof snap.sun?.flare_class==='string') detail.push('GOES '+snap.sun.flare_class);
    if (Number.isFinite(snap.sun?.speed_km_s)) detail.push('Solar wind '+metric(snap.sun.speed_km_s,0)+' km/s');
    if (Number.isFinite(snap.sun?.kp)) detail.push('Kp '+metric(snap.sun.kp,1));
    if (Number.isFinite(snap.score?.hits) && Number.isFinite(snap.score?.total)) detail.push('Historical matches '+snap.score.hits+'/'+snap.score.total);
    byId('solar-readings').textContent=detail.join(' · ');
  } catch(err){feeds.zones.failed=true;console.warn('odin_globe_feed',{feed:'odin',error:err.name});}
  paint();
}
function setMode(flat, msg) {
  usingFlat=flat;byId('flat').hidden=!flat;byId('globe').hidden=flat;
  byId('map-caption').textContent=msg || (flat?'Flat map · select a marker or list entry':'3D Earth · drag to rotate, scroll to zoom');
  byId('map-mode').textContent=flat?'3D globe':'Flat map';
  if (renderer && !flat) renderer.resize();
}
async function start3D() {
  try {
    globalThis.CESIUM_BASE_URL='https://cesium.com/downloads/cesiumjs/releases/1.138/Build/Cesium/';
    await new Promise((resolve,reject)=>{
      const s=document.createElement('script');
      const timer=setTimeout(()=>reject(Error('library timeout')),16000);
      s.onload=()=>{clearTimeout(timer);resolve();};s.onerror=()=>{clearTimeout(timer);reject(Error('library unavailable'));};
      s.crossOrigin='anonymous';s.integrity='sha384-gwvyEd+NJ2w32hmgkIBgNk001SFVYPVftkf+WkDlk8PgE6LE3zQ9dPk3LWlkmL5O';s.src=globalThis.CESIUM_BASE_URL+'Cesium.js';document.head.append(s);
    });
    const {makeRenderer} = await import('./renderer.js');
    const fail = () => { renderer=null;byId('map-mode').hidden=true;setMode(true,'3D unavailable · interactive flat map'); };
    renderer=await makeRenderer(byId('globe'),byId('cesium-credits'),choose,fail);
    byId('map-mode').hidden=false;setMode(false);paint();
  } catch(e){console.warn('odin_globe_renderer',{mode:'flat',error:e.message});setMode(true,'3D unavailable · interactive flat map');}
}
byId('find-junction').onclick=()=>{if(!switches.thor.checked){switches.thor.checked=true;paint();}choose(junction,true);};
byId('map-mode').onclick=()=>setMode(!usingFlat);
byId('close-detail').onclick=()=>choose(null);
Object.values(switches).forEach(s=>s.onchange=paint);byId('minimum').onchange=paint;
byId('wide').onclick=()=>{const wide=document.body.classList.toggle('wide');byId('wide').setAttribute('aria-pressed',String(wide));renderer?.resize();};
async function fullscreen(){try{if(document.fullscreenElement)await document.exitFullscreen();else await document.documentElement.requestFullscreen();}catch{document.body.classList.add('wide');byId('wide').setAttribute('aria-pressed','true');byId('map-caption').textContent='Fullscreen unavailable in this browser · wide view enabled';}}
if (!document.fullscreenEnabled) byId('full').hidden=true;
byId('full').onclick=fullscreen;document.addEventListener('fullscreenchange',()=>{byId('full').textContent=document.fullscreenElement?'Exit fullscreen':'Fullscreen';renderer?.resize();});
document.addEventListener('keydown',e=>{if(e.key==='Escape')choose(null);if(e.key.toLowerCase()==='f'&&!e.ctrlKey&&!e.metaKey&&!e.altKey&&!['INPUT','SELECT','BUTTON','TEXTAREA'].includes(e.target.tagName)&&document.fullscreenEnabled){e.preventDefault();fullscreen();}});
async function repeat(fn,period){await fn();setTimeout(()=>repeat(fn,period),period);}
repeat(pollEvents,5*MINUTE);repeat(pollZones,5*MINUTE);setInterval(()=>{stamp('events');stamp('zones');},MINUTE);
start3D();
