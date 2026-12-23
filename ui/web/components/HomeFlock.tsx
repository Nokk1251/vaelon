"use client";

import { useEffect, useRef } from "react";

const DOTS = [[-1.15, -1.05, 0.2], [1.15, -1.05, 0.2], [-0.6, -0.15, 0.26], [0.6, -0.15, 0.26], [0, 1, 0.37]]; // the V of the logo
const SHARE = [0.11, 0.22, 0.4, 0.58, 1]; // which part of the flock goes to which dot (the bigger the dot, the more)
const COUNT = 5600;
const FRAME = 30; // ms: a slow flock does not need more than ~30 pictures a second
let greeted = false; // the flock gathers as the V once per opened app, not on every visit to Home

const WAVE = Float32Array.from({ length: 4096 }, (_, i) => Math.sin((i / 4096) * Math.PI * 2));
/** A sine from a table: thousands of lights need tens of thousands of them for one picture. */
const sin = (x: number) => WAVE[Math.floor(x * 651.8986) & 4095];

const smooth = (a: number, b: number, x: number) => {
  const k = Math.min(1, Math.max(0, (x - a) / (b - a)));
  return k * k * (3 - 2 * k);
};

/** The flock of the Home page "Assistant and today": thousands of small lights that fold and drift like starlings and
 *  gather as the dotted V when the app opens. The light is added up in memory and put on a plain 2D canvas, so it looks
 *  the same with and without WebGL. It rests when it is not on the screen, and stands still with "reduce motion". */
