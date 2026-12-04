// GLSL for every custom surface. All fragment shaders finish with three's
// tone-mapping and colour-space chunks so they render correctly both straight
// to the screen and through the bloom composer.

const TAIL = `
  #include <tonemapping_fragment>
  #include <colorspace_fragment>
`;

export const earthVertex = /* glsl */ `
  varying vec2 vUv;
  varying vec3 vWorldNormal;
  varying vec3 vWorldPos;
  void main() {
    vUv = uv;
    vec4 wp = modelMatrix * vec4(position, 1.0);
    vWorldPos = wp.xyz;
    vWorldNormal = normalize(mat3(modelMatrix) * normal);
    gl_Position = projectionMatrix * viewMatrix * wp;
  }
`;

export const earthFragment = /* glsl */ `
  uniform sampler2D dayMap;
  uniform sampler2D nightMap;
  uniform sampler2D waterMap;
  uniform sampler2D bumpMap;
  uniform float bumpScale;
  uniform vec3 sunDir;
  uniform float time;
  uniform float dayNight;
  uniform float odinOn;
  uniform float thorOn;
  uniform float auroraOn;
  uniform float kp;
  uniform float windGain;
  uniform float flowSpeed;
  uniform vec3 odinColor;
  uniform vec3 thorColor;
  uniform vec3 magPole;
  uniform float odinFocus;
  uniform float thorFocus;
  varying vec2 vUv;
  varying vec3 vWorldNormal;
  varying vec3 vWorldPos;

  float wrapDeg(float d) { return mod(d + 540.0, 360.0) - 180.0; }

  vec3 corridor(float lon, float lat, float meridian, vec3 col, float aa, float phase, float focus) {
    float d = abs(wrapDeg(lon - meridian));
    if (d > 12.0) return vec3(0.0);
    float grid = 1.0 - smoothstep(10.0 - aa, 10.0 + aa, d);
    float core = 1.0 - smoothstep(1.2 - aa, 1.2 + aa, d);
    float gridEdge = 1.0 - smoothstep(0.0, aa * 1.7, abs(d - 10.0));
    float coreEdge = 1.0 - smoothstep(0.0, aa * 1.5, abs(d - 1.2));
    float center = 1.0 - smoothstep(0.0, aa * 1.3, d);
    // Charge pulses run north out of the Antarctic junction region.
    float q = fract((lat + 90.0) / 32.0 - phase);
    float comet = smoothstep(0.50, 0.985, q) * (1.0 - smoothstep(0.985, 1.0, q));
    // Latitude ticks every 10 degrees along the grid edges.
    float tick = (1.0 - smoothstep(0.0, aa * 2.2, abs(mod(lat + 5.0, 10.0) - 5.0))) * gridEdge;
    float polarFade = 1.0 - smoothstep(76.0, 89.0, abs(lat));
    float lift = 1.0 + focus * 0.8;
    vec3 e = col * (grid * 0.035 + core * 0.13 + gridEdge * 0.42 + coreEdge * 0.85 + center * 1.25 + tick * 0.45);
    e += col * comet * (core * (0.8 + 2.4 * windGain) + grid * 0.06 * (0.4 + windGain));
    return e * polarFade * lift;
  }

  void main() {
    float lon = vUv.x * 360.0 - 180.0;
    float lat = vUv.y * 180.0 - 90.0;
    float aa = clamp(fwidth(vUv.x) * 360.0, 0.004, 1.5);
    vec3 Ng = normalize(vWorldNormal);
    vec3 N = Ng;
    if (bumpScale > 0.0) {
      vec2 dx = dFdx(vUv);
      vec2 dy = dFdy(vUv);
      float h0 = texture2D(bumpMap, vUv).r;
      float hx = texture2D(bumpMap, vUv + dx).r - h0;
      float hy = texture2D(bumpMap, vUv + dy).r - h0;
      vec3 sx = dFdx(vWorldPos);
      vec3 sy = dFdy(vWorldPos);
      vec3 r1 = cross(sy, Ng);
      vec3 r2 = cross(Ng, sx);
      float det = dot(sx, r1);
      vec3 grad = sign(det) * (hx * bumpScale * r1 + hy * bumpScale * r2);
      N = normalize(abs(det) * Ng - grad);
    }
    vec3 V = normalize(cameraPosition - vWorldPos);
    vec3 L = normalize(sunDir);
    float ndlGeo = dot(Ng, L);
    float ndl = dot(N, L);
    float dayF = mix(1.0, smoothstep(-0.10, 0.17, ndlGeo), dayNight);

    vec3 day = texture2D(dayMap, vUv).rgb;
    vec3 night = texture2D(nightMap, vUv).rgb;
    float water = texture2D(waterMap, vUv).r;

    float diff = mix(0.82, clamp(ndl, 0.0, 1.0), dayNight);
    vec3 dayLit = day * (0.05 + 1.0 * pow(diff, 0.82));
    vec3 H = normalize(L + V);
    float spec = pow(max(dot(Ng, H), 0.0), 150.0) * water * smoothstep(-0.02, 0.1, ndlGeo) * dayNight;
    dayLit += vec3(1.0, 0.88, 0.70) * spec * 0.22;
    dayLit = mix(dayLit, dayLit * vec3(0.88, 0.97, 1.12), water * 0.55);

    float nl = dot(night, vec3(0.3333));
    vec3 lights = night * smoothstep(0.03, 0.115, nl) * vec3(1.30, 1.00, 0.60) * 15.0;
    vec3 nightLit = lights + night * 0.55 + day * vec3(0.006, 0.008, 0.016) + vec3(0.001, 0.002, 0.006);
    vec3 col = mix(nightLit, dayLit, dayF);

    float tw = exp(-pow(ndlGeo / 0.06, 2.0)) * dayNight;
    col += vec3(1.0, 0.45, 0.18) * tw * 0.016;

    float fres = pow(1.0 - clamp(dot(Ng, V), 0.0, 1.0), 2.4);
    col += mix(vec3(0.010, 0.030, 0.085), vec3(0.22, 0.52, 1.0), dayF) * fres * 0.6;

    float phase = time * flowSpeed;
    if (odinOn > 0.0) {
      col += odinOn * (corridor(lon, lat, -120.5, odinColor, aa, phase, odinFocus)
                      + 0.72 * corridor(lon, lat, 59.5, odinColor, aa, phase + 0.37, odinFocus));
    }
    if (thorOn > 0.0) {
      col += thorOn * (corridor(lon, lat, 29.5, thorColor, aa, phase + 0.5, thorFocus)
                      + 0.72 * corridor(lon, lat, -150.5, thorColor, aa, phase + 0.87, thorFocus));
    }

    if (auroraOn > 0.0) {
      float mlat = degrees(asin(clamp(dot(Ng, magPole), -1.0, 1.0)));
      float center = 68.0 - 1.9 * kp;
      float width = 2.4 + 0.55 * kp;
      float off = (abs(mlat) - center) / width;
      float a = exp(-off * off);
      float shimmer = 0.55 + 0.45 * sin(lon * 0.37 + time * 0.8) * sin(lon * 0.13 - time * 0.45 + lat * 0.2);
      float inten = a * shimmer * (0.30 + 0.70 * kp / 9.0) * (1.0 - 0.88 * dayF);
      vec3 ac = mix(vec3(0.12, 1.0, 0.50), vec3(0.85, 0.22, 0.95), smoothstep(0.2, 1.4, off));
      col += auroraOn * ac * inten * 1.25;
    }

    gl_FragColor = vec4(col, 1.0);
    ${TAIL}
  }
`;

