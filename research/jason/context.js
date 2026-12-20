import { groundAbsorption } from './model.js';

const fieldRoot = 'https://services.swpc.noaa.gov/json/lists/rgeojson/InterMagEarthScope/';
const nws = 'https://api.weather.gov';
const requests = new WeakMap();
async function get(url, signal, html = false) {
  const r = await fetch(url, {signal, credentials:'omit', referrerPolicy:'no-referrer'});
  if (!r.ok) throw Error('unavailable');
  return html ? r.text() : r.json();
}
function age(instant, minutes) {
  const t = Date.parse(instant);
  if (!Number.isFinite(t)) throw Error('missing time');
  const delta = Date.now() - t;
  return new Date(t).toISOString().slice(0,19).replace('T',' ') + ' UTC' +
    (delta > minutes*60000 ? ' (stale)' : delta < -60000 ? ' (check clock)' : '');
}
async function weather(lat, lon, signal) {
  if (lat<17 || lat>73 || !(lon<=-64 && lon>=-180 || lon>=170)) return 'NWS US station lookup outside supported area.';
  const point = await get(nws+'/points/'+lat.toFixed(4)+','+lon.toFixed(4), signal);
  const list = point.properties.observationStations;
  if (!/^https:\/\/api\.weather\.gov\/gridpoints\/[A-Z0-9]+\/\d+,\d+\/stations$/.test(list)) throw Error('station list');
  const id = (await get(list,signal)).features[0].properties.stationIdentifier;
  if (!/^[A-Z0-9]{3,10}$/.test(id)) throw Error('station');
  const p = (await get(nws+'/stations/'+id+'/observations/latest',signal)).properties;
  const valid = x => Number.isFinite(x?.value) && !['X','Q','Z'].includes(x.qualityControl);
  const temp = valid(p.temperature) && p.temperature.unitCode==='wmoUnit:degC' ? p.temperature.value+' °C' : 'temperature missing';
  let rain = 'precipitation unreported';
  for (const [name,hours] of [['precipitationLastHour',1],['precipitationLast3Hours',3],['precipitationLast6Hours',6]]) {
    const x=p[name];
    if (valid(x) && x.value>=0 && x.unitCode==='wmoUnit:mm') {
      rain='precipitation '+x.value+' mm over '+hours+' h';
      break;
    }
  }
  return 'NWS '+id+' · '+age(p.timestamp,120)+' · '+(p.textDescription||'conditions unavailable')+' · '+temp+' · '+rain+'. Soil saturation unavailable.';
}
async function electric(lat, lon, signal) {
  const outside = 'NOAA EMTF · outside contiguous US grid coverage.';
  if (lon < -126 || lon > -65 || lat<23 || lat>51) return outside;
  const page=await get(fieldRoot,signal,true);
  const last=[...page.matchAll(/href="((\d{4})(\d\d)(\d\d)T(\d\d)(\d\d)(\d\d)-\d+-Efield-empirical-EMTF-[0-9.]+-0\.5x0\.5\.json)"/g)].sort((a,b)=>a[1].localeCompare(b[1])).pop();
  const [,file,y,m,d,h,min,s]=last;
  const at=age(y+'-'+m+'-'+d+'T'+h+':'+min+':'+s+'Z',30);
  const grid=await get(fieldRoot+file,signal);
  if (grid.product_version!=='InterMagEarthScope' || !grid.features.length) throw Error('no grid');
  let best=Infinity, cell;
  for (const f of grid.features) {
    const [x,z]=f.geometry.coordinates;
    if (Math.abs(x-lon)>.25 || Math.abs(z-lat)>.25) continue;
    const r=Math.hypot(x-lon,z-lat);
    if (r<best) {best=r;cell=f;}
  }
  if (!cell) return outside;
  const {Ex,Ey,quality_flag:q}=cell.properties;
  if (![Ex,Ey].every(Number.isFinite)) throw Error('missing components');
  // E in mV/km equals µV/m. Multiply by S/m to obtain µA/m².
  const E=Math.hypot(Ex,Ey), sigma=1/50;
  return 'NOAA SWPC EMTF model · '+at+' · grid lon/lat '+cell.geometry.coordinates.join(', ')+
    ' · quality flag '+(q??'missing')+' · Ex '+Ex+' / Ey '+Ey+' mV/km. Experimental proxies using assumed 50 Ω·m resistivity · |J| '+
    (E*sigma).toPrecision(3)+' µA/m² · ODIN absorption '+groundAbsorption(E,sigma).toPrecision(3)+'. No direct current measurement.';
}
export async function context(el,lat,lon) {
  requests.get(el)?.abort();
  const req=new AbortController();
  requests.set(el,req);
  if (![lat,lon].every(Number.isFinite) || Math.abs(lat)>90 || Math.abs(lon)>180) {
    el.textContent='Select a valid point.';
    return;
  }
  const lines=['Checking NWS…','Checking NOAA electric field…'];
  const render=()=>{if(requests.get(el)===req) el.textContent=lines.join('  •  ');};
  render();
  const timer=setTimeout(()=>req.abort(),15000);
  try {
    await Promise.all([weather,electric].map(async (fn,i)=>{
      try {lines[i]=await fn(lat,lon,req.signal);}
      catch {lines[i]=i?'NOAA electric field unavailable.':'NWS station observations unavailable.';}
      render();
    }));
  } finally {clearTimeout(timer);}
}
