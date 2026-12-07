/*
 * GlassGlobe — a solid crystal globe for the country picker prototypes.
 *
 * Layers, drawn in this order (one draw call each, about nine in total):
 *   1. backdrop      full-screen photo of the focused country (cover-fit, Ken Burns drift, grade, blur via mip LOD),
 *                    plus the globe's halo, floor shadow and caustic;
 *   2. lens          the ball lens: the backdrop seen through solid glass (two refractions, so it appears inverted),
 *                    per-channel IOR for dispersion, absorption and optional milkiness (frosted glass);
 *   3. etching       continents "laser-engraved" inside the crystal: a point cloud of micro dots (denser and larger on
 *                    high ground), frosted fill with baked relief shading, coastlines and borders, night lights,
 *                    graticule, a heat glow of channel density, glints as the facets catch the key light,
 *                    a spreading light for the selected country and a sonar ripple — back faces first (the far side,
 *                    dimmer), then front faces;
 *   4. shell         the outer surface: Fresnel reflection of a procedural photo studio (two softboxes, gradient),
 *                    specular highlights, rim, inner caustic crescent, dark rim for light themes;
 *   5. bars          one instanced crystal hex prism per country, height = channels (sqrt scale);
 *   6. pools, tips   light pools where bars meet the glass, and glowing points on the bar tops.
 *
 * Camera: a critically damped spring on the unit sphere (great-circle flights that can be retargeted at any moment,
 * with a speed limit so long journeys take longer), plus a distance spring that pulls back mid-flight.
 * Framing: the globe can be placed anywhere on screen (lens shift via setViewOffset, no perspective skew).
 *
 * Needs: window.THREE (shared/vendor/three.min.js), WebGL2.
 */
