// The picture behind the Home look "Sky", drawn with plain WebGL2 (no library): the sky, the dust of far stars, the
// rivers of time, the flock, and one light per real thing. It only draws: what is where comes from lib/sky.ts.
//
// How one picture is made: the sky goes into a small texture (a third of the size, and only a few times a second: it
// barely moves), all lights are added up in a second one, that one is blurred twice for the glow, and the last step
// puts the three together on the screen.

import { KNOTS, type Geo, type Rgb } from "./sky";

export type Light = { key: string; x: number; y: number; size: number; colour: Rgb; pulse: number };
export type Scene = {
  geo: Geo; sun: [number, number]; top: Rgb; low: Rgb; night: number; lights: Light[];
  rivers: { dir: 1 | -1; x: number; len: number; colour: Rgb; knots: [number, number][] }[]; // knots: place 0..1, width 0..1
  lit: string | null; // the star that is pointed at, focused or open
};
export type SkyPicture = { show: (s: Scene) => void; still: (on: boolean) => void; dispose: () => void;
  /** for measuring: how sharp it draws now (1 = full), pictures drawn so far, the size of the picture in pixels */
  stats: () => { quality: number; frames: number; width: number; height: number; gpu: string } };

const FRAME = 24; // ms: a slow sky does not need more than ~30 pictures a second (every second one of a 60 Hz screen)
const MAX_SCALE = 1.5; // sharper than this nobody sees in soft lights
const MAX_PIXELS = 2_400_000; // a 4K window is drawn a little softer instead of four times as heavy
const LEAST = 0.4; // the lowest sharpness a slow computer goes down to
const STEP = 0.15;
const SKY_EVERY = 6; // the sky itself is drawn again every so many pictures
const FLOCK = 16000, FLOCK_PHONE = 8000, RIVER = 9000, DUST = 1600;