export const haloVertex = /* glsl */ `
  varying vec3 vWorldPos;
  void main() {
    vec4 wp = modelMatrix * vec4(position, 1.0);
    vWorldPos = wp.xyz;
    gl_Position = projectionMatrix * viewMatrix * wp;
  }
`;

// Atmosphere: glow from the ray's closest approach to the planet, so the
// profile stays right at every zoom level. Day side blue, night side deep.
export const haloFragment = /* glsl */ `
  uniform vec3 sunDir;
  uniform float dayNight;
  uniform float strength;
  varying vec3 vWorldPos;
  void main() {
    vec3 C = cameraPosition;
    vec3 dir = normalize(vWorldPos - C);
    float tca = dot(-C, dir);
    vec3 q = C + dir * max(tca, 0.0);
    float b = length(q);
    float alt = max(b - 1.0, 0.0);
    float I = exp(-alt / 0.026) * 0.9 + exp(-alt / 0.07) * 0.18;
    I *= 1.0 - smoothstep(0.15, 0.19, alt);
    float s = dot(normalize(q), normalize(sunDir));
    float dayA = mix(1.0, smoothstep(-0.32, 0.38, s), dayNight);
    vec3 col = mix(vec3(0.012, 0.035, 0.11), vec3(0.30, 0.62, 1.0), dayA) * (0.16 + 0.95 * dayA);
    col += vec3(1.0, 0.42, 0.16) * exp(-pow(s / 0.13, 2.0)) * 0.32 * dayNight;
    gl_FragColor = vec4(col * I * strength, 1.0);
    ${TAIL}
  }
`;

