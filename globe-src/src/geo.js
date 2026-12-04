// Geographic helpers shared by every layer.
// World frame: +Y = geographic north, longitude 0 on +Z, longitude +90 on +X.
// Earth radius is 1 world unit.
import { Vector3 } from 'three';

export const DEG = Math.PI / 180;

export function geoToVec3(lat, lon, r = 1, out = new Vector3()) {
  const la = lat * DEG;
  const lo = lon * DEG;
  const c = Math.cos(la);
  return out.set(r * c * Math.sin(lo), r * Math.sin(la), r * c * Math.cos(lo));
}

export function vec3ToGeo(v) {
  const r = v.length() || 1;
  return { lat: Math.asin(Math.max(-1, Math.min(1, v.y / r))) / DEG, lon: Math.atan2(v.x, v.z) / DEG };
}

export function wrapLon(lon) {
  return ((((lon + 180) % 360) + 360) % 360) - 180;
}

// Great-circle distance in degrees.
export function arcDeg(lat1, lon1, lat2, lon2) {
  const a = lat1 * DEG, b = lat2 * DEG, dl = (lon2 - lon1) * DEG;
  const h = Math.sin((b - a) / 2) ** 2 + Math.cos(a) * Math.cos(b) * Math.sin(dl / 2) ** 2;
  return 2 * Math.asin(Math.min(1, Math.sqrt(h))) / DEG;
}

// Sub-solar point (where the Sun is overhead) for a moment in time.
// Low-precision almanac formulas, good to roughly 0.1 degree.
export function subsolarPoint(date) {
  const d = date.getTime() / 86400000 + 2440587.5 - 2451545.0;
  const g = (((357.529 + 0.98560028 * d) % 360) + 360) % 360 * DEG;
  const q = (((280.459 + 0.98564736 * d) % 360) + 360) % 360;
  const L = (q + 1.915 * Math.sin(g) + 0.020 * Math.sin(2 * g)) * DEG;
  const e = (23.439 - 0.00000036 * d) * DEG;
  const ra = Math.atan2(Math.cos(e) * Math.sin(L), Math.cos(L));
  const dec = Math.asin(Math.sin(e) * Math.sin(L));
  const gmst = (((18.697374558 + 24.06570982441908 * d) % 24) + 24) % 24;
  return { lat: dec / DEG, lon: wrapLon(ra / DEG - gmst * 15) };
}

// Odin SCPM geometry, as pinned in the model (odin_scpm.py, echo-odin main 1ae0196):
// Odin meridian -120.5 with its antipode +59.5; Thor meridian +29.5 (pinned 2026-12-04)
// with its antipode -150.5; Direct within 1.2 deg, Grid within 10 deg;
// Odin-Thor junction at the Antarctic magnetic point, lat -78.0, lon 110.0.
export const AXES = {
  odin: { name: 'Odin', meridian: -120.5, antipode: 59.5 },
  thor: { name: 'Thor', meridian: 29.5, antipode: -150.5 },
  direct: 1.2,
  grid: 10,
  junction: { lat: -78.0, lon: 110.0 },
};

// Model thresholds quoted on the public site.
export const MODEL = { chargingDensity: 10, releaseSaturation: 0.8, holdDays: 42 };

// Geomagnetic north pole, IGRF-13 dipole (epoch 2025). Used only to draw the
// Kp-scaled aurora oval illustration.
export const GEOMAG_NORTH = { lat: 80.85, lon: -72.68 };

// Geometric verdict exactly as the model computes it (odin_scpm.verdict_codes):
// deviation = |longitude - meridian| folded to at most 180 degrees.
export function geometricVerdict(lon, meridian) {
  let deviation = Math.abs(lon - meridian);
  if (deviation > 180) deviation = 360 - deviation;
  const code = deviation <= AXES.direct ? 'Direct' : deviation <= AXES.grid ? 'Grid' : 'Ghost';
  return { code, deviation };
}
