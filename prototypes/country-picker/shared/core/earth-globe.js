/*
 * EarthGlobe — the planet seen from space, for the round-2 prototypes.
 *
 * World frame: fixed to the Earth (x = 0°N 90°E, y = north pole, z = 0°N 0°E). The camera orbits the planet. The sun and
 * the stars sit where they really are right now: the sun from a low-precision solar ephemeris (about 0.01°), the stars
 * and the Milky Way turned by Greenwich sidereal time. So the day/night line on the globe is today's, and when the
 * camera travels round the planet the sky, the stars and the sun turn with it.
 *
 * Layers, in draw order (one draw call each):
 *   sky     full-screen: deep space, the Milky Way in its real place, the sun's disc and corona
 *   stars   5,044 catalogue stars brighter than magnitude 6, sized by magnitude and coloured by B–V
 *   earth   the day map, graded; relief lit by the real sun; a soft terminator with a warm twilight band; the night
 *           side kept readable in deep blue with city lights; clouds that drift, cast shadows and sit a little above
 *           the ground (parallax); sun glint on the sea; aerial haze towards the limb; the focused country (fill,
 *           outline, a pulse when chosen), the focused region, borders
 *   bars    a light column per country, height = channels (square-root scale), with a glowing tip
 *   halo    the atmosphere outside the disc: blue on the day side, orange along the terminator, and forward scattering
 *           round the sun when it hides behind the planet
 *   flare   the sun's glare and a few faint lens ghosts on top, dimmed by how much of the sun the planet hides
 *
 * The whole planet always stays in view: the camera keeps its distance and the layouts place the disc with
 * setFrame (a lens shift, so no perspective skew). Flights between countries are a spring on the sphere with a speed
 * limit and a slight pull-back on long journeys.
 *
 * Needs window.THREE (shared/vendor/three.min.js, WebGL2) and window.CP_EARTH (shared/earth/*.js).
 */