export const starVertex = /* glsl */ `
  attribute float aSize;
  attribute vec3 aColor;
  uniform float pixelRatio;
  uniform float time;
  varying vec3 vColor;
  varying float vTw;
  void main() {
    vColor = aColor;
    vTw = 0.82 + 0.18 * sin(time * (0.6 + fract(aSize * 13.7) * 2.0) + aSize * 40.0);
    gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
    gl_PointSize = aSize * pixelRatio;
  }
`;

export const starFragment = /* glsl */ `
  varying vec3 vColor;
  varying float vTw;
  void main() {
    float d = length(gl_PointCoord - 0.5);
    float a = smoothstep(0.5, 0.0, d);
    gl_FragColor = vec4(vColor * a * vTw, 1.0);
    ${TAIL}
  }
`;

// Solar wind: particles stream from the Sun direction and part around a
// paraboloid magnetopause. Speed and density come from the live snapshot.
export const windVertex = /* glsl */ `
  attribute float aPhase;
  attribute float aR;
  attribute float aAng;
  attribute float aSize;
  uniform float time;
  uniform float speed;
  uniform float span;
  uniform float standoff;
  uniform float pixelRatio;
  uniform vec3 uDir;
  uniform vec3 uU;
  uniform vec3 uV;
  varying float vAlpha;
  varying float vHeat;
  void main() {
    float s = span - mod(aPhase + time * speed, 2.0 * span);
    float k = 2.4 * standoff;
    float rmp = s < standoff ? sqrt(max(0.0, k * (standoff - s))) : 0.0;
    float r = aR;
    float squeeze = 0.0;
    if (rmp > 0.0 && aR < rmp * 1.08) {
      squeeze = 1.0 - aR / (rmp * 1.08);
      r = rmp * 1.08 + aR * 0.12;
    }
    vec3 pos = uDir * s + (uU * cos(aAng) + uV * sin(aAng)) * r;
    vec4 mv = modelViewMatrix * vec4(pos, 1.0);
    gl_Position = projectionMatrix * mv;
    float depth = -mv.z;
    gl_PointSize = clamp(aSize * pixelRatio * (11.0 / max(depth, 0.1)), 0.0, 7.0 * pixelRatio);
    float ends = smoothstep(span, span * 0.7, abs(s));
    float near = smoothstep(0.25, 1.0, depth);
    vAlpha = ends * near * (0.55 + 0.9 * squeeze);
    vHeat = squeeze;
  }
`;

export const windFragment = /* glsl */ `
  uniform float opacity;
  uniform vec3 colA;
  uniform vec3 colB;
  varying float vAlpha;
  varying float vHeat;
  void main() {
    float d = length(gl_PointCoord - 0.5);
    float a = smoothstep(0.5, 0.05, d);
    vec3 c = mix(colA, colB, vHeat);
    gl_FragColor = vec4(c * a * vAlpha * opacity, 1.0);
    ${TAIL}
  }
`;