const HEAD = "#version 300 es\nprecision highp float;\n";
const FLOCK_V = HEAD + `
in vec4 a; in vec4 b; out vec3 vC;
uniform vec2 uRes, uC; uniform float uT, uDpr, uS, uForm, uGain;
void main() {
  float u = a.x * 2. - 1., v = a.y * 2. - 1.;
  v = sign(v) * pow(abs(v), 1.35);
  vec3 p = vec3(u * 1.55, v * .62 * (1. - .55 * u * u), (a.z - .5) * .16); // a veil, folded by slow waves of four sizes
  p += .52 * sin(p.yzx * 1.7 + vec3(uT * .31, uT * .23 + 1.7, uT * .27 + 4.));
  p += .30 * sin(p.zxy * 2.9 + vec3(uT * .41 + 2., -uT * .37, uT * .33));
  p += .15 * sin(p.yzx * 5.3 + vec3(-uT * .6, uT * .52 + 1., uT * .47));
  p += .05 * sin(p.zxy * 12. + uT * .9);
  float r = uT * .13; p.xz = mat2(cos(r), -sin(r), sin(r), cos(r)) * p.xz;
  p.y *= .82;
  // the dotted V of the logo: the bigger the dot, the more lights go to it
  float k = a.w * 5.; vec2 dot5 = k < .55 ? vec2(-1.15, -1.05) : k < 1.1 ? vec2(1.15, -1.05) : k < 2. ? vec2(-.6, -.15) : k < 2.9 ? vec2(.6, -.15) : vec2(0., 1.);
  float rad = k < 1.1 ? .2 : k < 2.9 ? .26 : .37, an = b.w * 6.2832 + uT * .4, far = sqrt(b.z) * rad;
  p = mix(p, vec3(dot5 + vec2(cos(an), sin(an)) * far, (a.z - .5) * rad), smoothstep(b.x * .4, b.x * .4 + .6, uForm));
  vec2 q = uC + p.xy * uS * 1.25 / (1.25 + .3 * p.z);
  float near = clamp(.5 - p.z * .42, 0., 1.);
  gl_Position = vec4(q.x / uRes.x * 2. - 1., 1. - q.y / uRes.y * 2., 0., 1.);
  gl_PointSize = max(1., mix(1.3, 2.7, near) * uDpr * (1. + .35 * step(.985, b.x)));
  vec3 c = mix(vec3(.62, .13, .035), vec3(1., .37, .09), near);
  vC = mix(c, vec3(1., .74, .42), smoothstep(.62, 1., near) * .75) * mix(.16, .62, near) * uGain;
}`;
const RIVER_V = HEAD + `
in vec4 a; in vec4 b; out vec3 vC;
uniform vec2 uRes, uKn[${KNOTS}]; uniform float uT, uDpr, uDir, uX, uL, uY, uAmp, uM; uniform vec3 uCol;
void main() {
  float f = fract(a.x + uT * (.006 + .008 * a.z)), d = (uDir < 0. ? 1. - f : f) * 1.1; // money coming in flows towards "now"
  float w = 3.; for (int i = 0; i < ${KNOTS}; i++) { float z = (d - uKn[i].x) / .06; w = max(w, 3. + uKn[i].y * 17. * exp(-z * z)); }
  float g = (a.y + a.w + b.x + b.y - 2.) * 1.1;
  float x = uX + uDir * d * uL, y = uY + sin(d * 5. + (uDir > 0. ? 2.2 : .4)) * uAmp + g * w * uM * (1. + .25 * sin(uT * .7 + d * 14. + b.z * 2.));
  gl_Position = vec4(x / uRes.x * 2. - 1., 1. - y / uRes.y * 2., 0., 1.);
  gl_PointSize = max(1., (1.1 + 1.3 * b.w) * uDpr);
  vC = uCol * (.10 + .42 * exp(-g * g * 3.)) * smoothstep(0., .04, d) * (1. - smoothstep(1., 1.1, d)) * (.65 + .35 * sin(uT * 2. * b.z + b.w * 40.));
}`;
const DUST_V = HEAD + `
in vec4 a; in vec4 b; out vec3 vC; uniform vec2 uRes; uniform float uT, uDpr, uDay, uHz;
void main() {
  vec2 p = vec2(a.x, a.y * uHz);
  gl_Position = vec4(p.x * 2. - 1., 1. - p.y * 2., 0., 1.);
  gl_PointSize = max(1., (1. + 1.7 * a.w * a.w) * uDpr);
  vC = mix(vec3(.62, .75, 1.), vec3(1., .82, .62), b.x) * (.1 + .5 * a.w * a.w) * (.7 + .3 * sin(uT * (.5 + b.y * 1.6) + b.z * 40.)) * uDay * (1. - .7 * a.y);
}`;
const DOT_F = HEAD + `in vec3 vC; out vec4 o; void main() { vec2 q = gl_PointCoord * 2. - 1.; float r = dot(q, q); if (r > 1.) discard; o = vec4(vC * (1. - r) * (1. - r * .4), 1.); }`;
const STAR_V = HEAD + `
in vec4 a; in vec4 b; out vec3 vC; uniform vec2 uRes; uniform float uDpr;
void main() { gl_Position = vec4(a.x / uRes.x * 2. - 1., 1. - a.y / uRes.y * 2., 0., 1.); gl_PointSize = a.z * 11. * uDpr; vC = b.rgb * a.w; }`;
const STAR_F = HEAD + `
in vec3 vC; out vec4 o;
void main() {
  vec2 q = gl_PointCoord * 2. - 1.; float r = length(q); if (r > 1.) discard;
  float e = (1. - r) * (1. - r), core = exp(-r * r * 190.) * 3.2, halo = .018 / (r * r * 6. + .06) * e;
  float ray = (exp(-abs(q.x) * 85.) * exp(-abs(q.y) * 6.5) + exp(-abs(q.y) * 85.) * exp(-abs(q.x) * 6.5)) * .55 * e;
  o = vec4(mix(vC, vec3(max(vC.r, max(vC.g, vC.b))), .55) * core + vC * (halo + ray), 1.);
}`;
const QUAD_V = HEAD + `out vec2 uv; void main() { vec2 p = vec2((gl_VertexID << 1) & 2, gl_VertexID & 2); uv = p; gl_Position = vec4(p * 2. - 1., 0., 1.); }`;
const SKY_F = HEAD + `
in vec2 uv; out vec4 o; uniform vec2 uRes, uSun; uniform vec3 uTop, uLow; uniform float uT, uHz, uNight;
float h(vec2 p) { p = fract(p * vec2(123.34, 456.21)); p += dot(p, p + 45.32); return fract(p.x * p.y); }
float n(vec2 p) { vec2 i = floor(p), f = fract(p); f = f * f * (3. - 2. * f); return mix(mix(h(i), h(i + vec2(1, 0)), f.x), mix(h(i + vec2(0, 1)), h(i + vec2(1, 1)), f.x), f.y); }
float fbm(vec2 p) { float s = 0., k = .5; for (int i = 0; i < 4; i++) { s += k * n(p); p = mat2(1.6, 1.2, -1.2, 1.6) * p; k *= .5; } return s; }
void main() {
  vec2 p = vec2(uv.x * uRes.x, (1. - uv.y) * uRes.y); float y = p.y / uHz;
  vec3 c = mix(uTop, uLow, pow(clamp(y, 0., 1.), 3.2));
  vec2 q = p / uRes.y * 2.3; float w = fbm(q + vec2(uT * .006, 0.)), m = fbm(q * 1.4 + w * 1.7 - uT * .004);
  c *= .72 + .62 * m; c += mix(uLow, vec3(.12, .16, .34), .55) * pow(m, 3.) * .75 * (1. - clamp(y, 0., 1.)) * (.45 + uNight * .55);
  float d = distance(p, uSun) / uRes.y; c += (uLow * 1.2 + vec3(.2, .09, .03)) * (.055 / (d * d * 26. + .11)) * (1. - uNight * .55);
  if (y > 1.) { float k = y - 1.; c = mix(uLow * .6, uTop * .42, smoothstep(0., .2, k)); c *= .7 + .55 * n(vec2(p.x * .008, k * 90. + uT * .25)); }
  else c += uLow * .5 * exp(-(1. - y) * 26.);
  o = vec4(max(c, 0.), 1.);
}`;
const BLUR_F = HEAD + `in vec2 uv; out vec4 o; uniform sampler2D t; uniform vec2 d;
void main() {
  vec3 c = texture(t, uv).rgb * .227;
  c += (texture(t, uv + d * 1.385).rgb + texture(t, uv - d * 1.385).rgb) * .316;
  c += (texture(t, uv + d * 3.23).rgb + texture(t, uv - d * 3.23).rgb) * .0703; o = vec4(c, 1.);
}`;
const OUT_F = HEAD + `
in vec2 uv; out vec4 o; uniform sampler2D tSky, tLight, tNear, tFar;
float h(vec2 p) { p = fract(p * vec2(443.897, 441.423)); p += dot(p, p.yx + 19.19); return fract((p.x + p.y) * p.x); }
void main() {
  vec3 g = texture(tLight, uv).rgb + texture(tNear, uv).rgb * .75 + texture(tFar, uv).rgb * .9;
  vec3 c = texture(tSky, uv).rgb * (1. - .6 * dot(uv - .5, uv - .5)) + g; c = pow(1. - exp(-c * 1.35), vec3(.94));
  o = vec4(c + (h(gl_FragCoord.xy) - .5) / 110., 1.); // a little grain, so the dark colours show no stripes
}`;