export default function HomeFlock() {
  const ref = useRef<HTMLCanvasElement>(null);
  useEffect(() => {
    const c = ref.current;
    const g = c?.getContext("2d");
    if (!c || !g) return;
    const still = window.matchMedia("(prefers-reduced-motion: reduce)");
    const rnd = Float32Array.from({ length: COUNT * 7 }, Math.random);
    const dot = new Uint8Array(COUNT);
    for (let i = 0; i < COUNT; i++) {
      dot[i] = SHARE.findIndex((s) => rnd[i * 7 + 3] <= s);
      const v = rnd[i * 7 + 1] * 2 - 1;
      rnd[i * 7 + 1] = Math.sign(v) * Math.abs(v) ** 1.35; // denser in the middle of the veil
    }
    const tone = Uint8ClampedArray.from({ length: 1024 }, (_, i) => 255 * (1 - Math.exp((-i / 256) * 1.5)));
    const glow = document.createElement("canvas"), gg = glow.getContext("2d");
    let W = 0, H = 0, scale = 1, used = COUNT, cost = 0;
    let light = new Float32Array(0), picture: ImageData | null = null;

    const measure = () => {
      const box = c.getBoundingClientRect();
      scale = Math.min(1.5, window.devicePixelRatio || 1);
      const w = Math.round(box.width * scale), h = Math.round(box.height * scale);
      if (!w || !h || (w === W && h === H)) return;
      c.width = W = w;
      c.height = H = h;
      glow.width = Math.ceil(w / 8);
      glow.height = Math.ceil(h / 8);
      light = new Float32Array(w * h * 3);
      picture = g.createImageData(w, h);
      used = Math.round(COUNT * Math.min(1, (box.width / 318) ** 1.6)); // a smaller picture needs fewer lights to be as bright
    };

    const draw = (t: number, form: number) => {
      if (!picture) return;
      light.fill(0);
      let left = W, right = -1, top = H, bottom = -1; // only the part that has light in it is turned into a picture
      const S = W / 5.6, cr = Math.cos(t * 0.13), sr = Math.sin(t * 0.13);
      for (let i = 0; i < used; i++) {
        const o = i * 7, u = rnd[o] * 2 - 1, v = rnd[o + 1];
        // a veil, folded by slow waves of four sizes
        let x = u * 1.55, y = v * 0.62 * (1 - 0.55 * u * u), z = (rnd[o + 2] - 0.5) * 0.16, a = x, b = y;
        x += 0.52 * sin(y * 1.7 + t * 0.31); y += 0.52 * sin(z * 1.7 + t * 0.23 + 1.7); z += 0.52 * sin(a * 1.7 + t * 0.27 + 4);
        a = x; b = y;
        x += 0.3 * sin(z * 2.9 + t * 0.41 + 2); y += 0.3 * sin(a * 2.9 - t * 0.37); z += 0.3 * sin(b * 2.9 + t * 0.33);
        a = x;
        x += 0.15 * sin(y * 5.3 - t * 0.6); y += 0.15 * sin(z * 5.3 + t * 0.52 + 1); z += 0.15 * sin(a * 5.3 + t * 0.47);
        a = x; b = y;
        x += 0.05 * sin(z * 12 + t * 0.9); y += 0.05 * sin(a * 12 + t * 0.9); z += 0.05 * sin(b * 12 + t * 0.9);
        a = x * cr + z * sr; z = -x * sr + z * cr; x = a; y *= 0.82;
        if (form > 0) {
          const late = rnd[o + 4] * 0.4, k = smooth(late, late + 0.6, form), [dx, dy, r] = DOTS[dot[i]];
          const turn = rnd[o + 5] * 6.2832 + t * 0.4, far = Math.sqrt(rnd[o + 6]) * r;
          x += (dx + Math.cos(turn) * far - x) * k;
          y += (dy + sin(turn) * far - y) * k;
          z += ((rnd[o + 2] - 0.5) * r - z) * k;
        }
        const view = (S * 1.25) / (1.25 + 0.3 * z), px = W / 2 + x * view, py = H / 2 + y * view;
        const near = Math.min(1, Math.max(0, 0.5 - z * 0.42)), hot = smooth(0.62, 1, near) * 0.75;
        const bright = (0.16 + 0.46 * near) * 0.62 * 256, R = (0.65 + 0.7 * near) * scale;
        const red = (0.62 + 0.38 * near) * (1 - hot) + hot, green = (0.13 + 0.24 * near) * (1 - hot) + 0.74 * hot,
          blue = (0.035 + 0.055 * near) * (1 - hot) + 0.42 * hot;
        const x0 = Math.max(0, Math.ceil(px - R - 0.5)), x1 = Math.min(W - 1, Math.floor(px + R + 0.5));
        const y0 = Math.max(0, Math.ceil(py - R - 0.5)), y1 = Math.min(H - 1, Math.floor(py + R + 0.5)), RR = 1 / (R + 0.5) ** 2;
        if (x0 < left) left = x0;
        if (x1 > right) right = x1;
        if (y0 < top) top = y0;
        if (y1 > bottom) bottom = y1;
        for (let yy = y0; yy <= y1; yy++) {
          const ey = (yy - py) * (yy - py);
          for (let xx = x0; xx <= x1; xx++) {
            const ex = xx - px, d = (ex * ex + ey) * RR;
            if (d >= 1) continue;
            const w = bright * (1 - d), at = (yy * W + xx) * 3;
            light[at] += w * red;
            light[at + 1] += w * green;
            light[at + 2] += w * blue;
          }
        }
      }
      // the light as a picture with transparency, so the page shows through
      const out = picture.data;
      for (let yy = top; yy <= bottom; yy++)
        for (let i = (yy * W + left) * 3, j = (yy * W + left) * 4, end = (yy * W + right) * 3; i <= end; i += 3, j += 4) {
          const r = light[i] < 1 ? 0 : tone[Math.min(1023, light[i] | 0)];
          out[j + 3] = r;
          if (!r) continue;
          const k = 255 / r;
          out[j] = 255;
          out[j + 1] = tone[Math.min(1023, light[i + 1] | 0)] * k;
          out[j + 2] = tone[Math.min(1023, light[i + 2] | 0)] * k;
        }
      g.clearRect(0, 0, W, H);
      if (right < left) return;
      g.putImageData(picture, 0, 0, left, top, right - left + 1, bottom - top + 1);
      if (gg) { // a soft halo: the same picture, very small, laid over itself
        gg.clearRect(0, 0, glow.width, glow.height);
        gg.drawImage(c, 0, 0, glow.width, glow.height);
        g.globalCompositeOperation = "lighter";
        g.imageSmoothingQuality = "high";
        g.globalAlpha = 0.4;
        g.drawImage(glow, 0, 0, W, H);
        g.globalAlpha = 0.22;
        g.drawImage(glow, -W * 0.06, -H * 0.06, W * 1.12, H * 1.12);
        g.globalAlpha = 1;
        g.globalCompositeOperation = "source-over";
      }
    };

    let raf = 0, last = 0, t = 12, age = 0, seen = true;
    const intro = !greeted;
    const tick = (now: number) => {
      raf = requestAnimationFrame(tick);
      if (now - last < FRAME) return;
      const step = Math.min(0.1, (now - last) / 1000); // a tab that slept goes on from where it was
      last = now;
      age += step;
      if (age > 3) greeted = true;
      t += step * 0.75;
      const begin = performance.now();
      draw(t, intro ? Math.min(1, Math.max(0, 1 - (age - 1.3) / 1.7)) : 0);
      cost = cost * 0.9 + (performance.now() - begin) * 0.1;
      if (cost > 9 && used > 2000) { // a slow computer: fewer lights rather than a page that drags
        used = Math.round(used * 0.8);
        cost = 5;
      }
    };
    const go = () => {
      cancelAnimationFrame(raf);
      measure();
      if (still.matches) draw(12, 0);
      else if (seen) {
        last = performance.now();
        raf = requestAnimationFrame(tick);
      }
    };
    const watch = new IntersectionObserver(([e]) => {
      seen = e.isIntersecting;
      go();
    });
    const size = new ResizeObserver(go);
    watch.observe(c);
    size.observe(c);
    still.addEventListener("change", go);
    return () => {
      cancelAnimationFrame(raf);
      watch.disconnect();
      size.disconnect();
      still.removeEventListener("change", go);
    };
  }, []);
  return <canvas ref={ref} className="home-flock" aria-hidden />;
}