export const quakeVertex = /* glsl */ `
  attribute float aMag;
  attribute float aAge;
  attribute vec3 aColor;
  attribute float aSel;
  uniform float pixelRatio;
  uniform float camDist;
  uniform float time;
  varying vec3 vColor;
  varying float vAlpha;
  varying float vSel;
  void main() {
    vColor = aColor;
    vSel = aSel;
    float fresh = 1.0 - smoothstep(0.0, 3.0, aAge);
    float pulse = fresh * (0.5 + 0.5 * sin(time * 4.0 + aMag * 7.0));
    vAlpha = mix(1.0, 0.38, clamp(aAge / 24.0, 0.0, 1.0)) * (aAge < 0.0 ? 0.0 : 1.0);
    float base = 2.6 + max(aMag - 2.5, 0.0) * 2.7;
    float zoom = clamp(2.6 / camDist, 0.55, 2.4);
    vec4 mv = modelViewMatrix * vec4(position, 1.0);
    gl_Position = projectionMatrix * mv;
    gl_PointSize = (base * zoom * (1.0 + 0.35 * pulse) + aSel * 6.0) * pixelRatio;
  }
`;

export const quakeFragment = /* glsl */ `
  varying vec3 vColor;
  varying float vAlpha;
  varying float vSel;
  void main() {
    float d = length(gl_PointCoord - 0.5);
    float core = smoothstep(0.22, 0.0, d);
    float glow = smoothstep(0.5, 0.0, d) * 0.55;
    float ring = vSel * (1.0 - smoothstep(0.0, 0.05, abs(d - 0.42)));
    vec3 c = vColor * (glow + core * 1.6) + vec3(1.0) * core * 0.35 + vec3(1.0) * ring;
    gl_FragColor = vec4(c * vAlpha, 1.0);
    ${TAIL}
  }
`;

// Expanding shock rings drawn on a tangent quad.
export const ringVertex = /* glsl */ `
  varying vec2 vP;
  void main() {
    vP = position.xy;
    gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
  }
`;

export const ringFragment = /* glsl */ `
  uniform float time;
  uniform float period;
  uniform float count;
  uniform float seed;
  uniform float width;
  uniform float strength;
  uniform vec3 color;
  varying vec2 vP;
  void main() {
    float r = length(vP);
    if (r > 1.0) discard;
    float acc = 0.0;
    for (int i = 0; i < 4; i++) {
      if (float(i) >= count) break;
      float t = fract(time / period + seed + float(i) / count);
      float w = width * (0.6 + t);
      float band = 1.0 - smoothstep(0.0, w, abs(r - t));
      acc += band * (1.0 - t) * (1.0 - t);
    }
    gl_FragColor = vec4(color * acc * strength, 1.0);
    ${TAIL}
  }
`;

// Light beam for zones and the junction: fades with height.
export const beamVertex = /* glsl */ `
  varying float vH;
  varying vec3 vN;
  varying vec3 vV;
  void main() {
    vH = uv.y;
    vec4 wp = modelMatrix * vec4(position, 1.0);
    vN = normalize(mat3(modelMatrix) * normal);
    vV = normalize(cameraPosition - wp.xyz);
    gl_Position = projectionMatrix * viewMatrix * wp;
  }
`;

export const beamFragment = /* glsl */ `
  uniform vec3 color;
  uniform float strength;
  uniform float time;
  uniform float pulseRate;
  varying float vH;
  varying vec3 vN;
  varying vec3 vV;
  void main() {
    float edge = pow(1.0 - abs(dot(vN, vV)), 1.5);
    float fade = pow(1.0 - vH, 1.6);
    float scan = 0.75 + 0.25 * sin(vH * 18.0 - time * pulseRate);
    float a = fade * (0.35 + 0.65 * edge) * scan;
    gl_FragColor = vec4(color * a * strength, 1.0);
    ${TAIL}
  }
`;