type Program = { p: WebGLProgram; u: Record<string, WebGLUniformLocation | null> };
type Target = { t: WebGLTexture; f: WebGLFramebuffer; w: number; h: number };
let greeted = false; // the flock gathers as the V once per opened app, not on every visit to Home

/** Draw into `holder`. null = this computer cannot (no WebGL2, only a slow software one, or a shader that does not
 *  build); `onLost`: the graphics card took the picture away later. In both cases the page shows the look without it. */
export function createSky(holder: HTMLElement, onLost: () => void): SkyPicture | null {
  const canvas = document.createElement("canvas");
  const gl = canvas.getContext("webgl2", { antialias: false, alpha: false, depth: false, stencil: false, failIfMajorPerformanceCaveat: true });
  if (!gl) return null;
  // room for light brighter than white; the packed kind (three small numbers in 32 bits) halves the memory traffic,
  // and that is what an integrated graphics card is slow at
  const packed = !!gl.getExtension("EXT_color_buffer_float"), deep = packed || !!gl.getExtension("EXT_color_buffer_half_float");

  const program = (vs: string, fs: string): Program => {
    const p = gl.createProgram()!;
    for (const [type, text] of [[gl.VERTEX_SHADER, vs], [gl.FRAGMENT_SHADER, fs]] as [number, string][]) {
      const s = gl.createShader(type)!;
      gl.shaderSource(s, text);
      gl.compileShader(s);
      gl.attachShader(p, s);
      gl.deleteShader(s); // goes away together with the program
    }
    gl.bindAttribLocation(p, 0, "a");
    gl.bindAttribLocation(p, 1, "b");
    gl.linkProgram(p);
    if (!gl.getProgramParameter(p, gl.LINK_STATUS)) throw new Error(`sky shader: ${gl.getProgramInfoLog(p) || "did not build"}`);
    const u: Program["u"] = {};
    for (let i = 0; i < gl.getProgramParameter(p, gl.ACTIVE_UNIFORMS); i++) {
      const name = gl.getActiveUniform(p, i)!.name;
      u[name.replace("[0]", "")] = gl.getUniformLocation(p, name);
    }
    return { p, u };
  };
  /** Points with two groups of four numbers each. */
  const points = (data: Float32Array, use: number) => {
    const v = gl.createVertexArray(), b = gl.createBuffer();
    gl.bindVertexArray(v);
    gl.bindBuffer(gl.ARRAY_BUFFER, b);
    gl.bufferData(gl.ARRAY_BUFFER, data, use);
    for (const i of [0, 1]) {
      gl.enableVertexAttribArray(i);
      gl.vertexAttribPointer(i, 4, gl.FLOAT, false, 32, i * 16);
    }
    return { v, b };
  };
  const target = (width: number, height: number, fine = false): Target => {
    const t = gl.createTexture()!, f = gl.createFramebuffer()!, w = Math.max(1, Math.round(width)), h = Math.max(1, Math.round(height));
    gl.bindTexture(gl.TEXTURE_2D, t);
    if (packed && !fine) gl.texImage2D(gl.TEXTURE_2D, 0, gl.R11F_G11F_B10F, w, h, 0, gl.RGB, gl.HALF_FLOAT, null);
    else gl.texImage2D(gl.TEXTURE_2D, 0, deep ? gl.RGBA16F : gl.RGBA8, w, h, 0, gl.RGBA, deep ? gl.HALF_FLOAT : gl.UNSIGNED_BYTE, null);
    for (const [k, v] of [[gl.TEXTURE_MIN_FILTER, gl.LINEAR], [gl.TEXTURE_MAG_FILTER, gl.LINEAR], [gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE], [gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE]])
      gl.texParameteri(gl.TEXTURE_2D, k, v);
    gl.bindFramebuffer(gl.FRAMEBUFFER, f);
    gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, t, 0);
    return { t, f, w, h };
  };

  let flock: Program, river: Program, dust: Program, star: Program, sky: Program, blur: Program, out: Program;
  try {
    flock = program(FLOCK_V, DOT_F); river = program(RIVER_V, DOT_F); dust = program(DUST_V, DOT_F); star = program(STAR_V, STAR_F);
    sky = program(QUAD_V, SKY_F); blur = program(QUAD_V, BLUR_F); out = program(QUAD_V, OUT_F);
  } catch (e) {
    console.warn(e);
    gl.getExtension("WEBGL_lose_context")?.loseContext();
    return null;
  }
  const random = points(Float32Array.from({ length: FLOCK * 8 }, Math.random), gl.STATIC_DRAW);
  const stars = points(new Float32Array(8), gl.DYNAMIC_DRAW), empty = gl.createVertexArray();
  let rt: Record<"sky" | "light" | "a" | "b" | "c" | "d", Target> | null = null;

  let scene: Scene | null = null, scale = 1, quality = 1, calm = false;
  let raf = 0, last = 0, age = 0, t = 12, drawn = 0, skyAge = SKY_EVERY, slow = 0, counted = 0, good = 0, patience = 8;
  const intro = !greeted, seen = new Map<string, number>(); // when each star appeared, for its soft start

  const drop = () => {
    if (rt) for (const x of Object.values(rt)) {
      gl.deleteTexture(x.t);
      gl.deleteFramebuffer(x.f);
    }
    rt = null;
  };
  const resize = () => {
    if (!scene) return;
    const { w, h } = scene.geo;
    scale = Math.min(MAX_SCALE, window.devicePixelRatio || 1, Math.sqrt(MAX_PIXELS / (w * h))) * quality;
    const W = Math.max(1, Math.round(w * scale)), H = Math.max(1, Math.round(h * scale));
    if (rt && canvas.width === W && canvas.height === H) return;
    canvas.width = W;
    canvas.height = H;
    drop();
    rt = { sky: target(W / 3, H / 3, true), light: target(W, H), a: target(W / 3, H / 3), b: target(W / 3, H / 3), c: target(W / 10, H / 10), d: target(W / 10, H / 10) };
    skyAge = SKY_EVERY;
  };

  const into = (p: Program, to: Target | null) => {
    gl.useProgram(p.p);
    gl.bindFramebuffer(gl.FRAMEBUFFER, to ? to.f : null);
    gl.viewport(0, 0, to ? to.w : canvas.width, to ? to.h : canvas.height);
  };
  const fill = () => {
    gl.bindVertexArray(empty);
    gl.drawArrays(gl.TRIANGLES, 0, 3);
  };
  const use = (unit: number, from: Target, at: WebGLUniformLocation | null) => {
    gl.activeTexture(gl.TEXTURE0 + unit);
    gl.bindTexture(gl.TEXTURE_2D, from.t);
    gl.uniform1i(at, unit);
  };
  const soften = (from: Target, to: Target, x: number, y: number) => {
    into(blur, to);
    use(0, from, blur.u.t);
    gl.uniform2f(blur.u.d, x / to.w, y / to.h);
    fill();
  };

  const draw = () => {
    if (!scene || !rt || gl.isContextLost()) return;
    const { geo: g, sun, night } = scene, horizon = g.riverY - 14;
    if (++skyAge >= SKY_EVERY) {
      skyAge = 0;
      gl.disable(gl.BLEND);
      into(sky, rt.sky);
      gl.uniform2f(sky.u.uRes, g.w, g.h);
      gl.uniform2f(sky.u.uSun, sun[0], sun[1]);
      gl.uniform3fv(sky.u.uTop, scene.top.map((v) => v * (0.85 - 0.43 * night)));
      gl.uniform3fv(sky.u.uLow, scene.low.map((v) => v * (0.7 - 0.2 * night)));
      gl.uniform1f(sky.u.uT, t);
      gl.uniform1f(sky.u.uHz, horizon);
      gl.uniform1f(sky.u.uNight, night);
      fill();
    }

    // every light is added to the ones before it
    gl.enable(gl.BLEND);
    gl.blendFunc(gl.ONE, gl.ONE);
    into(dust, rt.light);
    gl.clearColor(0, 0, 0, 1);
    gl.clear(gl.COLOR_BUFFER_BIT);
    gl.bindVertexArray(random.v);
    gl.uniform1f(dust.u.uT, t);
    gl.uniform1f(dust.u.uDpr, scale);
    gl.uniform1f(dust.u.uDay, 0.3 + 1.25 * night);
    gl.uniform1f(dust.u.uHz, horizon / g.h);
    gl.drawArrays(gl.POINTS, 0, g.phone ? DUST / 2 : DUST);

    if (scene.rivers.length) {
      const u = river.u;
      gl.useProgram(river.p);
      gl.uniform2f(u.uRes, g.w, g.h);
      gl.uniform1f(u.uT, t);
      gl.uniform1f(u.uDpr, scale);
      gl.uniform1f(u.uY, g.riverY);
      gl.uniform1f(u.uAmp, g.amp);
      gl.uniform1f(u.uM, g.phone ? 0.6 : 1);
      const each = Math.round((g.phone ? RIVER / 2 : RIVER) / scene.rivers.length);
      scene.rivers.forEach((r, i) => {
        const knots = new Float32Array(KNOTS * 2);
        r.knots.slice(0, KNOTS).forEach(([at, wide], j) => knots.set([at, wide], j * 2));
        gl.uniform2fv(u.uKn, knots);
        gl.uniform1f(u.uDir, r.dir);
        gl.uniform1f(u.uX, r.x);
        gl.uniform1f(u.uL, r.len);
        gl.uniform3fv(u.uCol, r.colour);
        gl.drawArrays(gl.POINTS, i * each, each);
      });
    }

    gl.useProgram(flock.p);
    gl.uniform2f(flock.u.uRes, g.w, g.h);
    gl.uniform2f(flock.u.uC, g.flock.x, g.flock.y);
    gl.uniform1f(flock.u.uT, t);
    gl.uniform1f(flock.u.uDpr, scale);
    gl.uniform1f(flock.u.uS, g.flock.s);
    gl.uniform1f(flock.u.uForm, intro && !calm ? Math.min(1, Math.max(0, 1 - (age - 1.4) / 1.7)) : 0);
    gl.uniform1f(flock.u.uGain, g.phone ? 0.9 : 1);
    gl.drawArrays(gl.POINTS, 0, g.phone ? FLOCK_PHONE : FLOCK);

    const rows: number[] = [];
    let order = 0;
    scene.lights.forEach((s, i) => {
      let from = seen.get(s.key);
      if (from === undefined) seen.set(s.key, (from = age + 0.15 + order++ * 0.045)); // the stars light up one after another
      const on = calm ? 1 : Math.min(1, Math.max(0, (age - from) * 1.8)), lit = s.key === scene!.lit;
      const beat = calm ? 1 : 1 + (s.pulse ? s.pulse * 0.4 * Math.sin(t * 2.4) : 0.06 * Math.sin(t * 1.3 + i * 2));
      rows.push(s.x, s.y, s.size * (lit ? 1.45 : 1), on * beat * (lit ? 1.8 : 1), ...s.colour, 0);
    });
    rows.push(sun[0], sun[1], g.phone ? 14 : 19, 1.5 - night * 0.5, 1, 0.62 + night * 0.18, 0.3 + night * 0.4, 0);
    into(star, rt.light);
    gl.uniform2f(star.u.uRes, g.w, g.h);
    gl.uniform1f(star.u.uDpr, scale);
    gl.bindVertexArray(stars.v);
    gl.bindBuffer(gl.ARRAY_BUFFER, stars.b);
    gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(rows), gl.DYNAMIC_DRAW);
    gl.drawArrays(gl.POINTS, 0, rows.length / 8);

    // the glow: the same lights, blurred a little and blurred a lot
    gl.disable(gl.BLEND);
    soften(rt.light, rt.a, 1, 0); soften(rt.a, rt.b, 0, 1); soften(rt.b, rt.a, 1.6, 0); soften(rt.a, rt.b, 0, 1.6);
    soften(rt.b, rt.c, 1, 0); soften(rt.c, rt.d, 0, 1); soften(rt.d, rt.c, 1.8, 0); soften(rt.c, rt.d, 0, 1.8);
    into(out, null);
    use(0, rt.sky, out.u.tSky);
    use(1, rt.light, out.u.tLight);
    use(2, rt.b, out.u.tNear);
    use(3, rt.d, out.u.tFar);
    fill();
    drawn++;
  };

  const tick = (now: number) => {
    raf = requestAnimationFrame(tick);
    const gone = now - last;
    if (gone < FRAME) return;
    last = now;
    const step = Math.min(0.1, gone / 1000); // a window that slept goes on from where it was
    age += step;
    t += step * 0.75;
    if (age > 3.2) greeted = true;
    // a slow computer draws fewer pixels, not fewer pictures: when many pictures come late, the picture gets smaller.
    // It grows again after a good while (something else may have kept the computer busy), each time more carefully
    if (age > 2 && gone < 1000) {
      counted++;
      if (gone > 45) slow++;
      if (counted >= 60) {
        good = slow > 2 ? 0 : good + 1;
        if (slow > 20 && quality > LEAST) {
          quality = Math.max(LEAST, quality - STEP);
          patience = Math.min(120, patience * 2);
          resize();
        } else if (good >= patience && quality < 1) {
          quality = Math.min(1, quality + STEP);
          good = 0;
          resize();
        }
        counted = slow = 0;
      }
    }
    draw();
  };
  /** Start, stop or draw once, whatever fits now: nothing is drawn in a hidden window, and one picture with "calm". */
  const go = () => {
    cancelAnimationFrame(raf);
    raf = 0;
    if (!scene || document.hidden) return;
    if (calm) {
      skyAge = SKY_EVERY;
      draw();
      return;
    }
    last = performance.now();
    counted = slow = 0;
    raf = requestAnimationFrame(tick);
  };
  const lost = (e: Event) => {
    e.preventDefault();
    cancelAnimationFrame(raf);
    onLost();
  };
  document.addEventListener("visibilitychange", go);
  canvas.addEventListener("webglcontextlost", lost);
  holder.appendChild(canvas);

  return {
    show(s) {
      const first = !scene, moved = !scene || scene.geo !== s.geo || scene.sun[0] !== s.sun[0] || scene.top !== s.top;
      scene = s;
      if (moved) {
        resize();
        skyAge = SKY_EVERY;
      }
      if (calm || first || !raf) go();
    },
    still(on) {
      calm = on;
      go();
    },
    stats() {
      const info = gl.getExtension("WEBGL_debug_renderer_info");
      return { quality, frames: drawn, width: canvas.width, height: canvas.height, gpu: info ? String(gl.getParameter(info.UNMASKED_RENDERER_WEBGL)) : "" };
    },
    dispose() {
      cancelAnimationFrame(raf);
      document.removeEventListener("visibilitychange", go);
      canvas.removeEventListener("webglcontextlost", lost);
      canvas.remove();
      gl.getExtension("WEBGL_lose_context")?.loseContext(); // gives everything back at once
    },
  };
}