(function () {
  'use strict';
  const T = window.THREE;
  const DEG = Math.PI / 180;

  // ---------------------------------------------------------------- math helpers
  const clamp = (x, a, b) => Math.min(b, Math.max(a, x));
  const mix = (a, b, t) => a + (b - a) * t;
  const ease = {
    inOutCubic: (t) => (t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2),
    outCubic: (t) => 1 - Math.pow(1 - t, 3),
    outQuint: (t) => 1 - Math.pow(1 - t, 5),
    outExpo: (t) => (t >= 1 ? 1 : 1 - Math.pow(2, -10 * t)),
    inOutSine: (t) => -(Math.cos(Math.PI * t) - 1) / 2,
    // spring-like ease with a little overshoot (Apple-ish "bouncy" but restrained)
    outBack: (t) => { const c1 = 1.35, c3 = c1 + 1; return 1 + c3 * Math.pow(t - 1, 3) + c1 * Math.pow(t - 1, 2); },
  };
  function dirFromLatLng(lat, lng, out = new T.Vector3()) {
    const la = lat * DEG, lo = lng * DEG;
    return out.set(Math.cos(la) * Math.sin(lo), Math.sin(la), Math.cos(la) * Math.cos(lo));
  }
  function latLngFromDir(v) {
    return { lat: Math.asin(clamp(v.y, -1, 1)) / DEG, lng: Math.atan2(v.x, v.z) / DEG };
  }

  // ---------------------------------------------------------------- GLSL
  const COMMON = /* glsl */ `
    #define PI 3.141592653589793
    #define TAU 6.283185307179586
    vec2 dirToUv(vec3 n){
      float lat = asin(clamp(n.y, -1.0, 1.0));
      float lng = atan(n.x, n.z);
      return vec2(lng / TAU + 0.5, 0.5 - lat / PI);
    }
    float hash12(vec2 p){ vec3 p3 = fract(vec3(p.xyx) * .1031); p3 += dot(p3, p3.yzx + 33.33); return fract((p3.x + p3.y) * p3.z); }
    vec2 hash22(vec2 p){ vec3 p3 = fract(vec3(p.xyx) * vec3(.1031, .1030, .0973)); p3 += dot(p3, p3.yzx + 33.33); return fract((p3.xx + p3.yz) * p3.zy); }
    vec3 hash32(vec2 p){ vec3 p3 = fract(vec3(p.xyx) * vec3(.1031, .1030, .0973)); p3 += dot(p3, p3.yxz + 33.33); return fract((p3.xxy + p3.yzz) * p3.zyx); }
    // Equirectangular lookups without the seam at the antimeridian.
    vec4 sampleSeam(sampler2D t, vec2 uv){
      vec2 uvB = vec2(fract(uv.x + 0.5), uv.y);
      vec2 dxA = dFdx(uv), dyA = dFdy(uv), dxB = dFdx(uvB), dyB = dFdy(uvB);
      vec2 dx = abs(dxA.x) <= abs(dxB.x) ? dxA : vec2(dxB.x, dxA.y);
      vec2 dy = abs(dyA.x) <= abs(dyB.x) ? dyA : vec2(dyB.x, dyA.y);
      return textureGrad(t, uv, dx, dy);
    }
  `;

  // Backdrop chunk, shared by the backdrop pass and the lens (so what the lens refracts is exactly what is behind it).
  const BACKDROP_CHUNK = /* glsl */ `
    uniform sampler2D uPhotoA, uPhotoB;
    uniform vec4 uCoverA, uCoverB;        // xy scale, zw offset (cover fit + Ken Burns)
    uniform float uPhotoAmtA, uPhotoAmtB, uPhotoMix, uPhotoBlur;
    uniform vec4 uGrade;                  // brightness, saturation, contrast, lift
    uniform vec3 uTint, uBaseTop, uBaseBottom;
    uniform vec2 uPhotoTex;               // texel size of the photos (for blur taps)
    vec3 gradeColor(vec3 c){
      float l = dot(c, vec3(0.2126, 0.7152, 0.0722));
      c = mix(vec3(l), c, uGrade.y);
      c = (c - 0.5) * uGrade.z + 0.5 + uGrade.w;
      return max(c * uGrade.x * uTint, 0.0);
    }
    vec3 photoTap(sampler2D t, vec4 cover, vec2 suv, float lod, bool soft){
      vec2 m = 1.0 - abs(1.0 - mod(suv, 2.0)); // mirrored: rays that leave the screen see a reflected photo, never smeared edge pixels
      vec2 uv = clamp(m * cover.xy + cover.zw, 0.001, 0.999);
      if (!soft) return textureLod(t, uv, lod).rgb;
      vec2 o = uPhotoTex * exp2(lod) * 0.9;
      vec3 c = textureLod(t, uv, lod).rgb * 0.36;
      c += textureLod(t, uv + vec2( o.x,  o.y * 0.5), lod).rgb * 0.16;
      c += textureLod(t, uv + vec2(-o.x, -o.y * 0.5), lod).rgb * 0.16;
      c += textureLod(t, uv + vec2(-o.x * 0.5,  o.y), lod).rgb * 0.16;
      c += textureLod(t, uv + vec2( o.x * 0.5, -o.y), lod).rgb * 0.16;
      return c;
    }
    vec3 backdropAt(vec2 suv, float lodAdd, bool soft){
      vec3 base = mix(uBaseBottom, uBaseTop, clamp(suv.y, 0.0, 1.0));
      float lod = uPhotoBlur + lodAdd;
      vec3 c = base;
      if (uPhotoMix < 0.999) c = mix(base, gradeColor(photoTap(uPhotoA, uCoverA, suv, lod, soft)), uPhotoAmtA);
      if (uPhotoMix > 0.001) {
        vec3 b = mix(base, gradeColor(photoTap(uPhotoB, uCoverB, suv, lod, soft)), uPhotoAmtB);
        c = mix(c, b, uPhotoMix);
      }
      return c;
    }
  `;

  const FULLSCREEN_VS = /* glsl */ `
    out vec2 vUv;
    void main(){ vUv = position.xy * 0.5 + 0.5; gl_Position = vec4(position.xy, 0.0, 1.0); }
  `;

  const BACKDROP_FS = /* glsl */ `
    ${COMMON}
    ${BACKDROP_CHUNK}
    in vec2 vUv;
    uniform vec2 uScreen;
    uniform vec3 uGlobe;                  // center (uv) and radius (in units of screen height)
    uniform float uHalo, uShadow, uCaustic, uVignette, uGrain, uTime, uFade;
    uniform vec3 uHaloColor, uShadowColor, uCausticColor;
    void main(){
      vec3 c = backdropAt(vUv, 0.0, true);
      float aspect = uScreen.x / uScreen.y;
      vec2 q = (vUv - uGlobe.xy) * vec2(aspect, 1.0);
      float d = length(q), r = uGlobe.z;
      // halo around the crystal
      if (uHalo > 0.0) {
        float h = exp(-max(d - r, 0.0) / (r * 0.18)) * smoothstep(r * 0.96, r * 1.01, d);
        c += uHaloColor * h * uHalo;
      }
      // floor shadow and the caustic the ball lens focuses into it
      if (uShadow > 0.0) {
        vec2 s = q - vec2(0.0, -r * 1.13);
        float sh = exp(-(pow(s.x / (r * 0.92), 2.0) + pow(s.y / (r * 0.13), 2.0)) * 2.2);
        float core = exp(-(pow(s.x / (r * 0.55), 2.0) + pow(s.y / (r * 0.06), 2.0)) * 2.0);
        c = mix(c, uShadowColor, clamp(sh * 0.55 + core * 0.35, 0.0, 1.0) * uShadow);
        vec2 k = s - vec2(r * 0.16, r * 0.012);
        float ca = exp(-(pow(k.x / (r * 0.26), 2.0) + pow(k.y / (r * 0.05), 2.0)) * 2.4);
        c += uCausticColor * ca * uCaustic;
      }
      // vignette and film grain
      vec2 v = (vUv - 0.5) * vec2(aspect, 1.0);
      c *= 1.0 - uVignette * smoothstep(0.35, 1.05, length(v));
      c += (hash12(vUv * uScreen + fract(uTime * 13.7) * 91.0) - 0.5) * uGrain;
      gl_FragColor = vec4(c * uFade, 1.0);
    }
  `;

  const SPHERE_VS = /* glsl */ `
    out vec3 vWorld;
    out vec3 vObj;
    out vec3 vViewN;
    out vec3 vViewPos;
    void main(){
      vObj = position;
      vec4 w = modelMatrix * vec4(position, 1.0);
      vWorld = w.xyz;
      vec4 vp = viewMatrix * w;
      vViewPos = vp.xyz;
      vViewN = normalize(normalMatrix * normal);
      gl_Position = projectionMatrix * vp;
    }
  `;

  const LENS_FS = /* glsl */ `
    ${COMMON}
    ${BACKDROP_CHUNK}
    in vec3 vWorld;
    uniform mat4 uViewProj;
    uniform float uIor, uDispersion, uBackDist, uFrost, uAbsorb, uMilk, uLensFade, uThin, uThinDepth;
    uniform vec3 uAbsorbColor, uMilkColor, uInnerGlowColor;
    uniform float uInnerGlow;
    vec2 throughBall(vec3 P, vec3 V, float ior){
      vec3 N = P;
      vec3 d1 = refract(V, N, 1.0 / ior);
      float t = -2.0 * dot(P, d1);
      vec3 E = P + d1 * t;
      vec3 Ne = normalize(E);
      vec3 d2 = refract(d1, -Ne, ior);
      if (dot(d2, d2) < 1e-4) d2 = reflect(d1, -Ne);
      vec4 c = uViewProj * vec4(E + d2 * uBackDist, 1.0);
      return c.xy / max(c.w, 1e-3) * 0.5 + 0.5;
    }
    // A thick glass dome instead of a ball lens: the backdrop seen slightly displaced along the refracted ray.
    // Used when the globe is so big that it fills the screen (a horizon): a ball lens would invert the world behind it.
    vec2 throughDome(vec3 P, vec3 V, float ior){
      vec3 d1 = refract(V, P, 1.0 / ior);
      vec4 c = uViewProj * vec4(P + d1 * uThinDepth, 1.0);
      return c.xy / max(c.w, 1e-3) * 0.5 + 0.5;
    }
    vec2 lensUV(vec3 P, vec3 V, float ior){
      if (uThin >= 0.999) return throughDome(P, V, ior);
      if (uThin <= 0.001) return throughBall(P, V, ior);
      return mix(throughBall(P, V, ior), throughDome(P, V, ior), uThin);
    }
    void main(){
      vec3 P = normalize(vWorld);
      vec3 V = normalize(vWorld - cameraPosition);
      vec3 col;
      if (uDispersion > 0.0005) {
        col.r = backdropAt(lensUV(P, V, uIor - uDispersion), uFrost, false).r;
        col.g = backdropAt(lensUV(P, V, uIor), uFrost, false).g;
        col.b = backdropAt(lensUV(P, V, uIor + uDispersion), uFrost, false).b;
      } else {
        col = backdropAt(lensUV(P, V, uIor), uFrost, false);
      }
      float ndv = clamp(dot(P, -V), 0.0, 1.0);
      col *= mix(vec3(1.0), uAbsorbColor, clamp(ndv * 2.0 * uAbsorb, 0.0, 1.0));
      // light gathered by the ball lens: a soft glow on the side away from the key light
      vec3 Pv = normalize(mat3(viewMatrix) * P);
      float focusSide = smoothstep(-0.1, 0.9, dot(normalize(Pv.xy + 1e-4), normalize(vec2(0.55, -0.62))) * length(Pv.xy));
      col += uInnerGlowColor * focusSide * uInnerGlow;
      col = mix(col, uMilkColor, uMilk * (0.45 + 0.55 * ndv));
      // at the very edge, glass refracts the world behind almost tangentially: blend to the direct view
      vec4 sc = uViewProj * vec4(vWorld, 1.0);
      vec3 direct = backdropAt(sc.xy / sc.w * 0.5 + 0.5, 0.0, false);
      col = mix(direct, col, uLensFade * smoothstep(0.0, 0.08, ndv));
      gl_FragColor = vec4(col, 1.0);
    }
  `;

  const ETCH_FS = /* glsl */ `
    ${COMMON}
    in vec3 vObj;
    in vec3 vViewN;
    in vec3 vViewPos;
    uniform sampler2D uGeo, uRelief, uHeat;
    uniform vec2 uGeoSize;
    uniform float uFace;                  // +1 front faces, -1 back faces (far side of the globe)
    uniform float uMode;                  // 0 = glowing (additive), 1 = ink (over)
    uniform vec3 uInk, uHi, uNightColor, uHeatColor;
    uniform float uDotRows, uJitter, uDotAmt, uFillAmt, uLineAmt, uCoastAmt, uNightAmt, uGratAmt, uHeatAmt, uShade, uSparkle;
    uniform vec2 uDotSize;
    uniform float uBackDim, uTime, uOpacity;
    uniform vec3 uLight;                  // key light direction, view space
    uniform float uSel, uSelT, uSelR, uPrev, uPrevT, uHover, uHoverT;
    uniform vec3 uSelC;
    uniform vec4 uRipple;                 // xyz center, w radius (radians)
    uniform float uRippleAmt;
    uniform vec4 uReveal;                 // xyz center, w radius (radians); w >= 4 means fully revealed
    uniform float uHiFill, uHiDots, uHiLine;
    float match(float idv, float id){ return id < 0.5 ? 0.0 : 1.0 - step(0.5, abs(idv - id)); }
    void main(){
      vec3 n = normalize(vObj);
      vec2 uv = dirToUv(n);
      vec4 geo = sampleSeam(uGeo, uv);
      vec3 rel = sampleSeam(uRelief, uv).rgb;
      ivec2 tc = ivec2(clamp(uv, 0.0, 0.99999) * uGeoSize);
      float idv = texelFetch(uGeo, tc, 0).a * 255.0;
      float front = step(0.0, uFace);

      // ---- reveal (intro) mask
      float angR = acos(clamp(dot(n, uReveal.xyz), -1.0, 1.0));
      float reveal = 1.0 - smoothstep(uReveal.w - 0.35, uReveal.w, angR);
      if (reveal <= 0.001) discard;

      float lat = asin(clamp(n.y, -1.0, 1.0));
      float lng = atan(n.x, n.z);

      // ---- point cloud
      float rows = uDotRows;
      float rowF = (0.5 - lat / PI) * rows;
      float row = floor(rowF);
      float latc = PI * (0.5 - (row + 0.5) / rows);
      float cells = max(3.0, floor(rows * 2.0 * cos(latc) + 0.5));
      float colF = (lng / TAU + 0.5) * cells;
      float col = floor(colF);
      vec2 cell = vec2(col, row);
      vec2 jit = (hash22(cell + 3.17) - 0.5) * uJitter;
      vec2 f = vec2(fract(colF), fract(rowF)) - 0.5 - jit;
      float cellAspect = (TAU / cells) * cos(lat) / (PI / rows);
      float d = length(f * vec2(cellAspect, 1.0));
      vec2 cuv = vec2((col + 0.5 + jit.x) / cells, (row + 0.5 + jit.y) / rows);
      float landC = textureLod(uGeo, cuv, 0.0).r;
      float elevC = textureLod(uRelief, cuv, 0.0).r;
      float rnd = hash12(cell + 11.0);
      float idC = texelFetch(uGeo, ivec2(clamp(vec2(fract(cuv.x), cuv.y), 0.0, 0.99999) * uGeoSize), 0).a * 255.0;

      float selC = match(idC, uSel);
      float angS = acos(clamp(dot(n, uSelC), -1.0, 1.0));
      float wave = 1.0 - smoothstep(uSelR - 0.12, uSelR, angS);
      float sel = match(idv, uSel) * wave * uSelT + match(idv, uPrev) * uPrevT;
      float selDot = selC * wave * uSelT + match(idC, uPrev) * uPrevT;
      float hov = match(idv, uHover) * uHoverT * (1.0 - match(idv, uSel));

      float present = smoothstep(0.42, 0.58, landC);
      float r = mix(uDotSize.x, uDotSize.y, clamp(elevC * 1.7 + rnd * 0.18, 0.0, 1.0)) * (1.0 + selDot * 0.28);
      if (uFace < 0.0) r *= 0.82;
      float aa = max(fwidth(d), 1e-4);
      float dotM = (1.0 - smoothstep(r - aa, r + aa, d)) * present;
      // anti-moire: when the cells get smaller than ~2.5 px, fade the dots into their average coverage
      float pxPerCell = 1.0 / max(fwidth(rowF), 1e-4);
      dotM = mix(present * 3.14159 * r * r * 1.4, dotM, smoothstep(1.6, 3.2, pxPerCell));

      // ---- glints: each micro point has its own facet; it flashes when it mirrors the key light
      vec3 facet = normalize(vViewN + (hash32(cell) - 0.5) * 1.1);
      vec3 vdir = normalize(-vViewPos);
      float glint = pow(max(dot(reflect(-uLight, facet), vdir), 0.0), 48.0);
      glint *= dotM * front * (0.55 + 0.45 * sin(uTime * 1.7 + rnd * 40.0)) * uSparkle;

      // ---- frosted fill with relief shading
      float land = geo.r;
      float shade = clamp((rel.g - 0.62) * 3.4, -1.0, 1.0);
      float fill = land * uFillAmt * (1.0 + shade * uShade);

      // ---- engraved lines
      float border = smoothstep(0.08, 0.55, geo.g) * uLineAmt;
      float coast = smoothstep(0.08, 0.55, geo.b) * uCoastAmt;

      // ---- graticule (every 15°)
      float latD = lat / PI * 180.0, lngD = lng / PI * 180.0;
      float gl = abs(fract(latD / 15.0 + 0.5) - 0.5) * 15.0;
      float gn = abs(fract(lngD / 15.0 + 0.5) - 0.5) * 15.0;
      float grat = (1.0 - smoothstep(0.0, fwidth(latD) * 1.2, gl)) + (1.0 - smoothstep(0.0, fwidth(lngD) * 1.2, gn));
      grat = clamp(grat, 0.0, 1.0) * uGratAmt;

      // ---- night lights and channel heat
      float night = smoothstep(0.1, 0.65, rel.b) * land * uNightAmt;
      float heat = textureLod(uHeat, uv, 0.0).r * uHeatAmt;

      // ---- sonar ripple
      float angP = acos(clamp(dot(n, uRipple.xyz), -1.0, 1.0));
      float ripple = exp(-pow((angP - uRipple.w) / 0.016, 2.0)) * uRippleAmt * (0.35 + 0.65 * land);

      float ink = dotM * uDotAmt * (0.75 + 0.5 * clamp(shade, 0.0, 1.0)) + fill + border + coast + grat + night;
      float hi = sel * uHiFill * land + selDot * dotM * uHiDots + sel * (border + coast) * uHiLine + hov * (0.5 * uHiFill * land + 0.4 * dotM);
      ink *= (1.0 - sel * 0.35);
      if (uFace < 0.0) { ink *= uBackDim; hi *= uBackDim * 0.7; glint = 0.0; }
      // depth cue on the front: points near the limb are seen through more glass
      float ndv = clamp(dot(normalize(vViewN), vdir), 0.0, 1.0);
      float limb = mix(0.55, 1.0, smoothstep(0.0, 0.5, ndv));
      if (uFace > 0.0) { ink *= limb; }
      ink = ink * reveal * uOpacity;
      hi = hi * reveal * uOpacity;
      float extra = (glint + ripple) * reveal * uOpacity;

      vec3 rgb = uInk * ink + uHi * (hi + extra) + uNightColor * night * 0.0 + uHeatColor * heat * reveal * uOpacity;
      float a = clamp((ink + hi) * uMode, 0.0, 1.0);
      gl_FragColor = vec4(rgb, a);
    }
  `;

  const SHELL_FS = /* glsl */ `
    ${COMMON}
    in vec3 vViewN;
    in vec3 vViewPos;
    uniform float uBoxAmt;
    uniform float uF0, uEnvAmt, uSpecAmt, uRimAmt, uRimPow, uCausticIn, uDarkRim, uIrid, uSweep, uSweepAmt, uShellFade;
    uniform vec3 uEnvTop, uEnvMid, uEnvBottom, uKeyColor, uFillColor, uRimColor, uDarkColor;
    uniform vec4 uKeyBox, uFillBox, uTopBox;
    uniform vec3 uLight, uLight2;
    float box(vec3 R, vec4 b, float soft){
      float az = atan(R.x, R.z);
      float el = asin(clamp(R.y, -1.0, 1.0));
      vec2 q = abs(vec2(az - b.x, el - b.y)) - b.zw;
      float d = length(max(q, 0.0)) + min(max(q.x, q.y), 0.0) - 0.05;
      return 1.0 - smoothstep(-soft, soft, d);
    }
    vec3 env(vec3 R){
      vec3 g = R.y > 0.0 ? mix(uEnvMid, uEnvTop, smoothstep(0.0, 0.85, R.y)) : mix(uEnvMid, uEnvBottom, smoothstep(0.0, -0.55, R.y));
      // face window: a large soft softbox seen on the front of the glass (HDR, Fresnel keeps it subtle)
      g += uKeyColor * box(R, uKeyBox, 0.13) * uBoxAmt * (0.55 + 0.45 * smoothstep(-0.1, 0.5, R.y));
      // thin strip light hugging the right rim, and a crescent along the upper left rim
      g += uFillColor * box(R, uFillBox, 0.12) * 1.5;
      g += uKeyColor * box(R, uTopBox, 0.3) * 1.1;
      return g;
    }
    vec3 iridescence(float x){ return 0.5 + 0.5 * cos(TAU * (x + vec3(0.0, 0.33, 0.67))); }
    void main(){
      vec3 N = normalize(vViewN);
      vec3 V = normalize(vViewPos);
      float ndv = clamp(dot(N, -V), 0.0, 1.0);
      float F = uF0 + (1.0 - uF0) * pow(1.0 - ndv, 5.0);
      vec3 R = reflect(V, N);
      vec3 col = env(R) * F * uEnvAmt;
      // specular highlights (key: tight + bloom, fill: soft)
      vec3 H = normalize(uLight - V);
      float nh = max(dot(N, H), 0.0);
      col += uKeyColor * (pow(nh, 3400.0) * 2.2 + pow(nh, 760.0) * 0.035) * uSpecAmt;
      vec3 H2 = normalize(uLight2 - V);
      col += uFillColor * pow(max(dot(N, H2), 0.0), 2600.0) * 0.3 * uSpecAmt;
      // rim, with a faint thin-film tint
      float rim = pow(1.0 - ndv, uRimPow);
      col += uRimColor * rim * uRimAmt * mix(vec3(1.0), iridescence(ndv * 1.7 + 0.15), uIrid);
      // caustic crescent: light focused by the ball onto its far inner wall (opposite the key light)
      vec2 lxy = normalize(uLight.xy + 1e-4);
      float side = clamp(dot(normalize(N.xy + 1e-4), -lxy), 0.0, 1.0);
      float cres = smoothstep(0.55, 0.98, side) * smoothstep(0.42, 0.12, ndv) * smoothstep(0.0, 0.05, ndv);
      col += uKeyColor * cres * uCausticIn;
      // intro light sweep (a band of light crossing the glass once)
      float sweepPos = (N.x * 0.8 + N.y * 0.6);
      float sweep = exp(-pow((sweepPos - mix(-1.6, 1.6, uSweep)) / 0.12, 2.0)) * uSweepAmt * smoothstep(0.0, 0.2, uSweep) * (1.0 - smoothstep(0.85, 1.0, uSweep));
      col += uKeyColor * sweep * (0.35 + 0.65 * F * 4.0);
      // dark rim (reads as glass on light backgrounds)
      float dark = pow(1.0 - ndv, 2.2) * uDarkRim;
      col = col + uDarkColor * dark;
      gl_FragColor = vec4(col * uShellFade, dark * uShellFade);
    }
  `;

  const BAR_VS = /* glsl */ `
    in float aH;
    in float aF;
    in float aV;
    in float aSeed;
    uniform float uRadius, uTime;
    out vec3 vViewN;
    out vec3 vViewPos;
    out float vY;
    out float vF;
    out float vCap;
    out float vV;
    out float vH;
    void main(){
      vec3 p = position;
      float rad = uRadius * (1.0 + aF * 0.35);
      p.xz *= rad;
      p.y *= aH;
      mat4 m = modelMatrix * instanceMatrix;
      vec4 vp = viewMatrix * m * vec4(p, 1.0);
      vViewPos = vp.xyz;
      vViewN = normalize(mat3(viewMatrix) * mat3(m) * normal);
      vY = position.y;
      vF = aF;
      vCap = step(0.5, normal.y);
      vV = aV;
      vH = aH;
      gl_Position = projectionMatrix * vp;
    }
  `;

  const BAR_FS = /* glsl */ `
    in vec3 vViewN;
    in vec3 vViewPos;
    in float vY;
    in float vF;
    in float vCap;
    in float vV;
    in float vH;
    uniform vec3 uBarColor, uBarHi, uLight;
    uniform float uBarMode, uBody, uEdge, uCapAmt, uDim, uOpacity, uTime, uFocusAny;
    void main(){
      if (vH < 0.0005) discard;
      vec3 N = normalize(vViewN);
      vec3 V = normalize(-vViewPos);
      float ndv = abs(dot(N, V));
      float fres = pow(1.0 - ndv, 2.2);
      float grad = mix(0.28, 1.0, smoothstep(0.0, 1.0, vY));
      // vertical glint on the prism faces from the key light
      float spec = pow(max(dot(reflect(-uLight, N), V), 0.0), 24.0);
      float body = uBody * grad * (0.35 + 0.65 * fres) + uEdge * fres + spec * 0.55;
      float cap = vCap * uCapAmt;
      float dim = mix(1.0, uDim, uFocusAny * (1.0 - vF));
      float pulse = 0.85 + 0.15 * sin(uTime * 2.4);
      float inten = (body + cap) * dim + vF * (0.55 * grad + cap * 0.9) * pulse;
      vec3 c = mix(uBarColor, uBarHi, vF);
      inten *= uOpacity;
      gl_FragColor = vec4(c * inten, clamp(inten, 0.0, 1.0) * uBarMode);
    }
  `;

  const POOL_VS = /* glsl */ `
    in float aF;
    in float aA;
    uniform float uPoolSize;
    out vec2 vP;
    out float vF;
    out float vA;
    void main(){
      vP = position.xy;
      vF = aF;
      vA = aA;
      vec3 p = vec3(position.x, 0.0, position.y) * uPoolSize * (1.0 + aF * 1.6);
      gl_Position = projectionMatrix * viewMatrix * modelMatrix * instanceMatrix * vec4(p, 1.0);
    }
  `;
  const POOL_FS = /* glsl */ `
    in vec2 vP;
    in float vF;
    in float vA;
    uniform vec3 uPoolColor;
    uniform float uPoolAmt, uPoolMode, uTime, uOpacity;
    void main(){
      float r = length(vP);
      if (r > 1.0) discard;
      float g = exp(-r * r * 5.0) * (0.35 + vF * 0.9);
      float ring = vF * exp(-pow((r - fract(uTime * 0.45) ) / 0.06, 2.0)) * (1.0 - fract(uTime * 0.45)) * 0.8;
      float a = (g + ring) * uPoolAmt * vA * uOpacity;
      gl_FragColor = vec4(uPoolColor * a, a * uPoolMode);
    }
  `;

  const TIP_VS = /* glsl */ `
    in float aF;
    in float aA;
    uniform float uTipSize, uPixelRatio;
    out float vF;
    out float vA;
    void main(){
      vF = aF;
      vA = aA;
      vec4 vp = viewMatrix * modelMatrix * vec4(position, 1.0);
      gl_PointSize = uTipSize * uPixelRatio * (1.0 + aF * 2.2) * (6.0 / -vp.z);
      gl_Position = projectionMatrix * vp;
    }
  `;
  const TIP_FS = /* glsl */ `
    in float vF;
    in float vA;
    uniform vec3 uTipColor;
    uniform float uTipAmt, uTipMode, uOpacity;
    void main(){
      vec2 p = gl_PointCoord * 2.0 - 1.0;
      float r = length(p);
      if (r > 1.0) discard;
      float core = exp(-r * r * 18.0);
      float glow = exp(-r * r * 3.5) * 0.35;
      float a = (core + glow) * uTipAmt * vA * (0.65 + vF * 0.7) * uOpacity;
      gl_FragColor = vec4(uTipColor * a, a * uTipMode);
    }
  `;

  // ---------------------------------------------------------------- themes
  // Every theme value is animatable: setTheme() tweens numbers and colours.
  const THEMES = {
    // Clear crystal on black, the photo blurred and dimmed behind it.
    night: {
      baseTop: '#07080a', baseBottom: '#020203', grade: [0.42, 0.85, 1.0, 0.0], tint: '#ffffff', photoBlur: 3.2, vignette: 0.55, grain: 0.018,
      halo: 0.10, haloColor: '#cfd8ff', shadow: 0.0, caustic: 0.0,
      ior: 1.48, dispersion: 0.012, frost: 0.6, absorb: 0.25, absorbColor: '#c9dcff', milk: 0.06, milkColor: '#0b0d12', backDist: 2.6, thin: 0, thinDepth: 0.3, innerGlow: 0.07, innerGlowColor: '#aebfe6',
      ink: '#ffffff', hi: '#ffffff', mode: 0, dotRows: 300, jitter: 0.32, dotSize: [0.15, 0.32], dotAmt: 0.62, fillAmt: 0.045, lineAmt: 0.22,
      coastAmt: 0.42, nightAmt: 0.0, gratAmt: 0.035, heatAmt: 0.0, heatColor: '#9fb7ff', shade: 0.9, sparkle: 1.6, backDim: 0.30,
      hiFill: 0.22, hiDots: 1.1, hiLine: 1.1,
      f0: 0.05, envAmt: 1.0, specAmt: 1.0, boxAmt: 4.2, rimAmt: 0.28, rimPow: 3.2, causticIn: 0.22, darkRim: 0.0, irid: 0.25,
      envTop: '#3a3f4a', envMid: '#0a0b0e', envBottom: '#000000', keyColor: '#ffffff', fillColor: '#c7d3ff', rimColor: '#dfe6ff', darkColor: '#000000',
      barColor: '#ffffff', barHi: '#ffffff', barMode: 0, body: 0.20, edge: 0.42, capAmt: 0.5, dim: 0.6,
      poolColor: '#ffffff', poolAmt: 0.32, poolMode: 0, tipColor: '#ffffff', tipAmt: 0.75, tipMode: 0,
    },
    // Milk glass on a white seamless backdrop, a product shot with a floor shadow and a caustic.
    porcelain: {
      baseTop: '#ffffff', baseBottom: '#e9e9ee', grade: [1.0, 0.0, 0.62, 0.36], tint: '#ffffff', photoBlur: 1.2, vignette: 0.0, grain: 0.012,
      halo: 0.0, haloColor: '#ffffff', shadow: 1.0, caustic: 0.55, shadowColor: '#9a9aa4', causticColor: '#fff6e8',
      ior: 1.36, dispersion: 0.006, frost: 2.6, absorb: 0.05, absorbColor: '#f1f4f8', milk: 0.42, milkColor: '#f7f7fa', backDist: 2.2, thin: 0, thinDepth: 0.3, innerGlow: 0.0, innerGlowColor: '#ffffff',
      ink: '#1d1d1f', hi: '#000000', mode: 1, dotRows: 300, jitter: 0.25, dotSize: [0.16, 0.33], dotAmt: 0.55, fillAmt: 0.05, lineAmt: 0.30,
      coastAmt: 0.50, nightAmt: 0.0, gratAmt: 0.05, heatAmt: 0.0, heatColor: '#000000', shade: 1.1, sparkle: 0.0, backDim: 0.22,
      hiFill: 0.28, hiDots: 0.9, hiLine: 0.9,
      f0: 0.04, envAmt: 0.85, specAmt: 1.0, boxAmt: 3.2, rimAmt: 0.0, rimPow: 3.0, causticIn: 0.15, darkRim: 0.32, irid: 0.0,
      envTop: '#ffffff', envMid: '#d9d9e0', envBottom: '#8d8d96', keyColor: '#ffffff', fillColor: '#ffffff', rimColor: '#ffffff', darkColor: '#5b5b66',
      barColor: '#1d1d1f', barHi: '#000000', barMode: 1, body: 0.36, edge: 0.30, capAmt: 0.65, dim: 0.5,
      poolColor: '#1d1d1f', poolAmt: 0.22, poolMode: 1, tipColor: '#1d1d1f', tipAmt: 0.0, tipMode: 1,
    },
    // The photo in full colour; the crystal refracts it (upside down, like a real ball lens).
    cinema: {
      baseTop: '#16130f', baseBottom: '#050505', grade: [0.86, 1.05, 1.06, -0.015], tint: '#fff8ef', photoBlur: 0.0, vignette: 0.42, grain: 0.022,
      halo: 0.05, haloColor: '#fff2dc', shadow: 0.0, caustic: 0.0,
      ior: 1.52, dispersion: 0.016, frost: 0.2, absorb: 0.22, absorbColor: '#d8e6ff', milk: 0.0, milkColor: '#000000', backDist: 3.2, thin: 0, thinDepth: 0.3, innerGlow: 0.05, innerGlowColor: '#ffe9c9',
      ink: '#ffffff', hi: '#fff4df', mode: 0, dotRows: 300, jitter: 0.32, dotSize: [0.15, 0.31], dotAmt: 0.5, fillAmt: 0.03, lineAmt: 0.18,
      coastAmt: 0.36, nightAmt: 0.0, gratAmt: 0.0, heatAmt: 0.0, heatColor: '#ffffff', shade: 0.8, sparkle: 1.8, backDim: 0.25,
      hiFill: 0.20, hiDots: 1.0, hiLine: 1.0,
      f0: 0.05, envAmt: 1.1, specAmt: 1.1, boxAmt: 4.0, rimAmt: 0.22, rimPow: 3.4, causticIn: 0.28, darkRim: 0.0, irid: 0.35,
      envTop: '#4a4a4a', envMid: '#111111', envBottom: '#000000', keyColor: '#fff8ee', fillColor: '#dce6ff', rimColor: '#ffffff', darkColor: '#000000',
      barColor: '#fff6e6', barHi: '#ffffff', barMode: 0, body: 0.32, edge: 0.6, capAmt: 1.0, dim: 0.5,
      poolColor: '#fff3df', poolAmt: 0.6, poolMode: 0, tipColor: '#fff7ea', tipAmt: 1.0, tipMode: 0,
    },
    // Smoked glass with silver engraving and a graticule; the photo in black and white.
    silver: {
      baseTop: '#0c0c0c', baseBottom: '#030303', grade: [0.52, 0.0, 1.32, -0.06], tint: '#ffffff', photoBlur: 0.6, vignette: 0.6, grain: 0.03,
      halo: 0.04, haloColor: '#ffffff', shadow: 0.0, caustic: 0.0,
      ior: 1.5, dispersion: 0.0, frost: 1.2, absorb: 0.6, absorbColor: '#5d5f63', milk: 0.12, milkColor: '#050505', backDist: 2.6, thin: 0, thinDepth: 0.3, innerGlow: 0.05, innerGlowColor: '#ffffff',
      ink: '#f2f2f2', hi: '#ffffff', mode: 0, dotRows: 240, jitter: 0.0, dotSize: [0.13, 0.27], dotAmt: 0.5, fillAmt: 0.025, lineAmt: 0.32,
      coastAmt: 0.55, nightAmt: 0.0, gratAmt: 0.10, heatAmt: 0.0, heatColor: '#ffffff', shade: 0.7, sparkle: 1.0, backDim: 0.35,
      hiFill: 0.18, hiDots: 1.0, hiLine: 1.3,
      f0: 0.06, envAmt: 1.0, specAmt: 0.9, boxAmt: 3.6, rimAmt: 0.35, rimPow: 3.0, causticIn: 0.18, darkRim: 0.0, irid: 0.0,
      envTop: '#5a5a5a', envMid: '#0c0c0c', envBottom: '#000000', keyColor: '#ffffff', fillColor: '#f0f0f0', rimColor: '#ffffff', darkColor: '#000000',
      barColor: '#ffffff', barHi: '#ffffff', barMode: 0, body: 0.24, edge: 0.62, capAmt: 1.0, dim: 0.45,
      poolColor: '#ffffff', poolAmt: 0.45, poolMode: 0, tipColor: '#ffffff', tipAmt: 0.85, tipMode: 0,
    },
  };

  // ---------------------------------------------------------------- textures
  function buildGeoTexture(geo, size) {
    const W = size, H = size / 2;
    const mk = () => { const c = document.createElement('canvas'); c.width = W; c.height = H; return c; };
    const land = mk(), lines = mk(), ids = mk();
    const lc = land.getContext('2d'), bc = lines.getContext('2d'), ic = ids.getContext('2d', { willReadFrequently: true });
    const X = (lng) => ((lng + 180) / 360) * W, Y = (lat) => ((90 - lat) / 180) * H;
    const drawRings = (ctx, coords) => {
      for (const ring of coords) {
        let prev = null;
        ring.forEach(([lng, lat], i) => {
          if (i === 0 || (prev && Math.abs(lng - prev) > 180)) ctx.moveTo(X(lng), Y(lat)); else ctx.lineTo(X(lng), Y(lat));
          prev = lng;
        });
        ctx.closePath();
      }
    };
    const polys = (g) => (g.type === 'Polygon' ? [g.coordinates] : g.type === 'MultiPolygon' ? g.coordinates : []);
    lc.fillStyle = '#fff';
    bc.strokeStyle = '#fff'; bc.lineWidth = Math.max(1, W / 3600); bc.lineJoin = 'round';
    const featureIds = [];
    geo.features.forEach((f, i) => {
      const id = i + 1; // 1..255
      featureIds.push(id);
      ic.fillStyle = `rgb(${id},${(id * 37) & 255},${(id * 91) & 255})`;
      for (const p of polys(f.geometry)) {
        lc.beginPath(); drawRings(lc, p); lc.fill('evenodd');
        bc.beginPath(); drawRings(bc, p); bc.stroke();
        ic.beginPath(); drawRings(ic, p); ic.fill('evenodd');
      }
    });
    const L = lc.getImageData(0, 0, W, H).data, B = bc.getImageData(0, 0, W, H).data, I = ic.getImageData(0, 0, W, H).data;
    const out = new Uint8Array(W * H * 4);
    const idMap = new Uint8Array(W * H);
    const step = 2;
    for (let y = 0; y < H; y++) {
      for (let x = 0; x < W; x++) {
        const k = y * W + x, o = k * 4;
        const l = L[o];
        out[o] = l;
        const b = B[o];
        if (b) {
          // coast if water is near, otherwise an inner border
          const xl = x >= step ? k - step : k, xr = x < W - step ? k + step : k, yu = y >= step ? k - step * W : k, yd = y < H - step ? k + step * W : k;
          const nearWater = L[xl * 4] < 110 || L[xr * 4] < 110 || L[yu * 4] < 110 || L[yd * 4] < 110;
          if (nearWater) out[o + 2] = b; else out[o + 1] = b;
        }
        const r = I[o], g = I[o + 1], bb = I[o + 2];
        const id = r && g === ((r * 37) & 255) && bb === ((r * 91) & 255) ? r : 0;
        out[o + 3] = id;
        idMap[k] = id;
      }
    }
    const tex = new T.DataTexture(out, W, H, T.RGBAFormat, T.UnsignedByteType);
    tex.wrapS = T.RepeatWrapping; tex.wrapT = T.ClampToEdgeWrapping;
    tex.minFilter = T.LinearMipmapLinearFilter; tex.magFilter = T.LinearFilter;
    tex.generateMipmaps = true; tex.flipY = false; tex.anisotropy = 4; tex.needsUpdate = true;
    return { tex, idMap, W, H };
  }

  function buildHeatTexture(countries, maxCh) {
    const W = 1024, H = 512;
    const c = document.createElement('canvas'); c.width = W; c.height = H;
    const ctx = c.getContext('2d');
    ctx.fillStyle = '#000'; ctx.fillRect(0, 0, W, H);
    ctx.globalCompositeOperation = 'lighter';
    for (const k of countries) {
      const v = Math.sqrt(k.ch / maxCh);
      const x = ((k.lng + 180) / 360) * W, y = ((90 - k.lat) / 180) * H;
      const rad = 10 + v * 70;
      for (const dx of [-W, 0, W]) {
        const g = ctx.createRadialGradient(x + dx, y, 0, x + dx, y, rad);
        g.addColorStop(0, `rgba(255,255,255,${0.25 + v * 0.6})`); g.addColorStop(1, 'rgba(255,255,255,0)');
        ctx.fillStyle = g; ctx.beginPath(); ctx.arc(x + dx, y, rad, 0, Math.PI * 2); ctx.fill();
      }
    }
    const tex = new T.Texture(c);
    tex.wrapS = T.RepeatWrapping; tex.minFilter = T.LinearFilter; tex.magFilter = T.LinearFilter; tex.generateMipmaps = false; tex.flipY = false; tex.needsUpdate = true;
    return tex;
  }

  function makeImageTexture(img) {
    const tex = new T.Texture(img);
    tex.wrapS = tex.wrapT = T.ClampToEdgeWrapping;
    tex.minFilter = T.LinearMipmapLinearFilter; tex.magFilter = T.LinearFilter; tex.generateMipmaps = true;
    tex.flipY = true; tex.needsUpdate = true;
    return tex;
  }
  function blankTexture() {
    const t = new T.DataTexture(new Uint8Array([0, 0, 0, 255]), 1, 1, T.RGBAFormat, T.UnsignedByteType);
    t.needsUpdate = true;
    return t;
  }

  const hexColor = (h) => new T.Color(h);
  const isColor = (v) => typeof v === 'string' && v[0] === '#';

  // ---------------------------------------------------------------- the globe
  class GlassGlobe {
    constructor(container, opts) {
      this.opts = Object.assign({ theme: 'night', quality: 'auto', fov: 24, maxPixelRatio: 1.75, barMax: 0.40, barMin: 0.016, barRadius: 0.0058, innerRadius: 0.975 }, opts);
      this.container = container;
      this.data = opts.data;
      this.listeners = {};
      this.time = 0;
      this.idleTime = 0;
      this.frame = { x: 0.5, y: 0.5, size: 0.8 };
      this.frameFrom = null; this.frameTo = null; this.frameT = 1; this.frameDur = 1;
      this.stageRect = null;
      this.tweens = [];
      this.focusCode = null;
      this.hoverCode = null;
      this.selRadius = 0;
      this.autoSpin = 0;
      this.dragging = false;
      this.visibleBars = true;
      this._initRenderer();
      this._initScene();
      this._initCamera();
      this._initInput();
      this.setTheme(this.opts.theme, { immediate: true });
      this._loop = this._loop.bind(this);
      this._last = performance.now();
      this._perf = { acc: 0, n: 0, level: 0 };
      requestAnimationFrame(this._loop);
    }

    // ---------- setup
    _initRenderer() {
      const r = (this.renderer = new T.WebGLRenderer({ antialias: true, alpha: false, powerPreference: 'high-performance', preserveDrawingBuffer: false }));
      this.pixelRatio = Math.min(window.devicePixelRatio || 1, this.opts.maxPixelRatio);
      r.setPixelRatio(this.pixelRatio);
      r.outputColorSpace = T.SRGBColorSpace;
      r.autoClear = true;
      r.setClearColor(0x000000, 1);
      r.domElement.className = 'gg-canvas';
      this.container.appendChild(r.domElement);
      this._resize = this._resize.bind(this);
      window.addEventListener('resize', this._resize);
    }

    _initScene() {
      const d = this.data;
      this.scene = new T.Scene();
      this.maxCh = d.countries.reduce((m, c) => Math.max(m, c.ch), 1);
      const geoInfo = buildGeoTexture(window.CP_GEO, this.opts.quality === 'low' ? 2048 : 4096);
      this.geoTex = geoInfo.tex; this.idMap = geoInfo.idMap; this.geoW = geoInfo.W; this.geoH = geoInfo.H;
      // feature id -> data entry
      this.featureIso = window.CP_GEO.features.map((f) => f.properties.ISO_A2_EH !== '-99' ? f.properties.ISO_A2_EH : f.properties.ADM0_A3);
      this.byCode = new Map(d.countries.map((c, i) => [c.c, Object.assign(c, { index: i })]));
      this.idByCode = new Map();
      this.featureIso.forEach((iso, i) => { if (!this.idByCode.has(iso)) this.idByCode.set(iso, i + 1); });
      this.reliefTex = blankTexture();
      if (window.CP_RELIEF) {
        const img = new Image();
        img.onload = () => {
          const t = new T.Texture(img); t.wrapS = T.RepeatWrapping; t.minFilter = T.LinearMipmapLinearFilter; t.magFilter = T.LinearFilter; t.flipY = false; t.generateMipmaps = true; t.needsUpdate = true;
          this.U.uRelief.value = t;
        };
        img.src = window.CP_RELIEF;
      }
      this.heatTex = buildHeatTexture(d.countries, this.maxCh);

      const U = (this.U = {
        // backdrop
        uPhotoA: { value: blankTexture() }, uPhotoB: { value: blankTexture() }, uCoverA: { value: new T.Vector4(1, 1, 0, 0) }, uCoverB: { value: new T.Vector4(1, 1, 0, 0) },
        uPhotoAmtA: { value: 0 }, uPhotoAmtB: { value: 0 }, uPhotoMix: { value: 0 }, uPhotoBlur: { value: 0 }, uPhotoTex: { value: new T.Vector2(1 / 1280, 1 / 720) },
        uGrade: { value: new T.Vector4(1, 1, 1, 0) }, uTint: { value: new T.Color(1, 1, 1) }, uBaseTop: { value: new T.Color() }, uBaseBottom: { value: new T.Color() },
        uScreen: { value: new T.Vector2(1, 1) }, uGlobe: { value: new T.Vector3(0.5, 0.5, 0.4) }, uHalo: { value: 0 }, uShadow: { value: 0 }, uCaustic: { value: 0 },
        uVignette: { value: 0 }, uGrain: { value: 0 }, uTime: { value: 0 }, uFade: { value: 0 },
        uHaloColor: { value: new T.Color() }, uShadowColor: { value: new T.Color('#999') }, uCausticColor: { value: new T.Color('#fff') },
        // lens
        uViewProj: { value: new T.Matrix4() }, uIor: { value: 1.5 }, uDispersion: { value: 0 }, uBackDist: { value: 2.5 }, uFrost: { value: 0 }, uAbsorb: { value: 0 },
        uMilk: { value: 0 }, uAbsorbColor: { value: new T.Color() }, uMilkColor: { value: new T.Color() }, uLensFade: { value: 1 }, uThin: { value: 0 }, uThinDepth: { value: 0.3 }, uInnerGlow: { value: 0 }, uInnerGlowColor: { value: new T.Color('#ffffff') },
        // etching
        uGeo: { value: this.geoTex }, uRelief: { value: this.reliefTex }, uHeat: { value: this.heatTex }, uGeoSize: { value: new T.Vector2(this.geoW, this.geoH) },
        uMode: { value: 0 }, uInk: { value: new T.Color() }, uHi: { value: new T.Color() }, uNightColor: { value: new T.Color('#ffe7b0') }, uHeatColor: { value: new T.Color() },
        uDotRows: { value: 300 }, uJitter: { value: 0.3 }, uDotAmt: { value: 0.6 }, uFillAmt: { value: 0.05 }, uLineAmt: { value: 0.2 }, uCoastAmt: { value: 0.4 },
        uNightAmt: { value: 0 }, uGratAmt: { value: 0 }, uHeatAmt: { value: 0 }, uShade: { value: 1 }, uSparkle: { value: 1 }, uDotSize: { value: new T.Vector2(0.15, 0.32) },
        uBackDim: { value: 0.3 }, uOpacity: { value: 1 }, uLight: { value: new T.Vector3(-0.45, 0.62, 0.64).normalize() }, uLight2: { value: new T.Vector3(0.75, 0.15, 0.64).normalize() },
        uSel: { value: 0 }, uSelT: { value: 0 }, uSelR: { value: 0 }, uPrev: { value: 0 }, uPrevT: { value: 0 }, uHover: { value: 0 }, uHoverT: { value: 0 },
        uSelC: { value: new T.Vector3(0, 0, 1) }, uRipple: { value: new T.Vector4(0, 0, 1, 9) }, uRippleAmt: { value: 0 }, uReveal: { value: new T.Vector4(0, 0, 1, 9) },
        uHiFill: { value: 0.2 }, uHiDots: { value: 1 }, uHiLine: { value: 1 },
        // shell
        uF0: { value: 0.05 }, uEnvAmt: { value: 1 }, uSpecAmt: { value: 1 }, uRimAmt: { value: 0.3 }, uRimPow: { value: 3 }, uCausticIn: { value: 0.2 }, uDarkRim: { value: 0 }, uIrid: { value: 0 },
        uBoxAmt: { value: 3.2 }, uSweep: { value: 1 }, uSweepAmt: { value: 0 }, uShellFade: { value: 1 },
        uEnvTop: { value: new T.Color() }, uEnvMid: { value: new T.Color() }, uEnvBottom: { value: new T.Color() }, uKeyColor: { value: new T.Color() }, uFillColor: { value: new T.Color() },
        uRimColor: { value: new T.Color() }, uDarkColor: { value: new T.Color() },
        uKeyBox: { value: new T.Vector4(-0.62, 0.52, 0.27, 0.17) }, uFillBox: { value: new T.Vector4(2.62, 0.12, 0.2, 0.95) }, uTopBox: { value: new T.Vector4(-2.45, 1.0, 0.55, 0.35) },
        // bars
        uBarColor: { value: new T.Color() }, uBarHi: { value: new T.Color() }, uBarMode: { value: 0 }, uBody: { value: 0.3 }, uEdge: { value: 0.5 }, uCapAmt: { value: 1 }, uDim: { value: 0.5 },
        uFocusAny: { value: 0 }, uRadius: { value: this.opts.barRadius },
        uPoolColor: { value: new T.Color() }, uPoolAmt: { value: 0.5 }, uPoolMode: { value: 0 }, uPoolSize: { value: 0.016 },
        uTipColor: { value: new T.Color() }, uTipAmt: { value: 1 }, uTipMode: { value: 0 }, uTipSize: { value: 3.4 }, uPixelRatio: { value: this.pixelRatio },
        uBarOpacity: { value: 1 },
      });

      const premult = { blending: T.CustomBlending, blendSrc: T.OneFactor, blendDst: T.OneMinusSrcAlphaFactor, blendEquation: T.AddEquation, transparent: true };
      const mat = (vs, fs, extra = {}) => new T.ShaderMaterial(Object.assign({ uniforms: U, vertexShader: vs, fragmentShader: fs }, extra));

      // 1 backdrop
      const quad = new T.BufferGeometry();
      quad.setAttribute('position', new T.Float32BufferAttribute([-1, -1, 0, 3, -1, 0, -1, 3, 0], 3));
      this.backdrop = new T.Mesh(quad, mat(FULLSCREEN_VS, BACKDROP_FS, { depthTest: false, depthWrite: false }));
      this.backdrop.frustumCulled = false; this.backdrop.renderOrder = 0;
      this.scene.add(this.backdrop);

      const sphere = new T.SphereGeometry(1, 160, 96);
      // 2 lens
      this.lens = new T.Mesh(sphere, mat(SPHERE_VS, LENS_FS, { depthTest: false, depthWrite: false }));
      this.lens.renderOrder = 1;
      this.scene.add(this.lens);
      // 3 etching (back then front)
      const inner = new T.SphereGeometry(this.opts.innerRadius, 160, 96);
      const etchU = (face) => Object.assign({}, U, { uFace: { value: face } });
      this.etchBack = new T.Mesh(inner, new T.ShaderMaterial(Object.assign({ uniforms: etchU(-1), vertexShader: SPHERE_VS, fragmentShader: ETCH_FS, side: T.BackSide, depthTest: false, depthWrite: false }, premult)));
      this.etchFront = new T.Mesh(inner, new T.ShaderMaterial(Object.assign({ uniforms: etchU(1), vertexShader: SPHERE_VS, fragmentShader: ETCH_FS, side: T.FrontSide, depthTest: false, depthWrite: false }, premult)));
      this.etchBack.renderOrder = 2; this.etchFront.renderOrder = 3;
      this.scene.add(this.etchBack, this.etchFront);
      // 4 shell — writes depth so the bars behind the globe are hidden by it
      this.shell = new T.Mesh(sphere, mat(SPHERE_VS, SHELL_FS, Object.assign({}, premult, { depthTest: true, depthWrite: true })));
      this.shell.renderOrder = 4;
      this.scene.add(this.shell);

      // 5 bars
      this._initBars(premult);
    }

    _initBars(premult) {
      const list = this.data.countries;
      const n = list.length;
      const g = new T.CylinderGeometry(1, 1, 1, 6, 1, false);
      g.translate(0, 0.5, 0);
      const aH = new Float32Array(n), aF = new Float32Array(n), aV = new Float32Array(n), aSeed = new Float32Array(n);
      this.barTarget = new Float32Array(n);
      this.barGrow = new Float32Array(n).fill(1);
      this.barDelay = new Float32Array(n);
      this.barFocus = new Float32Array(n);
      this.barFocusTarget = new Float32Array(n);
      this.barAlpha = new Float32Array(n).fill(1);
      this.barAlphaTarget = new Float32Array(n).fill(1);
      const bars = (this.bars = new T.InstancedMesh(g, null, n));
      const pools = new T.InstancedMesh(this._poolGeometry(), null, n);
      const m4 = new T.Matrix4(), q = new T.Quaternion(), up = new T.Vector3(0, 1, 0), pos = new T.Vector3(), s = new T.Vector3(1, 1, 1), dir = new T.Vector3();
      const tips = new Float32Array(n * 3);
      this.barDirs = [];
      list.forEach((c, i) => {
        dirFromLatLng(c.lat, c.lng, dir);
        this.barDirs.push(dir.clone());
        q.setFromUnitVectors(up, dir);
        // turn the hexagon so one flat face looks north (consistent facets)
        const north = new T.Vector3(0, 1, 0).sub(dir.clone().multiplyScalar(dir.y)).normalize();
        const localX = new T.Vector3(1, 0, 0).applyQuaternion(q);
        const ang = Math.atan2(new T.Vector3().crossVectors(localX, north).dot(dir), localX.dot(north));
        q.premultiply(new T.Quaternion().setFromAxisAngle(dir, ang));
        pos.copy(dir).multiplyScalar(0.999);
        m4.compose(pos, q, s);
        bars.setMatrixAt(i, m4);
        pos.copy(dir).multiplyScalar(1.0015);
        m4.compose(pos, q, s);
        pools.setMatrixAt(i, m4);
        const v = Math.sqrt(c.ch / this.maxCh);
        aV[i] = v;
        aSeed[i] = Math.random();
        this.barTarget[i] = this.opts.barMin + (this.opts.barMax - this.opts.barMin) * v;
        aH[i] = this.barTarget[i];
      });
      this.aH = new T.InstancedBufferAttribute(aH, 1); this.aH.setUsage(35048); // DynamicDraw
      this.aF = new T.InstancedBufferAttribute(aF, 1); this.aF.setUsage(35048);
      g.setAttribute('aH', this.aH); g.setAttribute('aF', this.aF);
      g.setAttribute('aV', new T.InstancedBufferAttribute(aV, 1)); g.setAttribute('aSeed', new T.InstancedBufferAttribute(aSeed, 1));
      const U = this.U;
      const barU = Object.assign({}, U, { uOpacity: U.uBarOpacity });
      bars.material = new T.ShaderMaterial(Object.assign({ uniforms: barU, vertexShader: BAR_VS, fragmentShader: BAR_FS, depthTest: true, depthWrite: false, side: T.DoubleSide }, premult));
      bars.renderOrder = 6; bars.frustumCulled = false;
      this.scene.add(bars);
      // pools
      this.poolF = new T.InstancedBufferAttribute(new Float32Array(n), 1); this.poolF.setUsage(35048);
      this.poolA = new T.InstancedBufferAttribute(new Float32Array(n).fill(1), 1); this.poolA.setUsage(35048);
      pools.geometry.setAttribute('aF', this.poolF); pools.geometry.setAttribute('aA', this.poolA);
      pools.material = new T.ShaderMaterial(Object.assign({ uniforms: barU, vertexShader: POOL_VS, fragmentShader: POOL_FS, depthTest: true, depthWrite: false }, premult));
      pools.renderOrder = 5; pools.frustumCulled = false;
      this.pools = pools;
      this.scene.add(pools);
      // tips
      const tg = new T.BufferGeometry();
      this.tipPos = new T.Float32BufferAttribute(tips, 3); this.tipPos.setUsage(35048);
      this.tipF = new T.Float32BufferAttribute(new Float32Array(n), 1); this.tipF.setUsage(35048);
      this.tipA = new T.Float32BufferAttribute(new Float32Array(n).fill(1), 1); this.tipA.setUsage(35048);
      tg.setAttribute('position', this.tipPos); tg.setAttribute('aF', this.tipF); tg.setAttribute('aA', this.tipA);
      this.tips = new T.Points(tg, new T.ShaderMaterial(Object.assign({ uniforms: barU, vertexShader: TIP_VS, fragmentShader: TIP_FS, depthTest: true, depthWrite: false }, premult)));
      this.tips.renderOrder = 7; this.tips.frustumCulled = false;
      this.scene.add(this.tips);
      this._updateTips();
    }

    _poolGeometry() {
      const g = new T.PlaneGeometry(2, 2, 1, 1);
      return g;
    }

    _initCamera() {
      this.camera = new T.PerspectiveCamera(this.opts.fov, 1, 0.1, 100);
      this.camDir = new T.Vector3(0, 0.25, 1).normalize();
      this.camTarget = this.camDir.clone();
      this.camVel = new T.Vector3();
      this.dist = 4; this.distVel = 0; this.distK = 1;
      this.tilt = 0;
      this.horizon = 0; // degrees: > 0 puts the focused country near the top of a big disc (see focus())
      this.upFocus = null;
      this.camUp = new T.Vector3(0, 1, 0);
      this.maxSpeed = 2.4; // rad/s
      this.stiffness = 10;
      this.free = false;
      this._resize();
    }

    _initInput() {
      const el = this.renderer.domElement;
      let lastX = 0, lastY = 0, moved = 0, downT = 0;
      const ray = this._ray = { o: new T.Vector3(), d: new T.Vector3() };
      el.addEventListener('pointerdown', (e) => {
        this.dragging = true; this.free = true; moved = 0; downT = performance.now();
        lastX = e.clientX; lastY = e.clientY; el.setPointerCapture(e.pointerId);
        this.camVel.set(0, 0, 0); this.idleTime = 0;
        this.emit('interact');
      });
      el.addEventListener('pointermove', (e) => {
        if (this.dragging) {
          const dx = e.clientX - lastX, dy = e.clientY - lastY;
          lastX = e.clientX; lastY = e.clientY; moved += Math.abs(dx) + Math.abs(dy);
          const k = 2.2 / (this.frame.size * el.clientHeight);
          this._rotateCam(-dx * k, dy * k);
          this.camVel.set(0, 0, 0);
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
        } else if (this._dragVel) {
          this._inertia = { x: this._dragVel.x, y: this._dragVel.y };
        }
        this._dragVel = null;
      };
      el.addEventListener('pointerup', end);
      el.addEventListener('pointercancel', end);
      el.addEventListener('pointerleave', () => { if (!this.dragging && this.hoverCode) { this.setHover(null); this.emit('hover', null); } });
      el.addEventListener('wheel', (e) => { e.preventDefault(); this.distK = clamp(this.distK * Math.exp(e.deltaY * 0.0012), 0.55, 1.6); this.idleTime = 0; }, { passive: false });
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
      this.U.uScreen.value.set(w, h);
      this._applyFrame();
    }

    // ---------- public API
    on(ev, fn) { (this.listeners[ev] ??= []).push(fn); return this; }
    emit(ev, ...a) { (this.listeners[ev] || []).forEach((f) => f(...a)); }

    /** Stage rectangle (the 16:9 TV safe canvas) in CSS px; frame coordinates are relative to it. */
    setStage(rect) { this.stageRect = rect; this._applyFrame(); }

    setTheme(name, { duration = 900, immediate = false } = {}) {
      const th = typeof name === 'string' ? THEMES[name] : name;
      this.themeName = typeof name === 'string' ? name : 'custom';
      const map = {
        baseTop: 'uBaseTop', baseBottom: 'uBaseBottom', tint: 'uTint', photoBlur: 'uPhotoBlur', vignette: 'uVignette', grain: 'uGrain', halo: 'uHalo', haloColor: 'uHaloColor',
        shadow: 'uShadow', caustic: 'uCaustic', shadowColor: 'uShadowColor', causticColor: 'uCausticColor', ior: 'uIor', dispersion: 'uDispersion', frost: 'uFrost', absorb: 'uAbsorb',
        absorbColor: 'uAbsorbColor', milk: 'uMilk', milkColor: 'uMilkColor', innerGlow: 'uInnerGlow', innerGlowColor: 'uInnerGlowColor', backDist: 'uBackDist', thin: 'uThin', thinDepth: 'uThinDepth', ink: 'uInk', hi: 'uHi', mode: 'uMode', dotRows: 'uDotRows', jitter: 'uJitter',
        dotAmt: 'uDotAmt', fillAmt: 'uFillAmt', lineAmt: 'uLineAmt', coastAmt: 'uCoastAmt', nightAmt: 'uNightAmt', gratAmt: 'uGratAmt', heatAmt: 'uHeatAmt', heatColor: 'uHeatColor',
        shade: 'uShade', sparkle: 'uSparkle', backDim: 'uBackDim', hiFill: 'uHiFill', hiDots: 'uHiDots', hiLine: 'uHiLine', f0: 'uF0', envAmt: 'uEnvAmt', specAmt: 'uSpecAmt',
        boxAmt: 'uBoxAmt', rimAmt: 'uRimAmt', rimPow: 'uRimPow', causticIn: 'uCausticIn', darkRim: 'uDarkRim', irid: 'uIrid', envTop: 'uEnvTop', envMid: 'uEnvMid', envBottom: 'uEnvBottom',
        keyColor: 'uKeyColor', fillColor: 'uFillColor', rimColor: 'uRimColor', darkColor: 'uDarkColor', barColor: 'uBarColor', barHi: 'uBarHi', barMode: 'uBarMode', body: 'uBody',
        edge: 'uEdge', capAmt: 'uCapAmt', dim: 'uDim', poolColor: 'uPoolColor', poolAmt: 'uPoolAmt', poolMode: 'uPoolMode', tipColor: 'uTipColor', tipAmt: 'uTipAmt', tipMode: 'uTipMode',
      };
      const jobs = [];
      for (const [k, v] of Object.entries(th)) {
        if (k === 'grade') { jobs.push({ u: this.U.uGrade.value, to: new T.Vector4(...v), type: 'v4' }); continue; }
        if (k === 'dotSize') { jobs.push({ u: this.U.uDotSize.value, to: new T.Vector2(...v), type: 'v2' }); continue; }
        const un = map[k];
        if (!un) continue;
        const u = this.U[un];
        if (isColor(v)) jobs.push({ u: u.value, to: hexColor(v), type: 'color' });
        else if (un === 'uDotRows') u.value = v; // discrete: no tween
        else jobs.push({ uObj: u, to: v, type: 'num' });
      }
      const from = jobs.map((j) => (j.type === 'num' ? j.uObj.value : j.u.clone()));
      if (immediate || duration <= 0) {
        jobs.forEach((j) => { if (j.type === 'num') j.uObj.value = j.to; else j.u.copy(j.to); });
        return;
      }
      this.tween(duration, (t) => {
        jobs.forEach((j, i) => {
          if (j.type === 'num') j.uObj.value = mix(from[i], j.to, t);
          else if (j.type === 'color') j.u.copy(from[i]).lerp(j.to, t);
          else j.u.copy(from[i]).lerp(j.to, t);
        });
      }, ease.inOutCubic);
    }

    /** Patch individual theme values (animated), e.g. { photoBlur: 0, grade: [...] }. */
    tweak(values, opts) { this.setTheme(Object.assign({}, values), opts); }

    /** Place the globe: x, y = centre as a fraction of the stage, size = diameter / stage height. */
    setFrame(f, { duration = 1100, easeFn = ease.inOutCubic } = {}) {
      const to = Object.assign({}, this.frame, f);
      if (duration <= 0) { this.frame = to; this.frameTo = null; this._applyFrame(); return; }
      this.frameFrom = Object.assign({}, this.frame); this.frameTo = to; this.frameT = 0; this.frameDur = duration / 1000; this.frameEase = easeFn;
    }

    _stage() {
      if (this.stageRect) return this.stageRect;
      return { left: 0, top: 0, width: this.W, height: this.H };
    }

    _applyFrame() {
      if (!this.camera) return;
      const st = this._stage();
      const f = this.frame;
      const cx = st.left + f.x * st.width, cy = st.top + f.y * st.height;
      // angular radius so that the globe's diameter = f.size * stage height
      const ndcR = (f.size * st.height) / this.H; // radius in NDC (screen height = 2)
      const alpha = Math.atan(ndcR * Math.tan((this.camera.fov * DEG) / 2));
      this.baseDist = 1 / Math.sin(alpha);
      this.camera.setViewOffset(this.W, this.H, this.W / 2 - cx, this.H / 2 - cy, this.W, this.H);
      this.camera.updateProjectionMatrix();
      this.U.uGlobe.value.set(cx / this.W, 1 - cy / this.H, (f.size * st.height) / this.H / 2);
    }

    /** Fly to a country (great-circle spring). tilt (deg) lowers the camera so the country sits higher on the disk. */
    focus(code, { immediate = false, tilt = null, latOffset = 0, lngOffset = 0 } = {}) {
      const c = this.byCode.get(code);
      if (!c) return;
      if (tilt != null) this.tilt = tilt;
      this.free = false; this._inertia = null;
      if (this.horizon > 0) {
        // The country rises on the horizon, straight ahead: the camera hangs `horizon` degrees away from it on `side`
        // and turns so the country is up. A short hop keeps the heading (no roll, the D-pad stays predictable);
        // a long flight arrives from wherever the camera is, so the destination comes up ahead like on a real journey.
        // The first time, it approaches from the equator side, so the foreground is land rather than polar sea.
        const cd = dirFromLatLng(c.lat + latOffset, c.lng + lngOffset);
        const side = new T.Vector3();
        if (this._hzDir && !immediate) {
          const hop = Math.acos(clamp(this._hzDir.dot(cd), -1, 1));
          const from = hop < 0.45 ? this._hzSide : this.camDir;
          side.copy(from).addScaledVector(cd, -from.dot(cd));
        }
        if (side.lengthSq() < 1e-4) { const s = c.lat < -15 ? 1 : -1; side.set(0, s, 0).addScaledVector(cd, -cd.y * s); }
        if (side.lengthSq() < 1e-6) side.set(0, 0, 1);
        side.normalize();
        this._hzDir = cd; this._hzSide = side;
        const h = this.horizon * DEG;
        this.camTarget.copy(cd).multiplyScalar(Math.cos(h)).addScaledVector(side, Math.sin(h)).normalize();
        this.upFocus = cd;
      } else {
        this.upFocus = null;
        dirFromLatLng(clamp(c.lat - this.tilt + latOffset, -70, 72), c.lng + lngOffset, this.camTarget);
      }
      if (immediate) { this.camDir.copy(this.camTarget); this.camVel.set(0, 0, 0); }
      this.idleTime = 0;
    }

    /** Highlight a country: spreading light, ripple, bar focus. */
    select(code, { ripple = true } = {}) {
      const id = code ? this.idByCode.get(code) || 0 : 0;
      const U = this.U;
      if (this.focusCode === code) return;
      const prevIdx = this.focusCode ? this.byCode.get(this.focusCode)?.index : null;
      U.uPrev.value = U.uSel.value; U.uPrevT.value = U.uSelT.value * (U.uSelR.value > 0.2 ? 1 : 0.6);
      this.focusCode = code;
      U.uSel.value = id; U.uSelT.value = 1; this.selRadius = 0;
      const c = code ? this.byCode.get(code) : null;
      if (c) {
        dirFromLatLng(c.lat, c.lng, U.uSelC.value);
        if (ripple) { U.uRipple.value.set(U.uSelC.value.x, U.uSelC.value.y, U.uSelC.value.z, 0); this.rippleT = 0; }
      }
      this.barFocusTarget.fill(0);
      if (c) this.barFocusTarget[c.index] = 1;
      U.uFocusAny.value = c ? 1 : 0;
      this._selStart = this.time;
      if (prevIdx != null) this.emit('blurCountry', this.data.countries[prevIdx].c);
    }

    /** A ripple of light from a country without changing the selection. */
    pulse(code) {
      const c = this.byCode.get(code);
      if (!c) return;
      const v = dirFromLatLng(c.lat, c.lng);
      this.U.uRipple.value.set(v.x, v.y, v.z, 0); this.rippleT = 0;
    }

    setHover(code) {
      this.hoverCode = code;
      const id = code ? this.idByCode.get(code) || 0 : 0;
      if (id) { this.U.uHover.value = id; this._hoverTarget = 1; } else { this._hoverTarget = 0; }
    }

    /** Show only some bars (e.g. a region), others fade out. */
    setBarFilter(fn) {
      this.data.countries.forEach((c, i) => { this.barAlphaTarget[i] = !fn || fn(c) ? 1 : 0.08; });
    }

    setBarsVisible(v, { duration = 600 } = {}) {
      const from = this.U.uBarOpacity.value, to = v ? 1 : 0;
      this.tween(duration, (t) => { this.U.uBarOpacity.value = mix(from, to, t); }, ease.inOutCubic);
    }

    /** Animate the engraving/glass opacity (e.g. dim the globe under a sheet). */
    setGlobeOpacity(v, { duration = 700 } = {}) {
      const a = this.U.uOpacity.value, b = this.U.uShellFade.value;
      this.tween(duration, (t) => { this.U.uOpacity.value = mix(a, v, t); this.U.uShellFade.value = mix(b, v, t); this.U.uLensFade.value = mix(1, 1, t); }, ease.inOutCubic);
    }

    zoom(k, { duration = 1200 } = {}) {
      const from = this.distK;
      this.tween(duration, (t) => { this.distK = mix(from, k, t); }, ease.inOutCubic);
    }

    /** Crossfade the backdrop photo. img: HTMLImageElement | null. */
    setPhoto(img, { duration = 1400, kenBurns = true } = {}) {
      const U = this.U;
      // commit the running fade
      if (U.uPhotoMix.value > 0.5) { U.uPhotoA.value = U.uPhotoB.value; U.uPhotoAmtA.value = U.uPhotoAmtB.value; this.kbA = this.kbB; }
      U.uPhotoMix.value = 0;
      const tex = img ? this._texFor(img) : null;
      U.uPhotoB.value = tex || blankTexture();
      U.uPhotoAmtB.value = tex ? 1 : 0;
      this.kbB = { img, start: this.time, dir: Math.random() < 0.5 ? -1 : 1, aspect: img ? img.naturalWidth / img.naturalHeight : 16 / 9, kenBurns };
      if (tex) U.uPhotoTex.value.set(1 / img.naturalWidth, 1 / img.naturalHeight);
      const token = (this._photoToken = (this._photoToken || 0) + 1);
      this.tween(duration, (t) => { if (token === this._photoToken) U.uPhotoMix.value = t; }, ease.inOutSine);
    }

    _texFor(img) {
      this._texCache ??= new Map();
      if (this._texCache.has(img)) return this._texCache.get(img);
      const t = makeImageTexture(img);
      this._texCache.set(img, t);
      if (this._texCache.size > 8) {
        const [k, v] = this._texCache.entries().next().value;
        if (v !== this.U.uPhotoA.value && v !== this.U.uPhotoB.value) { v.dispose(); this._texCache.delete(k); }
      }
      return t;
    }

    /** Intro: crystal light sweep, engraving revealed from `code`, bars rising in a wave. */
    intro(code, { duration = 2600 } = {}) {
      const c = this.byCode.get(code) || this.data.countries[0];
      const U = this.U;
      const center = dirFromLatLng(c.lat, c.lng);
      U.uReveal.value.set(center.x, center.y, center.z, 0);
      U.uFade.value = 0; U.uOpacity.value = 1; U.uSweep.value = 0; U.uSweepAmt.value = 1.2;
      // camera starts far and a quarter turn away
      this.focus(c.c, { immediate: true });
      const start = dirFromLatLng(c.lat + 8, c.lng - 55);
      this.camDir.copy(start);
      this.distK = 1.9; this.dist = this.baseDist * 1.9;
      this.zoom(1, { duration: duration * 1.1 });
      this.data.countries.forEach((k, i) => {
        const a = Math.acos(clamp(this.barDirs[i].dot(center), -1, 1));
        this.barDelay[i] = 0.55 + a * 0.42 + Math.random() * 0.08;
        this.barGrow[i] = 0;
      });
      this._introStart = this.time;
      this.tween(900, (t) => { U.uFade.value = t; }, ease.outCubic);
      this.tween(duration, (t) => { U.uReveal.value.w = t * 3.6; }, ease.inOutSine, () => { U.uReveal.value.w = 9; });
      this.tween(1900, (t) => { U.uSweep.value = t; }, ease.inOutCubic);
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

    /** Country under a screen point (bars first, then the land under the glass). */
    pickAt(x, y) {
      const rect = this.renderer.domElement.getBoundingClientRect();
      const nx = ((x - rect.left) / rect.width) * 2 - 1, ny = -((y - rect.top) / rect.height) * 2 + 1;
      // bars: distance to the projected bar segment
      let best = null, bestD = 14;
      const camN = this.camera.position.clone().normalize();
      const a = new T.Vector3(), b = new T.Vector3();
      this.data.countries.forEach((c, i) => {
        if (this.barDirs[i].dot(camN) < 0.05) return;
        a.copy(this.barDirs[i]).project(this.camera);
        b.copy(this.barDirs[i]).multiplyScalar(1 + this.aH.array[i]).project(this.camera);
        const ax = (a.x * 0.5 + 0.5) * rect.width, ay = (-a.y * 0.5 + 0.5) * rect.height, bx = (b.x * 0.5 + 0.5) * rect.width, by = (-b.y * 0.5 + 0.5) * rect.height;
        const px = x - rect.left, py = y - rect.top;
        const vx = bx - ax, vy = by - ay, l2 = vx * vx + vy * vy || 1;
        const t = clamp(((px - ax) * vx + (py - ay) * vy) / l2, 0, 1);
        const d = Math.hypot(px - (ax + vx * t), py - (ay + vy * t));
        if (d < bestD) { bestD = d; best = c.c; }
      });
      if (best) return best;
      // land: ray / unit sphere
      const o = this.camera.position.clone();
      const dir = new T.Vector3(nx, ny, 0.5).unproject(this.camera).sub(o).normalize();
      const bq = o.dot(dir), cq = o.lengthSq() - 1, disc = bq * bq - cq;
      if (disc < 0) return null;
      const t = -bq - Math.sqrt(disc);
      const p = o.add(dir.multiplyScalar(t)).normalize();
      const { lat, lng } = latLngFromDir(p);
      const u = (lng / 360 + 0.5), v = (0.5 - lat / 180);
      const px = Math.min(this.geoW - 1, Math.floor(u * this.geoW)), py = Math.min(this.geoH - 1, Math.floor(v * this.geoH));
      const id = this.idMap[py * this.geoW + px];
      if (!id) return null;
      const iso = this.featureIso[id - 1];
      return this.byCode.has(iso) ? iso : null;
    }

    /** D-pad on the globe: the best country in a screen direction from `code`. */
    /**
     * The country a D-pad press leads to. Directions are taken on the globe itself, in a frame laid on the surface at
     * the country as the settled camera will show it: north up and east right, or on a horizon view the way ahead
     * up. So they hold near the limb, on a horizon (where screen space squeezes north–south into a thin band) and
     * while the camera is still flying.
     */
    neighbor(code, dir) {
      const c0 = this.byCode.get(code);
      if (!c0) return null;
      const n = this.barDirs[c0.index];
      const up = new T.Vector3();
      if (this.upFocus && this._hzSide) up.copy(this._hzSide).negate();
      else up.set(0, 1, 0);
      up.addScaledVector(n, -up.dot(n));
      if (up.lengthSq() < 1e-6) { up.setFromMatrixColumn(this.camera.matrixWorld, 1); up.addScaledVector(n, -up.dot(n)); }
      up.normalize();
      const right = new T.Vector3().crossVectors(up, n).normalize();
      const view = this.camTarget.clone().normalize();
      const dv = { left: [-1, 0], right: [1, 0], up: [0, 1], down: [0, -1] }[dir];
      const v = new T.Vector3();
      let best = null, bestScore = Infinity;
      for (const c of this.data.countries) {
        if (c.c === code) continue;
        const d0 = this.barDirs[c.index];
        if (d0.dot(view) < 0.25) continue; // out of sight once the camera has arrived
        const d = Math.acos(clamp(d0.dot(n), -1, 1));
        if (d < 0.004 || d > 0.8) continue; // no leaps across oceans
        v.copy(d0).addScaledVector(n, -d0.dot(n));
        const len = v.length();
        if (len < 1e-6) continue;
        const x = (v.dot(right) / len) * d, y = (v.dot(up) / len) * d;
        const cos = (x * dv[0] + y * dv[1]) / d;
        if (cos < 0.5) continue; // within ±60°
        const off = Math.abs(x * dv[1] - y * dv[0]);
        const score = d + off * 1.6 - Math.sqrt(c.ch) * 0.0024;
        if (score < bestScore) { bestScore = score; best = c.c; }
      }
      return best;
    }

    tween(durationMs, fn, easeFn = ease.inOutCubic, done) {
      const tw = { t: 0, d: durationMs / 1000, fn, easeFn, done };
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

      // tweens
      for (let i = this.tweens.length - 1; i >= 0; i--) {
        const tw = this.tweens[i];
        tw.t += dt;
        const k = clamp(tw.t / tw.d, 0, 1);
        tw.fn(tw.easeFn(k));
        if (k >= 1) { this.tweens.splice(i, 1); tw.done && tw.done(); }
      }

      // frame tween
      if (this.frameTo) {
        this.frameT = Math.min(1, this.frameT + dt / this.frameDur);
        const k = this.frameEase(this.frameT);
        for (const key of ['x', 'y', 'size']) this.frame[key] = mix(this.frameFrom[key], this.frameTo[key], k);
        this._applyFrame();
        if (this.frameT >= 1) this.frameTo = null;
      }

      this._updateCamera(dt);
      this._updateSelection(dt);
      this._updateBars(dt);
      this._updateKenBurns();

      U.uViewProj.value.multiplyMatrices(this.camera.projectionMatrix, this.camera.matrixWorldInverse);
      this.emit('frame', dt);
    }

    _updateCamera(dt) {
      // inertia after a drag
      if (this._inertia && !this.dragging) {
        this._rotateCam(this._inertia.x * dt, this._inertia.y * dt);
        const damp = Math.exp(-dt * 3.2);
        this._inertia.x *= damp; this._inertia.y *= damp;
        if (Math.abs(this._inertia.x) + Math.abs(this._inertia.y) < 0.002) this._inertia = null;
      }
      // idle spin
      if (this.autoSpin && this.idleTime > this.autoSpin && !this.dragging) {
        const k = clamp((this.idleTime - this.autoSpin) / 3, 0, 1);
        this.camTarget.applyAxisAngle(new T.Vector3(0, 1, 0), dt * 0.05 * ease.inOutSine(k));
      }
      let angle = 0;
      if (!this.dragging) {
        // spring towards the target on the sphere
        const axis = new T.Vector3().crossVectors(this.camDir, this.camTarget);
        const s = axis.length(), c = this.camDir.dot(this.camTarget);
        angle = Math.atan2(s, c);
        if (s > 1e-6) axis.multiplyScalar(1 / s);
        const k = this.stiffness, damping = 2 * Math.sqrt(k) * 1.0;
        const acc = axis.multiplyScalar(angle * k).sub(this.camVel.clone().multiplyScalar(damping));
        this.camVel.addScaledVector(acc, dt);
        // no roll: keep velocity perpendicular to the view direction
        this.camVel.addScaledVector(this.camDir, -this.camVel.dot(this.camDir));
        const sp = this.camVel.length();
        if (sp > this.maxSpeed) this.camVel.multiplyScalar(this.maxSpeed / sp);
        const w = this.camVel.length();
        if (w > 1e-7) this.camDir.applyAxisAngle(this.camVel.clone().normalize(), w * dt).normalize();
        if (!this.upFocus && Math.abs(this.camDir.y) > 0.95) { this.camDir.y = Math.sign(this.camDir.y) * 0.95; this.camDir.normalize(); }
      }
      this.flightAngle = angle;
      // distance: pull back mid-journey, a cinematic arc
      const hump = 1 + 0.42 * Math.pow(clamp(angle / 1.6, 0, 1), 0.8);
      const goal = this.baseDist * this.distK * hump;
      const kd = 9, dd = 2 * Math.sqrt(kd);
      this.distVel += ((goal - this.dist) * kd - this.distVel * dd) * dt;
      this.dist += this.distVel * dt;
      this.camera.position.copy(this.camDir).multiplyScalar(this.dist);
      // camera "up": world up normally; in horizon mode, towards the focused country
      const wantUp = this._wantUp ??= new T.Vector3();
      if (this.upFocus) wantUp.copy(this.upFocus).addScaledVector(this.camDir, -this.upFocus.dot(this.camDir));
      else wantUp.set(0, 1, 0).addScaledVector(this.camDir, -this.camDir.y);
      if (wantUp.lengthSq() > 1e-6) { wantUp.normalize(); this.camUp.lerp(wantUp, Math.min(1, dt * 4)).normalize(); }
      this.camera.up.copy(this.camUp);
      this.camera.lookAt(0, 0, 0);
      this.camera.updateMatrixWorld();
      // key/fill lights stay put in view space; nothing to update
    }

    _updateSelection(dt) {
      const U = this.U;
      // spreading light
      if (U.uSel.value) {
        this.selRadius = Math.min(3.2, this.selRadius + dt * (0.6 + this.selRadius * 2.2));
        U.uSelR.value = this.selRadius;
      }
      U.uPrevT.value = Math.max(0, U.uPrevT.value - dt * 2.6);
      // ripple
      if (this.rippleT != null) {
        this.rippleT += dt;
        const k = this.rippleT / 2.2;
        U.uRipple.value.w = ease.outCubic(Math.min(1, k)) * 1.25;
        U.uRippleAmt.value = 0.55 * Math.pow(1 - Math.min(1, k), 1.6);
        if (k >= 1) this.rippleT = null;
      }
      // hover
      const ht = this._hoverTarget || 0;
      U.uHoverT.value += (ht - U.uHoverT.value) * Math.min(1, dt * 10);
    }

    _updateBars(dt) {
      const n = this.data.countries.length;
      const aH = this.aH.array, aF = this.aF.array, pF = this.poolF.array, pA = this.poolA.array, tF = this.tipF.array, tA = this.tipA.array;
      const intro = this._introStart != null ? this.time - this._introStart : 99;
      const kf = Math.min(1, dt * 7);
      for (let i = 0; i < n; i++) {
        let g = 1;
        if (intro < 6) {
          const t = clamp((intro - this.barDelay[i]) / 0.9, 0, 1);
          g = t <= 0 ? 0 : ease.outBack(t);
        }
        // focused bar rises a touch, others relax
        const f = (this.barFocus[i] += (this.barFocusTarget[i] - this.barFocus[i]) * kf);
        this.barAlpha[i] += (this.barAlphaTarget[i] - this.barAlpha[i]) * kf;
        aH[i] = this.barTarget[i] * g * (1 + f * 0.08);
        aF[i] = f; pF[i] = f; tF[i] = f;
        pA[i] = this.barAlpha[i] * Math.min(1, g * 2); tA[i] = this.barAlpha[i] * (g > 0.98 ? 1 : g);
      }
      this.aH.needsUpdate = true; this.aF.needsUpdate = true; this.poolF.needsUpdate = true; this.poolA.needsUpdate = true; this.tipF.needsUpdate = true; this.tipA.needsUpdate = true;
      this._updateTips();
    }

    _updateTips() {
      const arr = this.tipPos.array, aH = this.aH.array;
      for (let i = 0; i < this.barDirs.length; i++) {
        const d = this.barDirs[i], h = 1 + aH[i] + 0.004;
        arr[i * 3] = d.x * h; arr[i * 3 + 1] = d.y * h; arr[i * 3 + 2] = d.z * h;
      }
      this.tipPos.needsUpdate = true;
    }

    _updateKenBurns() {
      const U = this.U;
      const set = (kb, cover) => {
        const sa = this.W / this.H;
        const ia = kb ? kb.aspect : 16 / 9;
        let sx = 1, sy = 1;
        if (ia > sa) sx = sa / ia; else sy = ia / sa;
        let z = 1.06, px = 0, py = 0;
        if (kb && kb.kenBurns) {
          const t = (this.time - kb.start) / 26;
          const k = ease.inOutSine(clamp(t, 0, 1));
          z = mix(1.10, 1.02, k);
          px = kb.dir * mix(-0.012, 0.012, k);
          py = mix(0.006, -0.006, k);
        }
        sx /= z; sy /= z;
        cover.set(sx, sy, (1 - sx) / 2 + px, (1 - sy) / 2 + py);
      };
      set(this.kbA, U.uCoverA.value);
      set(this.kbB, U.uCoverB.value);
    }

    _adaptQuality(dt) {
      if (this.opts.quality !== 'auto') return;
      const p = this._perf;
      p.acc += dt; p.n++;
      if (p.acc < 2) return;
      const avg = p.acc / p.n;
      p.acc = 0; p.n = 0;
      if (avg > 1 / 42 && this.pixelRatio > 1) {
        this.pixelRatio = Math.max(1, this.pixelRatio - 0.25);
        this.renderer.setPixelRatio(this.pixelRatio);
        this.U.uPixelRatio.value = this.pixelRatio;
        this._resize();
      }
    }

    /** Run the simulation forward (no rendering) — used by tests and screenshots. */
    advance(seconds, step = 1 / 60) {
      const save = this._last;
      for (let t = 0; t < seconds; t += step) this._tick(step);
      this._last = save;
    }

    stats() { return { pixelRatio: this.pixelRatio, calls: this.renderer.info.render.calls, triangles: this.renderer.info.render.triangles }; }
  }

  GlassGlobe.THEMES = THEMES;
  GlassGlobe.ease = ease;
  GlassGlobe.dirFromLatLng = dirFromLatLng;
  window.GlassGlobe = GlassGlobe;
})();
