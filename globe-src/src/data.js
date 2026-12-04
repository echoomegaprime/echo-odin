// Normalises the three data sources the globe accepts: the public snapshot,
// a USGS GeoJSON feed, and the structured result of the odin_gods_eye MCP tool.

export const num = (v) => (typeof v === 'number' && Number.isFinite(v) ? v : null);

export function normSnapshot(s) {
  if (!s || typeof s !== 'object' || !Array.isArray(s.zones)) return null;
  const sun = s.sun && typeof s.sun === 'object' ? s.sun : {};
  const zones = s.zones
    .filter((z) => z && num(z.lat) !== null && num(z.lon) !== null && Math.abs(z.lat) <= 90 && Math.abs(z.lon) <= 180)
    .map((z) => ({
      name: String(z.name || 'Zone'),
      lat: z.lat,
      lon: z.lon,
      status: typeof z.status === 'string' ? z.status : 'unknown',
      sat: num(z.saturation),
      sat24: num(z.saturation_24h_max),
      load: num(z.load),
      verdict: typeof z.verdict_odin === 'string' ? z.verdict_odin : null,
    }));
  const score = s.score && typeof s.score === 'object' ? s.score : {};
  const usgs = s.usgs && typeof s.usgs === 'object' ? s.usgs : {};
  return {
    updated: Date.parse(s.updated_utc) || null,
    pulled: Date.parse(s.pulled_utc) || null,
    sun: {
      flare: typeof sun.flare_class === 'string' ? sun.flare_class : null,
      peak: typeof sun.flare_24h_peak === 'string' ? sun.flare_24h_peak : null,
      flux: num(sun.goes_flux),
      density: num(sun.density),
      speed: num(sun.speed_km_s),
      kp: num(sun.kp),
      polar: num(sun.polar_absorption_share),
    },
    zones,
    score: { hits: num(score.hits), total: num(score.total), accuracy: num(score.accuracy) },
    counts: {
      m5_24h: Array.isArray(usgs.quakes_24h_m5plus) ? usgs.quakes_24h_m5plus.length : null,
      m5_7d: num(usgs.quakes_7d_m5plus_count),
      nearZone24h: num(usgs.near_zone_24h_count) ?? (Array.isArray(usgs.near_zone_24h) ? usgs.near_zone_24h.length : null),
    },
    alerts: Array.isArray(s.alerts) ? s.alerts.filter((a) => typeof a === 'string').slice(0, 8) : [],
    raw: s,
  };
}

function quake(id, mag, place, time, lat, lon, depth, url) {
  if (num(mag) === null || num(lat) === null || num(lon) === null || !Number.isFinite(time)) return null;
  if (Math.abs(lat) > 90 || Math.abs(lon) > 180) return null;
  return { id: String(id || `${time}:${lat.toFixed(2)}:${lon.toFixed(2)}`), mag, place: place || 'Unnamed location', time, lat, lon, depth: num(depth), url: url || null };
}

export function quakesFromFeed(gj) {
  if (!gj || gj.type !== 'FeatureCollection' || !Array.isArray(gj.features)) return null;
  const out = [];
  for (const f of gj.features) {
    const p = (f && f.properties) || {};
    const c = (f && f.geometry && f.geometry.coordinates) || [];
    const id = f && f.id;
    const url = typeof p.url === 'string' && p.url.startsWith('https://earthquake.usgs.gov/')
      ? p.url
      : (typeof id === 'string' && /^[A-Za-z0-9_-]{1,64}$/.test(id) ? `https://earthquake.usgs.gov/earthquakes/eventpage/${id}` : null);
    const q = quake(id, p.mag, p.place, num(p.time) ?? NaN, c[1], c[0], c[2], url);
    if (q) out.push(q);
  }
  out.sort((a, b) => b.time - a.time);
  return { list: out, generated: num(gj.metadata && gj.metadata.generated) };
}

export function quakesFromSnapshot(raw) {
  const u = (raw && raw.usgs) || {};
  const seen = new Set();
  const out = [];
  for (const src of [u.quakes_24h_m5plus, u.near_zone_24h]) {
    if (!Array.isArray(src)) continue;
    for (const e of src) {
      const t = Date.parse(e && e.time_utc);
      const q = quake(null, e && e.mag, e && e.place, t, e && e.lat, e && e.lon, null, null);
      if (!q) continue;
      const key = `${q.time}:${q.lat.toFixed(3)}:${q.lon.toFixed(3)}`;
      if (seen.has(key)) continue;
      seen.add(key);
      out.push(q);
    }
  }
  out.sort((a, b) => b.time - a.time);
  return out;
}

export function quakesFromObservations(obs) {
  const events = obs && Array.isArray(obs.events) ? obs.events : [];
  const out = [];
  for (const e of events) {
    const t = Date.parse(e && e.time_utc);
    const id = e && e.id;
    const url = typeof id === 'string' && /^[A-Za-z0-9_-]{1,64}$/.test(id) ? `https://earthquake.usgs.gov/earthquakes/eventpage/${id}` : null;
    const q = quake(id, e && e.mag, e && e.place, t, e && (e.latitude ?? e.lat), e && (e.longitude ?? e.lon), e && e.depth_km, url);
    if (q) out.push(q);
  }
  out.sort((a, b) => b.time - a.time);
  return out;
}