(function () {
  'use strict';
  const T = window.THREE;
  const DEG = Math.PI / 180;
  const clamp = (x, a, b) => Math.min(b, Math.max(a, x));
  const mix = (a, b, t) => a + (b - a) * t;
  const ease = {
    inOutCubic: (t) => (t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2),
    outCubic: (t) => 1 - Math.pow(1 - t, 3),
    outQuint: (t) => 1 - Math.pow(1 - t, 5),
    inOutSine: (t) => -(Math.cos(Math.PI * t) - 1) / 2,
    outBack: (t) => { const c1 = 1.35, c3 = c1 + 1; return 1 + c3 * Math.pow(t - 1, 3) + c1 * Math.pow(t - 1, 2); },
  };
  function dirFromLatLng(lat, lng, out = new T.Vector3()) {
    const la = lat * DEG, lo = lng * DEG;
    return out.set(Math.cos(la) * Math.sin(lo), Math.sin(la), Math.cos(la) * Math.cos(lo));
  }
  function latLngFromDir(v) {
    return { lat: Math.asin(clamp(v.y, -1, 1)) / DEG, lng: Math.atan2(v.x, v.z) / DEG };
  }

  // ---------------------------------------------------------------- the sky at a moment (ms since 1970)
  const J2000 = 2451545.0;
  function sunAt(ms) {
    const n = ms / 86400000 + 2440587.5 - J2000;
    const L = (280.460 + 0.9856474 * n) % 360;
    const g = ((357.528 + 0.9856003 * n) % 360) * DEG;
    const lam = (L + 1.915 * Math.sin(g) + 0.020 * Math.sin(2 * g)) * DEG;
    const eps = (23.439 - 0.0000004 * n) * DEG;
    const ra = Math.atan2(Math.cos(eps) * Math.sin(lam), Math.cos(lam));
    const dec = Math.asin(Math.sin(eps) * Math.sin(lam));
    const gmst = ((((280.46061837 + 360.98564736629 * n) % 360) + 360) % 360) * DEG;
    let lng = (ra - gmst) / DEG;
    lng = ((((lng + 180) % 360) + 360) % 360) - 180;
    return { ra, dec, gmst, lat: dec / DEG, lng };
  }
  const _a = new T.Vector3(), _b = new T.Vector3();
  function sunElevation(lat, lng, ms) {
    const s = sunAt(ms);
    return Math.asin(clamp(dirFromLatLng(lat, lng, _a).dot(dirFromLatLng(s.lat, s.lng, _b)), -1, 1)) / DEG;
  }
  /** Next sunrise or sunset at a place: { day, kind: 'sunrise' | 'sunset' | 'polarDay' | 'polarNight', minutes, elevation }. */
  function sunEvent(lat, lng, ms) {
    const h0 = -0.833;
    const e0 = sunElevation(lat, lng, ms);
    const day = e0 > h0;
    for (let m = 2; m <= 26 * 60; m += 2) {
      if ((sunElevation(lat, lng, ms + m * 60000) > h0) !== day) return { day, kind: day ? 'sunset' : 'sunrise', minutes: m, elevation: e0 };
    }
    return { day, kind: day ? 'polarDay' : 'polarNight', minutes: null, elevation: e0 };
  }
  function bvToRgb(bv) {
    const t = 4600 * (1 / (0.92 * bv + 1.7) + 1 / (0.92 * bv + 0.62)) / 100;
    const r = t <= 66 ? 255 : 329.7 * Math.pow(t - 60, -0.1332);
    const g = t <= 66 ? 99.47 * Math.log(t) - 161.12 : 288.12 * Math.pow(t - 60, -0.0755);
    const b = t >= 66 ? 255 : t <= 19 ? 0 : 138.52 * Math.log(t - 10) - 305.04;
    const k = (v) => mix(clamp(v, 0, 255) / 255, 1, 0.42); // stars read mostly white, with a hint of colour
    return [k(r), k(g), k(b)];
  }

  // ---------------------------------------------------------------- GLSL
  const COMMON = /* glsl */ `
    const float PI = 3.14159265359;
    vec3 toLin(vec3 c) { return pow(c, vec3(2.2)); }
    vec3 toSrgb(vec3 c) { return pow(max(c, vec3(0.0)), vec3(1.0 / 2.2)); }
    vec3 aces(vec3 x) { return clamp((x * (2.51 * x + 0.03)) / (x * (2.43 * x + 0.59) + 0.14), 0.0, 1.0); }
    float luma(vec3 c) { return dot(c, vec3(0.2126, 0.7152, 0.0722)); }
  `;

  const FULL_VS = /* glsl */ `
    varying vec2 vNdc;
    void main() { vNdc = position.xy; gl_Position = vec4(position.xy, 1.0, 1.0); }
  `;

  const SKY_FS = /* glsl */ `
    ${COMMON}
    uniform mat4 uInvVP;
    uniform vec3 uCam, uSun, uSpace, uMilkyColor;
    uniform float uGmst, uMilkyAmt, uSunAmt, uSunSize, uFade, uExposure;
    uniform sampler2D uMilky;
    varying vec2 vNdc;
    void main() {
      vec4 p = uInvVP * vec4(vNdc, 1.0, 1.0);
      vec3 D = normalize(p.xyz / p.w - uCam);
      float lng = atan(D.x, D.z), lat = asin(clamp(D.y, -1.0, 1.0));
      vec2 muv = vec2(fract((lng + uGmst + PI) / (2.0 * PI)), 0.5 + lat / PI);
      float mw = texture2D(uMilky, muv).r;
      vec3 col = uSpace + uMilkyColor * pow(mw, 1.35) * uMilkyAmt;
      float a = acos(clamp(dot(D, uSun), -1.0, 1.0));
      float disc = 1.0 - smoothstep(uSunSize * 0.8, uSunSize * 1.2, a);
      float corona = exp(-a / (uSunSize * 2.2)) * 2.0 + exp(-a / 0.05) * 0.16 + exp(-a / 0.22) * 0.018;
      col += vec3(1.0, 0.96, 0.9) * (disc * 60.0 + corona) * uSunAmt;
      gl_FragColor = vec4(toSrgb(aces(col * uExposure)) * uFade, 1.0);
    }
  `;

  const STAR_VS = /* glsl */ `
    attribute float aMag;
    attribute vec3 aCol;
    uniform float uGmst, uStarScale, uStarAmt;
    varying vec3 vC;
    varying float vA;
    void main() {
      float c = cos(uGmst), s = sin(uGmst);
      vec3 d = vec3(position.x * c - position.z * s, position.y, position.x * s + position.z * c);
      gl_Position = projectionMatrix * viewMatrix * vec4(cameraPosition + d * 60.0, 1.0);
      float flux = exp2(-0.4 * (aMag - 1.0) * 3.321928);
      gl_PointSize = clamp(2.6 + 5.0 * pow(flux, 0.36), 2.6, 15.0) * uStarScale;
      vA = clamp(0.34 + 0.66 * pow(flux, 0.42), 0.0, 1.2) * uStarAmt;
      vC = aCol;
    }
  `;
  const STAR_FS = /* glsl */ `
    uniform float uFade;
    varying vec3 vC;
    varying float vA;
    void main() {
      vec2 p = gl_PointCoord * 2.0 - 1.0;
      float r2 = dot(p, p);
      float a = (exp(-r2 * 6.5) + exp(-r2 * 2.2) * 0.16) * vA * uFade;
      gl_FragColor = vec4(vC * a, 1.0);
    }
  `;

  const EARTH_VS = /* glsl */ `
    varying vec3 vN;
    varying vec2 vUv;
    void main() {
      vN = position;
      vUv = uv;
      gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
    }
  `;
  const EARTH_FS = /* glsl */ `
    ${COMMON}
    uniform sampler2D uDay, uLights, uClouds, uWater, uReliefMap, uIds, uBorders, uFlags;
    uniform vec3 uSun, uCam;
    uniform vec2 uTexel;
    uniform float uCloudShift;
    uniform vec4 uGrade;                 // saturation, contrast, gain, warmth
    uniform vec3 uLand, uSea, uSunColor, uNight, uLightsColor, uAtm, uAtmNight, uTwilight, uHi, uRegionColor;
    uniform float uSunPower, uTerm, uLightsAmt, uCloudAmt, uCloudShadow, uGlint, uHaze, uReliefAmt, uExposure, uFade;
    uniform float uSel, uSelT, uHover, uHoverT, uHiFill, uHiLine, uPulse;
    uniform float uBorderAmt, uRegionAmt, uRegionDim, uRegionT;
    varying vec3 vN;
    varying vec2 vUv;

    float idAt(vec2 uv) { return floor(texture2D(uIds, uv).r * 255.0 + 0.5); }
    vec4 flagsOf(float id) { return texture2D(uFlags, vec2((id + 0.5) / 256.0, 0.5)); }
    float cover(vec2 uv, float id, float r) {
      float s = 0.0;
      for (int j = -1; j <= 1; j++) for (int i = -1; i <= 1; i++)
        s += 1.0 - step(0.5, abs(idAt(uv + vec2(float(i), float(j)) * uTexel * r) - id));
      return s / 9.0;
    }
    vec3 grade(vec3 c) {
      c = mix(vec3(luma(c)), c, uGrade.x);
      c = max((c - 0.16) * uGrade.y + 0.16, vec3(0.0));
      return c * uGrade.z * vec3(1.0 + uGrade.w * 0.07, 1.0 + uGrade.w * 0.01, 1.0 - uGrade.w * 0.07);
    }

    void main() {
      vec3 N = normalize(vN);
      vec3 V = normalize(uCam - N);
      float mu = dot(N, uSun);
      vec2 uv = vUv;
      vec3 east = normalize(vec3(N.z, 0.0, -N.x) + vec3(1e-6, 0.0, 0.0));
      vec3 north = cross(N, east);
      vec2 perRad = vec2(1.0 / (2.0 * PI * max(length(N.xz), 0.02)), 1.0 / PI);   // uv per radian east, north

      // ground
      float water = texture2D(uWater, uv).r;
      float land = 1.0 - water;
      vec3 albedo = grade(toLin(texture2D(uDay, uv).rgb)) * mix(uSea, uLand, land);

      // relief, lit by the real sun (long shadows near the terminator)
      vec2 rt = uTexel * 2.0;
      float h0 = texture2D(uReliefMap, uv).r;
      float hE = texture2D(uReliefMap, uv + vec2(rt.x, 0.0)).r;
      float hN = texture2D(uReliefMap, uv + vec2(0.0, rt.y)).r;
      vec3 Nb = normalize(N - ((hE - h0) * east + (hN - h0) * north) * uReliefAmt * land);
      float shade = clamp(1.0 + (dot(Nb, uSun) - mu) * 2.2, 0.35, 1.8);

      // sunlight: a soft terminator, a gentle fall-off towards it and warmer light where the sun is low
      float lit = smoothstep(-uTerm, uTerm * 2.4, mu);
      float diffuse = mix(0.5, 1.0, sqrt(clamp(mu, 0.0, 1.0)));
      float tw = exp(-pow((mu - 0.02) / 0.13, 2.0));
      vec3 sunC = uSunColor * uSunPower;
      vec3 lightC = mix(sunC, uTwilight * uSunPower, tw * 0.38) * diffuse;

      // clouds: drift, parallax (they float a little above the ground) and shadows on the ground
      vec3 Vt = V - N * dot(V, N);
      vec2 cuv = uv + vec2(uCloudShift, 0.0) + vec2(dot(Vt, east), dot(Vt, north)) * (0.0045 / max(dot(V, N), 0.3)) * perRad;
      float cloud = texture2D(uClouds, cuv).r * uCloudAmt;
      vec3 St = uSun - N * mu;
      float cshade = texture2D(uClouds, uv + vec2(uCloudShift, 0.0) + vec2(dot(St, east), dot(St, north)) * 0.007 * perRad).r * uCloudAmt;

      vec3 col = albedo * lightC * lit * shade * (1.0 - cshade * uCloudShadow * lit);
      // the night side stays readable: moonlit, in deep blue, the relief still there, but clearly darker than day
      col += (albedo * 0.35 * (0.8 + 0.2 * shade) + 0.02) * uNight * (1.0 - lit);

      // sun glint on the sea
      vec3 Hv = normalize(uSun + V);
      float nh = max(dot(N, Hv), 0.0);
      col += sunC * vec3(1.0, 0.94, 0.84) * (pow(nh, 420.0) * 1.6 + pow(nh, 60.0) * 0.07) * water * (1.0 - cloud) * smoothstep(-0.02, 0.22, mu) * uGlint;

      // city lights, with a soft bloom from a blurred mip level
      float nightF = smoothstep(0.1, -0.18, mu);
      vec3 li = toLin(texture2D(uLights, uv).rgb) * 1.15 + toLin(texture2D(uLights, uv, 3.0).rgb) * 1.4;
      col += li * uLightsColor * uLightsAmt * nightF * (1.0 - cloud * 0.8);

      // clouds catch the light a little longer than the ground
      float cl = smoothstep(-uTerm * 1.7, uTerm * 2.6, mu);
      vec3 cloudC = lightC * cl * (0.92 + 0.08 * shade) + uNight * 0.17 * (1.0 - cl);
      col = mix(col, cloudC, cloud);

      // region, borders and the focused country
      float id = idAt(uv);
      vec4 fl = flagsOf(id);
      float inR = fl.r * uRegionT;
      col = mix(col, col * 1.18 + uRegionColor * 0.012, inR * uRegionAmt * land);
      col *= 1.0 - uRegionDim * uRegionT * (1.0 - fl.r) * land;
      float bd = texture2D(uBorders, uv).r;
      col = mix(col, vec3(0.9, 0.94, 1.0) * (0.06 + 0.9 * lit), bd * uBorderAmt * (0.4 + 0.6 * fl.r * uRegionT));
      float landS = smoothstep(0.25, 0.75, land);
      if (uHover > 0.5 && uHoverT > 0.01) {
        float hc = cover(uv, uHover, 1.6) * landS;
        col = mix(col, col * 1.25 + uHi * 0.02, hc * uHoverT * 0.6);
      }
      if (uSel > 0.5 && uSelT > 0.001) {
        float s = cover(uv, uSel, 1.7) * landS;
        float line = 4.0 * s * (1.0 - s);
        col = mix(col, col * (1.3 + 0.5 * uPulse) + uHi * (0.03 + 0.05 * (1.0 - lit) + 0.25 * uPulse), s * uHiFill * uSelT);
        col = mix(col, uHi * (0.55 + 0.9 * lit), clamp(line * uHiLine * uSelT, 0.0, 1.0));
      }

      // aerial perspective towards the limb
      float fres = 1.0 - max(dot(N, V), 0.0);
      float atmLit = smoothstep(-0.36, 0.4, mu);
      vec3 hazeC = mix(uAtmNight, mix(uAtm, vec3(0.62, 0.8, 1.0), 0.32), atmLit) + uTwilight * tw * 0.18;
      col = mix(col, hazeC, clamp(uHaze * pow(fres, 3.0), 0.0, 1.0));
      col += hazeC * 0.06 * pow(fres, 1.6) * atmLit;

      gl_FragColor = vec4(toSrgb(aces(col * uExposure)) * uFade, 1.0);
    }
  `;

  const HALO_VS = /* glsl */ `
    varying vec3 vW;
    void main() { vW = (modelMatrix * vec4(position, 1.0)).xyz; gl_Position = projectionMatrix * viewMatrix * vec4(vW, 1.0); }
  `;
  const HALO_FS = /* glsl */ `
    ${COMMON}
    uniform vec3 uSun, uCam, uAtm, uAtmNight, uTwilight;
    uniform float uAtmAmt, uScaleH, uHaloAmt, uFade, uExposure;
    varying vec3 vW;
    void main() {
      vec3 D = normalize(vW - uCam);
      vec3 Q = uCam - D * dot(uCam, D);          // the ray's closest point to the planet's centre
      float h = length(Q);
      float x = h - 1.0;                         // its altitude, in Earth radii
      if (x <= 0.0) discard;                     // over the disc the earth shader draws the haze itself
      vec3 Qn = Q / h;
      float sm = dot(Qn, uSun);
      float lit = smoothstep(-0.3, 0.38, sm);
      float dens = exp(-x / uScaleH);
      float wide = exp(-x / (uScaleH * 4.2)) * uHaloAmt;
      vec3 c = mix(uAtmNight, uAtm, lit) * (dens * 0.62 + wide);
      c += vec3(0.62, 0.8, 1.0) * pow(dens, 3.0) * lit * 0.3;                // the densest part pales towards white
      float tw = exp(-pow((sm + 0.03) / 0.15, 2.0));
      c += uTwilight * tw * pow(dens, 1.6) * 0.42;                             // a thin warm line along the terminator
      float cs = max(dot(D, uSun), 0.0);
      vec3 fwd = mix(vec3(0.55, 0.72, 1.0), vec3(1.0, 0.62, 0.36), pow(dens, 2.0));
      c += fwd * (pow(cs, 14.0) * 0.55 + pow(cs, 160.0) * 4.0) * (dens + wide * 0.4);
      c *= 1.0 - smoothstep(0.18, 0.29, x);      // gone well before the halo sphere's own edge (r = 1.32)
      gl_FragColor = vec4(toSrgb(aces(c * uAtmAmt * uExposure)) * uFade, 1.0);
    }
  `;

  const FLARE_FS = /* glsl */ `
    ${COMMON}
    uniform vec2 uSunPx, uRes;
    uniform float uVis, uRed, uFlareAmt, uFade;
    varying vec2 vNdc;
    float ghost(vec2 px, vec2 at, float r, float soft) { return smoothstep(r, r * soft, length(px - at) / uRes.y); }
    void main() {
      vec2 px = (vNdc * 0.5 + 0.5) * uRes;
      vec2 d = (px - uSunPx) / uRes.y;
      float r = length(d);
      vec3 sc = mix(vec3(1.0, 0.95, 0.88), vec3(1.0, 0.56, 0.32), uRed);
      float ang = atan(d.y, d.x);
      float rays = pow(abs(cos(ang * 3.0 + 0.4)), 80.0) * exp(-r / 0.07) * 0.22 + pow(abs(cos(ang * 2.0)), 120.0) * exp(-r / 0.16) * 0.12;
      vec3 col = sc * (exp(-r / 0.008) * 2.2 + exp(-r / 0.035) * 0.3 + exp(-r / 0.14) * 0.03 + rays);
      vec2 axis = uRes * 0.5 - uSunPx;
      col += vec3(0.35, 0.75, 1.0) * ghost(px, uSunPx + axis * 0.62, 0.014, 0.55) * 0.03;
      col += vec3(1.0, 0.7, 0.35) * ghost(px, uSunPx + axis * 1.32, 0.045, 0.75) * 0.012;
      col += vec3(0.6, 0.55, 1.0) * ghost(px, uSunPx + axis * 1.7, 0.024, 0.4) * 0.02;
      col *= uVis * uFlareAmt;
      gl_FragColor = vec4(toSrgb(aces(col)) * uFade, 1.0);
    }
  `;

  // limb fade shared by the beams and the glows: what is seen edge-on near the rim fades away
  const BAR_VS = /* glsl */ `
    attribute float aH, aF, aA;
    uniform float uRadius, uBarOpacity;
    uniform vec3 uCam;
    varying float vT, vF, vA;
    varying vec3 vNw, vPos;
    void main() {
      float r = uRadius * (1.0 + aF * 0.7);
      vec4 wp = modelMatrix * instanceMatrix * vec4(position.x * r, position.y * aH, position.z * r, 1.0);
      vec3 base = (modelMatrix * instanceMatrix * vec4(0.0, 0.0, 0.0, 1.0)).xyz;
      float facing = dot(normalize(base), normalize(uCam));
      vNw = normalize(mat3(modelMatrix * instanceMatrix) * normal);
      vT = position.y; vF = aF; vPos = wp.xyz;
      vA = aA * uBarOpacity * smoothstep(0.14, 0.5, facing + aF * 0.3);
      gl_Position = projectionMatrix * viewMatrix * wp;
    }
  `;
  const BAR_FS = /* glsl */ `
    ${COMMON}
    uniform vec3 uCam, uBarColor, uBarTop, uHi;
    uniform float uFade, uBarGlow;
    varying float vT, vF, vA;
    varying vec3 vNw, vPos;
    void main() {
      vec3 V = normalize(uCam - vPos);
      float core = pow(abs(dot(vNw, V)), 1.4);
      vec3 c = mix(uBarColor, uHi, vF) * (0.22 + 0.78 * pow(vT, 1.6)) * (0.35 + 0.65 * core);
      c += mix(uBarTop, uHi, vF) * smoothstep(0.82, 1.0, vT) * 0.6 * uBarGlow;
      gl_FragColor = vec4(c * vA * (0.85 + vF * 0.6) * uFade, 1.0);
    }
  `;
  const TIP_VS = /* glsl */ `
    attribute float aF, aA, aS;
    uniform float uTipSize, uPx, uBarOpacity;
    uniform vec3 uCam;
    varying float vF, vA;
    void main() {
      vec4 mv = modelViewMatrix * vec4(position, 1.0);
      gl_Position = projectionMatrix * mv;
      float facing = dot(normalize(position), normalize(uCam));
      vF = aF; vA = aA * uBarOpacity * smoothstep(0.14, 0.5, facing + aF * 0.3);
      gl_PointSize = uTipSize * aS * (1.0 + aF * 1.2) * uPx;
    }
  `;
  const TIP_FS = /* glsl */ `
    uniform vec3 uBarColor, uBarTop, uHi;
    uniform float uFade, uTipMode;
    varying float vF, vA;
    void main() {
      vec2 p = gl_PointCoord * 2.0 - 1.0;
      float r2 = dot(p, p);
      // mode 0: the bright cap of a beam; mode 1: a soft pool of light on the ground at its foot
      float a = uTipMode < 0.5 ? exp(-r2 * 14.0) * 0.95 + exp(-r2 * 3.5) * 0.18 : exp(-r2 * 4.0) * 0.34 + exp(-r2 * 16.0) * 0.32;
      vec3 c = uTipMode < 0.5 ? mix(uBarTop, uHi, vF) : mix(uBarColor, uHi, vF);
      gl_FragColor = vec4(c * a * vA * uFade, 1.0);
    }
  `;

  // ---------------------------------------------------------------- looks (each layout picks one and may tweak it)
  const LOOKS = {
    // the reference: deep blue sea, green and sand land, white clouds, a light blue rim
    marble: {
      grade: [1.12, 1.06, 1.0, 0.1], land: '#ffffff', sea: '#f2f8ff', sunColor: '#fff8ef', sunPower: 1.55, term: 0.12,
      night: '#3a5794', lightsColor: '#ffcf8a', lightsAmt: 1.1, cloudAmt: 1, cloudShadow: 0.42, glint: 1,
      atm: '#4b8fff', atmNight: '#0a1836', twilight: '#ffa264', haze: 0.85, relief: 5.5, exposure: 1.0,
      atmAmt: 1.0, scaleH: 0.017, haloAmt: 0.32, hi: '#ffffff', hiFill: 0.55, hiLine: 1.0, regionColor: '#ffffff',
      regionAmt: 0.6, regionDim: 0.18, borderAmt: 0.0,
      space: '#000000', milkyColor: '#9fb2d8', milkyAmt: 0.06, sunAmt: 1, sunSize: 0.0095, starAmt: 0.9, flareAmt: 1,
      barColor: '#e4eeff', barTop: '#ffffff', barGlow: 1.0, barRadius: 0.0034, tipSize: 7,
    },
    // dusk: warmer light, a wider twilight, richer city lights
    dusk: {
      grade: [1.05, 1.1, 0.96, 0.6], land: '#fff4e8', sea: '#e8f0ff', sunColor: '#fff0dc', sunPower: 1.45, term: 0.16,
      night: '#40508e', lightsColor: '#ffc070', lightsAmt: 1.5, cloudAmt: 0.92, cloudShadow: 0.45, glint: 1.2,
      atm: '#5a8cff', atmNight: '#141a3a', twilight: '#ff8c4c', haze: 0.8, relief: 6, exposure: 1.0,
      atmAmt: 1.05, scaleH: 0.019, haloAmt: 0.36, hi: '#ffd27a', hiFill: 0.5, hiLine: 1.0, regionColor: '#ffd27a',
      regionAmt: 0.55, regionDim: 0.2, borderAmt: 0.0,
      space: '#000000', milkyColor: '#c8b8d8', milkyAmt: 0.07, sunAmt: 1, sunSize: 0.0095, starAmt: 0.95, flareAmt: 1.1,
      barColor: '#ffe6c4', barTop: '#fff6e6', barGlow: 1.1, barRadius: 0.0034, tipSize: 7,
    },
    // atlas: calmer colours, borders drawn like a map, the region clearly set apart
    atlas: {
      grade: [0.92, 1.02, 1.04, -0.1], land: '#f6f8f6', sea: '#eef4ff', sunColor: '#ffffff', sunPower: 1.5, term: 0.14,
      night: '#3d5a92', lightsColor: '#ffe0b0', lightsAmt: 0.95, cloudAmt: 0.75, cloudShadow: 0.3, glint: 0.8,
      atm: '#6aa2ff', atmNight: '#0e1c3c', twilight: '#ffaa78', haze: 0.9, relief: 5, exposure: 1.02,
      atmAmt: 0.95, scaleH: 0.016, haloAmt: 0.3, hi: '#ffffff', hiFill: 0.6, hiLine: 1.1, regionColor: '#ffffff',
      regionAmt: 0.55, regionDim: 0.3, borderAmt: 0.55,
      space: '#000000', milkyColor: '#a9b9d8', milkyAmt: 0.05, sunAmt: 1, sunSize: 0.0095, starAmt: 0.85, flareAmt: 0.9,
      barColor: '#ffffff', barTop: '#ffffff', barGlow: 0.9, barRadius: 0.003, tipSize: 6.5,
    },
    // cinema: deeper contrast, teal sea and warm land, a brighter rim and sun
    cinema: {
      grade: [1.16, 1.16, 0.98, 0.35], land: '#fff6ea', sea: '#e2f4ff', sunColor: '#fff4e4', sunPower: 1.6, term: 0.11,
      night: '#34508c', lightsColor: '#ffbf6a', lightsAmt: 1.3, cloudAmt: 1, cloudShadow: 0.5, glint: 1.3,
      atm: '#3f8cff', atmNight: '#081634', twilight: '#ff8a52', haze: 0.8, relief: 6.5, exposure: 1.02,
      atmAmt: 1.12, scaleH: 0.018, haloAmt: 0.42, hi: '#ffffff', hiFill: 0.55, hiLine: 1.0, regionColor: '#ffffff',
      regionAmt: 0.6, regionDim: 0.22, borderAmt: 0.0,
      space: '#000000', milkyColor: '#a7b4d4', milkyAmt: 0.08, sunAmt: 1.1, sunSize: 0.0095, starAmt: 1.0, flareAmt: 1.25,
      barColor: '#d9ecff', barTop: '#ffffff', barGlow: 1.2, barRadius: 0.0034, tipSize: 7.5,
    },
  };
  const UNIFORM_OF = {
    grade: 'uGrade', land: 'uLand', sea: 'uSea', sunColor: 'uSunColor', sunPower: 'uSunPower', term: 'uTerm', night: 'uNight', lightsColor: 'uLightsColor',
    lightsAmt: 'uLightsAmt', cloudAmt: 'uCloudAmt', cloudShadow: 'uCloudShadow', glint: 'uGlint', atm: 'uAtm', atmNight: 'uAtmNight', twilight: 'uTwilight',
    haze: 'uHaze', relief: 'uReliefAmt', exposure: 'uExposure', atmAmt: 'uAtmAmt', scaleH: 'uScaleH', haloAmt: 'uHaloAmt', hi: 'uHi', hiFill: 'uHiFill',
    hiLine: 'uHiLine', regionColor: 'uRegionColor', regionAmt: 'uRegionAmt', regionDim: 'uRegionDim', borderAmt: 'uBorderAmt', space: 'uSpace',
    milkyColor: 'uMilkyColor', milkyAmt: 'uMilkyAmt', sunAmt: 'uSunAmt', sunSize: 'uSunSize', starAmt: 'uStarAmt', flareAmt: 'uFlareAmt',
    barColor: 'uBarColor', barTop: 'uBarTop', barGlow: 'uBarGlow', barRadius: 'uRadius', tipSize: 'uTipSize',
  };

  // ---------------------------------------------------------------- textures from data URIs
  function loadTexture(uri, { srgb = false, nearest = false, mips = true, repeat = true } = {}) {
    const tex = new T.Texture();
    tex.colorSpace = T.NoColorSpace; // the shaders decode sRGB themselves
    tex.wrapS = repeat ? T.RepeatWrapping : T.ClampToEdgeWrapping;
    tex.wrapT = T.ClampToEdgeWrapping;
    tex.magFilter = nearest ? T.NearestFilter : T.LinearFilter;
    tex.minFilter = nearest ? T.NearestFilter : mips ? T.LinearMipmapLinearFilter : T.LinearFilter;
    tex.generateMipmaps = !nearest && mips;
    tex.anisotropy = nearest ? 1 : 8;
    const ready = new Promise((resolve) => {
      if (!uri) return resolve(tex);
      const img = new Image();
      img.onload = () => { tex.image = img; tex.needsUpdate = true; resolve(tex); };
      img.onerror = () => resolve(tex);
      img.src = uri;
    });
    tex.ready = ready;
    return tex;
  }
  function solid(r, g, b, a = 255) {
    const t = new T.DataTexture(new Uint8Array([r, g, b, a]), 1, 1, T.RGBAFormat, T.UnsignedByteType);
    t.needsUpdate = true;
    return t;
  }
  function sphereGeometry(segLng, segLat) {
    const pos = [], uv = [], idx = [];
    for (let i = 0; i <= segLat; i++) {
      const lat = 90 - (180 * i) / segLat;
      for (let j = 0; j <= segLng; j++) {
        const lng = -180 + (360 * j) / segLng;
        const v = dirFromLatLng(lat, lng);
        pos.push(v.x, v.y, v.z);
        uv.push(j / segLng, 1 - i / segLat);
      }
    }
    const row = segLng + 1;
    for (let i = 0; i < segLat; i++) for (let j = 0; j < segLng; j++) {
      const a = i * row + j, b = a + 1, c = a + row, d = c + 1;
      if (i > 0) idx.push(a, c, b);
      if (i < segLat - 1) idx.push(b, c, d);
    }
    const g = new T.BufferGeometry();
    g.setAttribute('position', new T.Float32BufferAttribute(pos, 3));
    g.setAttribute('uv', new T.Float32BufferAttribute(uv, 2));
    g.setIndex(idx);
    return g;
  }

  // ---------------------------------------------------------------- the globe
  class EarthGlobe {
    constructor(container, opts) {
      this.opts = Object.assign({ look: 'marble', fov: 30, maxPixelRatio: 2, barMax: 0.17, barMin: 0.02, quality: 'auto' }, opts);
      this.container = container;
      this.data = opts.data;
      this.listeners = {};
      this.time = 0;
      this.idleTime = 0;
      this.frame = { x: 0.5, y: 0.5, size: 0.8 };
      this.frameTo = null;
      this.stageRect = null;
      this.tweens = [];
      this.focusCode = null;
      this.hoverCode = null;
      this.dragging = false;
      this.clockOffset = 0;          // ms added to the wall clock (for demos and screenshots)
      this.clockRate = 1;            // 1 = real time
      this._clockBase = Date.now();
      this._perfBase = performance.now();
      const q = new URLSearchParams(location.search);
      if (q.get('t')) { const t = Date.parse(q.get('t')); if (!Number.isNaN(t)) this.clockOffset = t - Date.now(); }
      if (q.get('rate')) this.clockRate = Number(q.get('rate')) || 1;
      this._initRenderer();
      this._initScene();
      this._initCamera();
      this._initInput();
      this.setLook(this.opts.look, { duration: 0 });
      this._loop = this._loop.bind(this);
      this._last = performance.now();
      this._perf = { acc: 0, n: 0 };
      this.ready = Promise.all(this._loading).then(() => this.emit('ready'));
      requestAnimationFrame(this._loop);
    }

    // ---------- setup
    _initRenderer() {
      const r = (this.renderer = new T.WebGLRenderer({ antialias: true, alpha: false, powerPreference: 'high-performance' }));
      this.pixelRatio = Math.min(window.devicePixelRatio || 1, this.opts.maxPixelRatio);
      r.setPixelRatio(this.pixelRatio);
      r.outputColorSpace = T.SRGBColorSpace;
      r.setClearColor(0x000000, 1);
      r.domElement.className = 'gg-canvas';
      this.container.appendChild(r.domElement);
      this._resize = this._resize.bind(this);
      window.addEventListener('resize', this._resize);
    }

    _initScene() {
      const E = window.CP_EARTH || {};
      const d = this.data;
      this.scene = new T.Scene();
      this.maxCh = d.countries.reduce((m, c) => Math.max(m, c.ch), 1);
      this.byCode = new Map(d.countries.map((c, i) => [c.c, Object.assign(c, { index: i })]));
      this.featureIso = E.idIso || [];
      this.idByCode = new Map();
      this.featureIso.forEach((iso, i) => { if (!this.idByCode.has(iso)) this.idByCode.set(iso, i + 1); });

      // textures
      this._loading = [];
      const tex = (key, o) => { const t = loadTexture(E[key], o); this._loading.push(t.ready); return t; };
      this.tex = {
        day: tex('day'), lights: tex('lights'), clouds: tex('clouds'), water: tex('water'), relief: tex('relief'),
        ids: tex('ids', { nearest: true }), borders: tex('borders'), milky: tex('milkyway', { mips: false }),
      };
      // country id map on the CPU, for picking
      this.idMap = null;
      this.tex.ids.ready.then((t) => {
        const img = t.image;
        if (!img || !img.width) return;
        const cv = document.createElement('canvas'); cv.width = img.width; cv.height = img.height;
        const x = cv.getContext('2d', { willReadFrequently: true });
        x.drawImage(img, 0, 0);
        const px = x.getImageData(0, 0, img.width, img.height).data;
        const m = new Uint8Array(img.width * img.height);
        for (let i = 0; i < m.length; i++) m[i] = px[i * 4];
        this.idMap = m; this.idW = img.width; this.idH = img.height;
      });
      // per-feature flags: R = in the focused region, G = has channels
      this.flagData = new Uint8Array(256 * 4);
      this.featureIso.forEach((iso, i) => { this.flagData[(i + 1) * 4 + 1] = this.byCode.has(iso) ? 255 : 0; });
      this.flagTex = new T.DataTexture(this.flagData, 256, 1, T.RGBAFormat, T.UnsignedByteType);
      this.flagTex.magFilter = this.flagTex.minFilter = T.NearestFilter;
      this.flagTex.needsUpdate = true;

      const V3 = () => new T.Vector3(), C = () => new T.Color();
      const U = (this.U = {
        uSun: { value: new T.Vector3(0, 0, 1) }, uCam: { value: V3() }, uGmst: { value: 0 }, uTime: { value: 0 }, uFade: { value: 0 },
        uInvVP: { value: new T.Matrix4() }, uExposure: { value: 1 },
        // sky
        uSpace: { value: C() }, uMilky: { value: this.tex.milky }, uMilkyColor: { value: C() }, uMilkyAmt: { value: 0.06 }, uSunAmt: { value: 1 }, uSunSize: { value: 0.0095 },
        uStarScale: { value: 1 }, uStarAmt: { value: 0.85 },
        // earth
        uDay: { value: this.tex.day }, uLights: { value: this.tex.lights }, uClouds: { value: this.tex.clouds }, uWater: { value: this.tex.water },
        uReliefMap: { value: this.tex.relief }, uIds: { value: this.tex.ids }, uBorders: { value: this.tex.borders }, uFlags: { value: this.flagTex },
        uTexel: { value: new T.Vector2(1 / 4096, 1 / 2048) }, uCloudShift: { value: 0 },
        uGrade: { value: new T.Vector4(1, 1, 1, 0) }, uLand: { value: C() }, uSea: { value: C() }, uSunColor: { value: C() }, uNight: { value: C() },
        uLightsColor: { value: C() }, uAtm: { value: C() }, uAtmNight: { value: C() }, uTwilight: { value: C() }, uHi: { value: C() }, uRegionColor: { value: C() },
        uSunPower: { value: 1.5 }, uTerm: { value: 0.12 }, uLightsAmt: { value: 1 }, uCloudAmt: { value: 1 }, uCloudShadow: { value: 0.4 }, uGlint: { value: 1 },
        uHaze: { value: 0.85 }, uReliefAmt: { value: 5 },
        uSel: { value: 0 }, uSelT: { value: 0 }, uHover: { value: 0 }, uHoverT: { value: 0 }, uHiFill: { value: 0.5 }, uHiLine: { value: 1 }, uPulse: { value: 0 },
        uBorderAmt: { value: 0 }, uRegionAmt: { value: 0.6 }, uRegionDim: { value: 0.2 }, uRegionT: { value: 0 },
        // halo, flare
        uAtmAmt: { value: 1 }, uScaleH: { value: 0.018 }, uHaloAmt: { value: 0.45 },
        uSunPx: { value: new T.Vector2() }, uRes: { value: new T.Vector2(1, 1) }, uVis: { value: 0 }, uRed: { value: 0 }, uFlareAmt: { value: 1 },
        // bars
        uBarColor: { value: C() }, uBarTop: { value: C() }, uBarGlow: { value: 1 }, uRadius: { value: 0.0042 }, uBarOpacity: { value: 1 }, uTipSize: { value: 7 }, uPx: { value: 1 },
      });
      const mat = (vs, fs, extra = {}) => new T.ShaderMaterial(Object.assign({ uniforms: U, vertexShader: vs, fragmentShader: fs }, extra));
      const add = { blending: T.CustomBlending, blendSrc: T.OneFactor, blendDst: T.OneFactor, blendEquation: T.AddEquation, transparent: true };
      const premult = { blending: T.CustomBlending, blendSrc: T.OneFactor, blendDst: T.OneMinusSrcAlphaFactor, blendEquation: T.AddEquation, transparent: true };

      const tri = new T.BufferGeometry();
      tri.setAttribute('position', new T.Float32BufferAttribute([-1, -1, 0, 3, -1, 0, -1, 3, 0], 3));
      this.sky = new T.Mesh(tri, mat(FULL_VS, SKY_FS, { depthTest: false, depthWrite: false }));
      this.sky.frustumCulled = false; this.sky.renderOrder = 0;
      this.scene.add(this.sky);

      // stars
      const S = window.CP_EARTH && CP_EARTH.stars ? CP_EARTH.stars : [];
      const sp = new Float32Array(S.length * 3), sm = new Float32Array(S.length), sc = new Float32Array(S.length * 3);
      const v = new T.Vector3();
      S.forEach(([ra, dec, m, bv], i) => {
        dirFromLatLng(dec, ra, v); sp.set([v.x, v.y, v.z], i * 3); sm[i] = m;
        sc.set(bvToRgb(bv), i * 3);
      });
      const sg = new T.BufferGeometry();
      sg.setAttribute('position', new T.Float32BufferAttribute(sp, 3));
      sg.setAttribute('aMag', new T.Float32BufferAttribute(sm, 1));
      sg.setAttribute('aCol', new T.Float32BufferAttribute(sc, 3));
      this.stars = new T.Points(sg, mat(STAR_VS, STAR_FS, Object.assign({ depthTest: false, depthWrite: false }, add)));
      this.stars.frustumCulled = false; this.stars.renderOrder = 1;
      this.scene.add(this.stars);

      // earth
      this.earth = new T.Mesh(sphereGeometry(384, 192), mat(EARTH_VS, EARTH_FS, { depthTest: true, depthWrite: true }));
      this.earth.renderOrder = 2;
      this.scene.add(this.earth);

      this._initBars(premult, add);

      // halo and flare
      this.halo = new T.Mesh(new T.SphereGeometry(1.32, 128, 64), mat(HALO_VS, HALO_FS, Object.assign({ depthTest: false, depthWrite: false }, add)));
      this.halo.renderOrder = 6;
      this.scene.add(this.halo);
      this.flare = new T.Mesh(tri, mat(FULL_VS, FLARE_FS, Object.assign({ depthTest: false, depthWrite: false }, add)));
      this.flare.frustumCulled = false; this.flare.renderOrder = 7;
      this.scene.add(this.flare);
    }

    _initBars(premult, add) {
      const list = this.data.countries;
      const n = list.length;
      const g = new T.CylinderGeometry(1, 1, 1, 14, 1, false);
      g.translate(0, 0.5, 0);
      const aH = new Float32Array(n), aF = new Float32Array(n), aA = new Float32Array(n).fill(1);
      this.barTarget = new Float32Array(n);
      this.barGrow = new Float32Array(n).fill(1);
      this.barDelay = new Float32Array(n);
      this.barFocus = new Float32Array(n);
      this.barFocusTarget = new Float32Array(n);
      this.barAlpha = new Float32Array(n).fill(1);
      this.barAlphaTarget = new Float32Array(n).fill(1);
      const bars = (this.bars = new T.InstancedMesh(g, null, n));
      const m4 = new T.Matrix4(), q = new T.Quaternion(), up = new T.Vector3(0, 1, 0), pos = new T.Vector3(), s = new T.Vector3(1, 1, 1), dir = new T.Vector3();
      this.barDirs = [];
      list.forEach((c, i) => {
        dirFromLatLng(c.lat, c.lng, dir);
        this.barDirs.push(dir.clone());
        q.setFromUnitVectors(up, dir);
        pos.copy(dir).multiplyScalar(0.9995);
        m4.compose(pos, q, s);
        bars.setMatrixAt(i, m4);
        const v = Math.sqrt(c.ch / this.maxCh);
        this.barTarget[i] = this.opts.barMin + (this.opts.barMax - this.opts.barMin) * v;
        aH[i] = this.barTarget[i];
      });
      this.aH = new T.InstancedBufferAttribute(aH, 1); this.aH.setUsage(35048);
      this.aF = new T.InstancedBufferAttribute(aF, 1); this.aF.setUsage(35048);
      this.aA = new T.InstancedBufferAttribute(aA, 1); this.aA.setUsage(35048);
      g.setAttribute('aH', this.aH); g.setAttribute('aF', this.aF); g.setAttribute('aA', this.aA);
      bars.material = new T.ShaderMaterial(Object.assign({ uniforms: this.U, vertexShader: BAR_VS, fragmentShader: BAR_FS, depthTest: true, depthWrite: false }, add));
      bars.renderOrder = 4; bars.frustumCulled = false;
      this.scene.add(bars);
      const tg = new T.BufferGeometry();
      this.tipPos = new T.Float32BufferAttribute(new Float32Array(n * 3), 3); this.tipPos.setUsage(35048);
      this.tipF = new T.Float32BufferAttribute(new Float32Array(n), 1); this.tipF.setUsage(35048);
      this.tipA = new T.Float32BufferAttribute(new Float32Array(n).fill(1), 1); this.tipA.setUsage(35048);
      const tipS = new Float32Array(n).fill(1);
      tg.setAttribute('position', this.tipPos); tg.setAttribute('aF', this.tipF); tg.setAttribute('aA', this.tipA); tg.setAttribute('aS', new T.Float32BufferAttribute(tipS, 1));
      const tipMat = (mode) => new T.ShaderMaterial(Object.assign({
        uniforms: Object.assign({}, this.U, { uTipMode: { value: mode } }), vertexShader: TIP_VS, fragmentShader: TIP_FS, depthTest: true, depthWrite: false,
      }, add));
      this.tips = new T.Points(tg, tipMat(0));
      this.tips.renderOrder = 5; this.tips.frustumCulled = false;
      this.scene.add(this.tips);
      // pools of light on the ground, sized by the channel count
      const fg = new T.BufferGeometry();
      const fp = new Float32Array(n * 3), fs = new Float32Array(n);
      list.forEach((c, i) => {
        const d = this.barDirs[i];
        fp.set([d.x * 1.0015, d.y * 1.0015, d.z * 1.0015], i * 3);
        fs[i] = 1.4 + 3.2 * Math.sqrt(c.ch / this.maxCh);
      });
      fg.setAttribute('position', new T.Float32BufferAttribute(fp, 3));
      fg.setAttribute('aF', this.tipF); fg.setAttribute('aA', this.tipA); fg.setAttribute('aS', new T.Float32BufferAttribute(fs, 1));
      this.feet = new T.Points(fg, tipMat(1));
      this.feet.renderOrder = 3; this.feet.frustumCulled = false;
      this.scene.add(this.feet);
      this._updateTips();
    }

    _initCamera() {
      this.camera = new T.PerspectiveCamera(this.opts.fov, 1, 0.1, 400);
      this.camDir = new T.Vector3(0, 0.3, 1).normalize();
      this.camTarget = this.camDir.clone();
      this.camVel = new T.Vector3();
      this.dist = 5; this.distVel = 0; this.distK = 1; this.baseDist = 5;
      this.camUp = new T.Vector3(0, 1, 0);
      this.maxSpeed = 2.2;
      this.stiffness = 9;
      this.tilt = 0;
      this._resize();
    }

    _initInput() {
      const el = this.renderer.domElement;
      let lastX = 0, lastY = 0, moved = 0, downT = 0;
      el.addEventListener('pointerdown', (e) => {
        this.dragging = true; moved = 0; downT = performance.now();
        lastX = e.clientX; lastY = e.clientY; el.setPointerCapture(e.pointerId);
        this.camVel.set(0, 0, 0); this.idleTime = 0;
        this.emit('interact');
      });
      el.addEventListener('pointermove', (e) => {
        if (this.dragging) {
          const dx = e.clientX - lastX, dy = e.clientY - lastY;
          lastX = e.clientX; lastY = e.clientY; moved += Math.abs(dx) + Math.abs(dy);
          const k = 2.0 / (this.frame.size * this._stage().height);
          this._rotateCam(-dx * k, dy * k);
          this._dragVel = { x: -dx * k * 60, y: dy * k * 60 };
        } else {
          const code = this.pickAt(e.clientX, e.clientY);
          if (code !== this.hoverCode) { this.setHover(code); this.emit('hover', code); }
          el.style.cursor = code ? 'pointer' : 'grab';
        }
      });
      const end = (e) => {
        if (!this.dragging) return;
        this.dragging = false;
        if (moved < 6 && performance.now() - downT < 400) {
          const code = this.pickAt(e.clientX, e.clientY);
          if (code) this.emit('pick', code);
        } else if (this._dragVel) this._inertia = { x: this._dragVel.x, y: this._dragVel.y };
        this._dragVel = null;
      };
      el.addEventListener('pointerup', end);
      el.addEventListener('pointercancel', end);
      el.addEventListener('pointerleave', () => { if (!this.dragging && this.hoverCode) { this.setHover(null); this.emit('hover', null); } });
    }

    _rotateCam(yaw, pitch) {
      const up = new T.Vector3(0, 1, 0);
      this.camDir.applyAxisAngle(up, yaw);
      const right = new T.Vector3().crossVectors(up, this.camDir).normalize();
      const nd = this.camDir.clone().applyAxisAngle(right, -pitch);
      if (Math.abs(nd.y) < 0.94) this.camDir.copy(nd);
      this.camDir.normalize();
      this.camTarget.copy(this.camDir);
    }

    _resize() {
      const w = this.container.clientWidth || window.innerWidth, h = this.container.clientHeight || window.innerHeight;
      this.W = w; this.H = h;
      this.renderer.setSize(w, h, false);
      this.renderer.domElement.style.width = w + 'px';
      this.renderer.domElement.style.height = h + 'px';
      this.camera.aspect = w / h;
      this.U.uRes.value.set(w * this.pixelRatio, h * this.pixelRatio);
      this._applyFrame();
    }

    // ---------- public API
    on(ev, fn) { (this.listeners[ev] ??= []).push(fn); return this; }
    emit(ev, ...a) { (this.listeners[ev] || []).forEach((f) => f(...a)); }
    /** The 16:9 board in CSS px; frame coordinates are fractions of it. */
    setStage(rect) { this.stageRect = rect; this._applyFrame(); }

    /** Apply a look (name or object), optionally blended over `duration` ms. */
    setLook(look, { duration = 900 } = {}) {
      const L = typeof look === 'string' ? LOOKS[look] : look;
      if (!L) return;
      if (typeof look === 'string') this.lookName = look;
      const from = {}, to = {};
      for (const [k, v] of Object.entries(L)) {
        const u = this.U[UNIFORM_OF[k]];
        if (!u) continue;
        if (typeof v === 'string') { from[k] = u.value.clone(); to[k] = new T.Color(v); }
        else if (Array.isArray(v)) { from[k] = u.value.clone(); to[k] = new T.Vector4(...v); }
        else { from[k] = u.value; to[k] = v; }
      }
      const apply = (t) => {
        for (const k of Object.keys(to)) {
          const u = this.U[UNIFORM_OF[k]];
          if (to[k].isColor) u.value.copy(from[k]).lerp(to[k], t);
          else if (to[k].isVector4) u.value.copy(from[k]).lerp(to[k], t);
          else u.value = mix(from[k], to[k], t);
        }
      };
      if (duration <= 0) apply(1); else this.tween(duration, apply, ease.inOutCubic);
    }
    tweak(values, opts) { this.setLook(values, opts); }

    /** Place the globe: x, y = centre as a fraction of the stage, size = diameter / stage height. */
    setFrame(f, { duration = 1100, easeFn = ease.inOutCubic } = {}) {
      const to = Object.assign({}, this.frame, f);
      if (duration <= 0) { this.frame = to; this.frameTo = null; this._applyFrame(); return; }
      this.frameFrom = Object.assign({}, this.frame); this.frameTo = to; this.frameT = 0; this.frameDur = duration / 1000; this.frameEase = easeFn;
    }
    _stage() { return this.stageRect || { left: 0, top: 0, width: this.W, height: this.H }; }
    _applyFrame() {
      if (!this.camera) return;
      const st = this._stage(), f = this.frame;
      const cx = st.left + f.x * st.width, cy = st.top + f.y * st.height;
      const ndcR = (f.size * st.height) / this.H;
      const alpha = Math.atan(ndcR * Math.tan((this.camera.fov * DEG) / 2));
      this.baseDist = 1 / Math.sin(alpha);
      this.camera.setViewOffset(this.W, this.H, this.W / 2 - cx, this.H / 2 - cy, this.W, this.H);
      this.camera.updateProjectionMatrix();
      // stars and bar tips are sized for a 2160-px-high board
      this.U.uStarScale.value = Math.max(0.7, (st.height * this.pixelRatio) / 2160) * 1.0;
      this.U.uPx.value = Math.max(0.6, (st.height * this.pixelRatio) / 2160);
    }

    /** Fly to a country (great-circle spring). */
    focus(code, { immediate = false, latOffset = 0, lngOffset = 0 } = {}) {
      const c = this.byCode.get(code);
      if (!c) return;
      this._inertia = null;
      dirFromLatLng(clamp(c.lat - this.tilt + latOffset, -68, 70), c.lng + lngOffset, this.camTarget);
      if (immediate) { this.camDir.copy(this.camTarget); this.camVel.set(0, 0, 0); }
      this.idleTime = 0;
    }
    /** Fly to the middle of a group of countries (a region). */
    focusCodes(codes, { immediate = false, latOffset = 0 } = {}) {
      const v = new T.Vector3();
      for (const code of codes) { const c = this.byCode.get(code); if (c) v.addScaledVector(this.barDirs[c.index], 0.4 + Math.sqrt(c.ch / this.maxCh)); }
      if (v.lengthSq() < 1e-8) return;
      const { lat, lng } = latLngFromDir(v.normalize());
      dirFromLatLng(clamp(lat + latOffset, -60, 62), lng, this.camTarget);
      this._inertia = null;
      if (immediate) { this.camDir.copy(this.camTarget); this.camVel.set(0, 0, 0); }
    }

    /** Highlight a country: fill, outline, a short pulse, its bar. */
    select(code, { pulse = true } = {}) {
      if (this.focusCode === code) return;
      const U = this.U;
      this.focusCode = code;
      const id = code ? this.idByCode.get(code) || 0 : 0;
      U.uSel.value = id; U.uSelT.value = 0;
      if (this._selTween) this._selTween.cancelled = true;
      if (this._pulseTween) { this._pulseTween.cancelled = true; U.uPulse.value = 0; }
      this._selTween = this.tween(700, (t) => { U.uSelT.value = t; }, ease.outCubic);
      if (pulse && id) this._pulseTween = this.tween(1400, (t) => { U.uPulse.value = Math.sin(Math.PI * Math.min(1, t * 1.6)) * (1 - t) * 1.4; }, (t) => t);
      this.barFocusTarget.fill(0);
      const c = code ? this.byCode.get(code) : null;
      if (c) this.barFocusTarget[c.index] = 1;
    }
    setHover(code) {
      this.hoverCode = code;
      const id = code ? this.idByCode.get(code) || 0 : 0;
      if (id) { this.U.uHover.value = id; this._hoverTarget = 1; } else this._hoverTarget = 0;
    }
    /** Light up a region (array of codes or a predicate on countries); null clears it. */
    setRegion(sel, { duration = 700 } = {}) {
      const fn = !sel ? null : Array.isArray(sel) ? ((set) => (c) => set.has(c.c))(new Set(sel)) : sel;
      for (let i = 0; i < this.featureIso.length; i++) {
        const c = this.byCode.get(this.featureIso[i]);
        this.flagData[(i + 1) * 4] = fn && c && fn(c) ? 255 : 0;
      }
      this.flagTex.needsUpdate = true;
      const from = this.U.uRegionT.value, to = fn ? 1 : 0;
      if (this._regionTween) this._regionTween.cancelled = true;
      this.U.uRegionT.value = fn ? Math.min(from, 0.35) : from;
      const a = this.U.uRegionT.value;
      this._regionTween = this.tween(duration, (t) => { this.U.uRegionT.value = mix(a, to, t); }, ease.inOutCubic);
    }
    /** Show only some bars; others fade to a whisper. */
    setBarFilter(fn) { this.data.countries.forEach((c, i) => { this.barAlphaTarget[i] = !fn || fn(c) ? 1 : 0.1; }); }
    setBarsVisible(v, { duration = 600 } = {}) {
      const from = this.U.uBarOpacity.value, to = v ? 1 : 0;
      this.tween(duration, (t) => { this.U.uBarOpacity.value = mix(from, to, t); }, ease.inOutCubic);
    }
    zoom(k, { duration = 1200 } = {}) {
      const from = this.distK;
      this.tween(duration, (t) => { this.distK = mix(from, k, t); }, ease.inOutCubic);
    }
    /** Intro: the planet fades in from the dark while the camera drifts in to its target, the light columns rise in a wave from `code`. */
    intro(code, { duration = 3200 } = {}) {
      const c = this.byCode.get(code) || this.data.countries[0];
      const t = latLngFromDir(this.camTarget);
      dirFromLatLng(clamp(t.lat + 6, -70, 70), t.lng - 38, this.camDir);
      this.camVel.set(0, 0, 0);
      this.distK = 1.35; this.dist = this.baseDist * 1.35;
      this.zoom(1, { duration: duration * 1.05 });
      const center = dirFromLatLng(c.lat, c.lng);
      this.data.countries.forEach((k, i) => {
        const a = Math.acos(clamp(this.barDirs[i].dot(center), -1, 1));
        this.barDelay[i] = 0.9 + a * 0.5 + Math.random() * 0.1;
        this.barGrow[i] = 0;
      });
      this._introStart = this.time;
      this.U.uFade.value = 0;
      this.tween(1600, (k) => { this.U.uFade.value = k; }, ease.inOutSine);
    }

    /** Screen position (CSS px) of a country's bar top. */
    project(code, alt = null) {
      const c = this.byCode.get(code);
      if (!c) return null;
      const i = c.index;
      const h = alt != null ? alt : this.aH.array[i];
      const p = this.barDirs[i].clone().multiplyScalar(1 + h);
      const facing = this.barDirs[i].dot(this.camera.position.clone().normalize());
      p.project(this.camera);
      return { x: (p.x * 0.5 + 0.5) * this.W, y: (-p.y * 0.5 + 0.5) * this.H, visible: facing > 0.08, facing, depth: p.z };
    }
    /** Screen position (CSS px) of a point on the surface. */
    projectLatLng(lat, lng) {
      const d = dirFromLatLng(lat, lng);
      const facing = d.dot(this.camera.position.clone().normalize());
      d.project(this.camera);
      return { x: (d.x * 0.5 + 0.5) * this.W, y: (-d.y * 0.5 + 0.5) * this.H, facing };
    }
    /** The globe's disc on screen (CSS px): centre and radius. */
    disc() {
      const c = new T.Vector3(0, 0, 0).project(this.camera);
      const r = (Math.tan(Math.asin(clamp(1 / this.dist, -1, 1))) / Math.tan((this.camera.fov * DEG) / 2)) * (this.H / 2);
      return { x: (c.x * 0.5 + 0.5) * this.W, y: (-c.y * 0.5 + 0.5) * this.H, r };
    }

    /** Country under a screen point: bars first, then the land. */
    pickAt(x, y) {
      const rect = this.renderer.domElement.getBoundingClientRect();
      const nx = ((x - rect.left) / rect.width) * 2 - 1, ny = -((y - rect.top) / rect.height) * 2 + 1;
      let best = null, bestD = 18;
      const camN = this.camera.position.clone().normalize();
      const a = new T.Vector3(), b = new T.Vector3();
      this.data.countries.forEach((c, i) => {
        if (this.barDirs[i].dot(camN) < 0.05 || this.barAlpha[i] < 0.5) return;
        a.copy(this.barDirs[i]).project(this.camera);
        b.copy(this.barDirs[i]).multiplyScalar(1 + this.aH.array[i]).project(this.camera);
        const ax = (a.x * 0.5 + 0.5) * rect.width, ay = (-a.y * 0.5 + 0.5) * rect.height, bx = (b.x * 0.5 + 0.5) * rect.width, by = (-b.y * 0.5 + 0.5) * rect.height;
        const px = x - rect.left, py = y - rect.top, vx = bx - ax, vy = by - ay, l2 = vx * vx + vy * vy || 1;
        const t = clamp(((px - ax) * vx + (py - ay) * vy) / l2, 0, 1);
        const dd = Math.hypot(px - (ax + vx * t), py - (ay + vy * t));
        if (dd < bestD) { bestD = dd; best = c.c; }
      });
      if (best) return best;
      if (!this.idMap) return null;
      const o = this.camera.position.clone();
      const dir = new T.Vector3(nx, ny, 0.5).unproject(this.camera).sub(o).normalize();
      const bq = o.dot(dir), cq = o.lengthSq() - 1, disc = bq * bq - cq;
      if (disc < 0) return null;
      const p = o.add(dir.multiplyScalar(-bq - Math.sqrt(disc))).normalize();
      const { lat, lng } = latLngFromDir(p);
      const px = Math.min(this.idW - 1, Math.floor((lng / 360 + 0.5) * this.idW)), py = Math.min(this.idH - 1, Math.floor((0.5 - lat / 180) * this.idH));
      const id = this.idMap[py * this.idW + px];
      if (!id) return null;
      const iso = this.featureIso[id - 1];
      return this.byCode.has(iso) ? iso : null;
    }

    /** D-pad on the globe: the best country in a direction (north up, east right on the surface). */
    neighbor(code, dir, { filter } = {}) {
      const c0 = this.byCode.get(code);
      if (!c0) return null;
      const n = this.barDirs[c0.index];
      const up = new T.Vector3(0, 1, 0).addScaledVector(n, -n.y);
      if (up.lengthSq() < 1e-6) { up.setFromMatrixColumn(this.camera.matrixWorld, 1); up.addScaledVector(n, -up.dot(n)); }
      up.normalize();
      const right = new T.Vector3().crossVectors(up, n).normalize();
      const view = this.camTarget.clone().normalize();
      const dv = { left: [-1, 0], right: [1, 0], up: [0, 1], down: [0, -1] }[dir];
      const v = new T.Vector3();
      let best = null, bestScore = Infinity;
      for (const c of this.data.countries) {
        if (c.c === code || (filter && !filter(c))) continue;
        const d0 = this.barDirs[c.index];
        if (d0.dot(view) < 0.2) continue;
        const d = Math.acos(clamp(d0.dot(n), -1, 1));
        if (d < 0.004 || d > 0.85) continue;
        v.copy(d0).addScaledVector(n, -d0.dot(n));
        const len = v.length();
        if (len < 1e-6) continue;
        const x = (v.dot(right) / len) * d, y = (v.dot(up) / len) * d;
        const cos = (x * dv[0] + y * dv[1]) / d;
        if (cos < 0.5) continue;
        const off = Math.abs(x * dv[1] - y * dv[0]);
        const score = d + off * 1.6 - Math.sqrt(c.ch) * 0.0024;
        if (score < bestScore) { bestScore = score; best = c.c; }
      }
      return best;
    }

    /** Clock used for the sun and the stars (ms since 1970). */
    now() { return this._clockBase + this.clockOffset + (performance.now() - this._perfBase) * this.clockRate; }
    setClock(ms) { this.clockOffset = ms - Date.now(); this._clockBase = Date.now(); this._perfBase = performance.now(); }
    sun() { return sunAt(this.now()); }

    tween(durationMs, fn, easeFn = ease.inOutCubic, done) {
      const tw = { t: 0, d: Math.max(1e-3, durationMs / 1000), fn, easeFn, done };
      this.tweens.push(tw);
      return tw;
    }

    // ---------- frame loop
    _loop(now) {
      requestAnimationFrame(this._loop);
      if (document.hidden) { this._last = now; return; }
      const dt = Math.min(0.05, (now - this._last) / 1000);
      this._last = now;
      this._tick(dt);
      this.renderer.render(this.scene, this.camera);
      this._adaptQuality(dt);
    }

    _tick(dt) {
      this.time += dt;
      this.idleTime += dt;
      const U = this.U;
      U.uTime.value = this.time;
      for (let i = this.tweens.length - 1; i >= 0; i--) {
        const tw = this.tweens[i];
        if (tw.cancelled) { this.tweens.splice(i, 1); continue; }
        tw.t += dt;
        const k = clamp(tw.t / tw.d, 0, 1);
        tw.fn(tw.easeFn(k));
        if (k >= 1) { this.tweens.splice(i, 1); tw.done && tw.done(); }
      }
      if (this.frameTo) {
        this.frameT = Math.min(1, this.frameT + dt / this.frameDur);
        const k = this.frameEase(this.frameT);
        for (const key of ['x', 'y', 'size']) this.frame[key] = mix(this.frameFrom[key], this.frameTo[key], k);
        this._applyFrame();
        if (this.frameT >= 1) this.frameTo = null;
      }
      this._updateCamera(dt);
      this._updateSky();
      this._updateBars(dt);
      U.uHoverT.value += ((this._hoverTarget || 0) - U.uHoverT.value) * Math.min(1, dt * 10);
      U.uCloudShift.value = (this.time * 0.00011) % 1;
      this.emit('frame', dt);
    }

    _updateCamera(dt) {
      if (this._inertia && !this.dragging) {
        this._rotateCam(this._inertia.x * dt, this._inertia.y * dt);
        const damp = Math.exp(-dt * 3.2);
        this._inertia.x *= damp; this._inertia.y *= damp;
        if (Math.abs(this._inertia.x) + Math.abs(this._inertia.y) < 0.002) this._inertia = null;
      }
      let angle = 0;
      if (!this.dragging) {
        const axis = new T.Vector3().crossVectors(this.camDir, this.camTarget);
        const s = axis.length(), c = this.camDir.dot(this.camTarget);
        angle = Math.atan2(s, c);
        if (s > 1e-6) axis.multiplyScalar(1 / s);
        const k = this.stiffness, damping = 2 * Math.sqrt(k);
        const acc = axis.multiplyScalar(angle * k).sub(this.camVel.clone().multiplyScalar(damping));
        this.camVel.addScaledVector(acc, dt);
        this.camVel.addScaledVector(this.camDir, -this.camVel.dot(this.camDir));
        const sp = this.camVel.length();
        if (sp > this.maxSpeed) this.camVel.multiplyScalar(this.maxSpeed / sp);
        const w = this.camVel.length();
        if (w > 1e-7) this.camDir.applyAxisAngle(this.camVel.clone().normalize(), w * dt).normalize();
        if (Math.abs(this.camDir.y) > 0.93) { this.camDir.y = Math.sign(this.camDir.y) * 0.93; this.camDir.normalize(); }
      }
      this.flightAngle = angle;
      const hump = 1 + 0.16 * Math.pow(clamp(angle / 1.6, 0, 1), 0.8);
      const goal = this.baseDist * this.distK * hump;
      const kd = 8, dd = 2 * Math.sqrt(kd);
      this.distVel += ((goal - this.dist) * kd - this.distVel * dd) * dt;
      this.dist += this.distVel * dt;
      this.camera.position.copy(this.camDir).multiplyScalar(this.dist);
      const wantUp = (this._wantUp ??= new T.Vector3()).set(0, 1, 0).addScaledVector(this.camDir, -this.camDir.y);
      if (wantUp.lengthSq() > 1e-6) { wantUp.normalize(); this.camUp.lerp(wantUp, Math.min(1, dt * 4)).normalize(); }
      this.camera.up.copy(this.camUp);
      this.camera.lookAt(0, 0, 0);
      this.camera.updateMatrixWorld();
      this.U.uCam.value.copy(this.camera.position);
    }

    _updateSky() {
      const U = this.U;
      const s = sunAt(this.now());
      this.sunInfo = s;
      dirFromLatLng(s.lat, s.lng, U.uSun.value);
      U.uGmst.value = s.gmst;
      const vp = new T.Matrix4().multiplyMatrices(this.camera.projectionMatrix, this.camera.matrixWorldInverse);
      U.uInvVP.value.copy(vp).invert();
      // the sun on screen, and how much of it the planet hides
      const S = U.uSun.value;
      const cam = this.camera.position;
      const fwd = new T.Vector3(); this.camera.getWorldDirection(fwd);
      const p = cam.clone().addScaledVector(S, 60).project(this.camera);
      U.uSunPx.value.set((p.x * 0.5 + 0.5) * U.uRes.value.x, (p.y * 0.5 + 0.5) * U.uRes.value.y);
      const toEarth = cam.clone().multiplyScalar(-1).normalize();
      const sep = Math.acos(clamp(S.dot(toEarth), -1, 1));
      const rho = Math.asin(clamp(1 / cam.length(), -1, 1));
      const sr = U.uSunSize.value;
      const inFront = fwd.dot(S) > 0.05 ? 1 : 0;
      U.uVis.value = inFront * clamp((sep - (rho - sr)) / (sr * 2.4), 0, 1);
      U.uRed.value = 1 - clamp((sep - rho) / 0.05, 0, 1);
    }

    _updateBars(dt) {
      const n = this.data.countries.length;
      const aH = this.aH.array, aF = this.aF.array, aA = this.aA.array, tF = this.tipF.array, tA = this.tipA.array;
      const intro = this._introStart != null ? this.time - this._introStart : 99;
      const kf = Math.min(1, dt * 7);
      for (let i = 0; i < n; i++) {
        let g = 1;
        if (intro < 8) { const t = clamp((intro - this.barDelay[i]) / 1.0, 0, 1); g = t <= 0 ? 0 : ease.outBack(t); }
        const f = (this.barFocus[i] += (this.barFocusTarget[i] - this.barFocus[i]) * kf);
        this.barAlpha[i] += (this.barAlphaTarget[i] - this.barAlpha[i]) * kf;
        aH[i] = this.barTarget[i] * g * (1 + f * 0.1);
        aF[i] = f; tF[i] = f;
        aA[i] = this.barAlpha[i] * Math.min(1, g * 2); tA[i] = this.barAlpha[i] * (g > 0.98 ? 1 : g);
      }
      this.aH.needsUpdate = true; this.aF.needsUpdate = true; this.aA.needsUpdate = true; this.tipF.needsUpdate = true; this.tipA.needsUpdate = true;
      this._updateTips();
    }
    _updateTips() {
      const arr = this.tipPos.array, aH = this.aH.array;
      for (let i = 0; i < this.barDirs.length; i++) {
        const d = this.barDirs[i], h = 1 + aH[i] + 0.002;
        arr[i * 3] = d.x * h; arr[i * 3 + 1] = d.y * h; arr[i * 3 + 2] = d.z * h;
      }
      this.tipPos.needsUpdate = true;
    }

    _adaptQuality(dt) {
      if (this.opts.quality !== 'auto') return;
      const p = this._perf;
      p.acc += dt; p.n++;
      if (p.acc < 2) return;
      const avg = p.acc / p.n;
      p.acc = 0; p.n = 0;
      if (avg > 1 / 40 && this.pixelRatio > 1) {
        this.pixelRatio = Math.max(1, this.pixelRatio - 0.25);
        this.renderer.setPixelRatio(this.pixelRatio);
        this._resize();
      }
    }

    /** Run the simulation forward without rendering (tests and screenshots). */
    advance(seconds, step = 1 / 60) { for (let t = 0; t < seconds; t += step) this._tick(step); }
  }

  EarthGlobe.LOOKS = LOOKS;
  EarthGlobe.ease = ease;
  EarthGlobe.dirFromLatLng = dirFromLatLng;
  EarthGlobe.sunAt = sunAt;
  EarthGlobe.sunElevation = sunElevation;
  EarthGlobe.sunEvent = sunEvent;
  window.EarthGlobe = EarthGlobe;
})();
