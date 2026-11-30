"use client";

import { useEffect, useRef } from "react";

/** A small, cheap picture of the swarm for the Home page: dots on a slowly turning, breathing sphere, drawn in 2D.
 *  (The real swarm is three.js and stays in the chat.) With "reduce motion" it is drawn once and stands still. */
export default function MiniOrb({ size = 200 }: { size?: number }) {
  const ref = useRef<HTMLCanvasElement>(null);
  useEffect(() => {
    const c = ref.current;
    const g = c?.getContext("2d");
    if (!c || !g) return;
    const scale = Math.min(2, window.devicePixelRatio || 1);
    const W = Math.round(size * scale);
    c.width = W;
    c.height = W;
    const R = W * 0.36;
    const n = size > 150 ? 520 : size > 80 ? 300 : 140;
    const pts = Array.from({ length: n }, () => {
      const u = Math.random() * 2 - 1, a = Math.random() * Math.PI * 2, s = Math.sqrt(1 - u * u);
      return [s * Math.cos(a), u, s * Math.sin(a), Math.random()];
    });
    const still = window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;
    const dot = (size > 80 ? 1.6 : 1.1) * scale;
    let raf = 0;
    const t0 = performance.now();
    const draw = (now: number) => {
      const t = (now - t0) / 1000, ca = Math.cos(t * 0.35), sa = Math.sin(t * 0.35), breathe = 1 + Math.sin(t * 1.3) * 0.04;
      g.clearRect(0, 0, W, W);
      for (const [x, y, z, r] of pts) {
        const X = x * ca + z * sa, Z = -x * sa + z * ca, k = (Z + 2) / 3;
        g.fillStyle = `rgba(255,${120 + Math.round(r * 80)},${40 + Math.round(r * 40)},${(0.25 + 0.75 * k).toFixed(2)})`;
        const s = dot * k;
        g.fillRect(W / 2 + X * R * breathe - s / 2, W / 2 + y * R * breathe - s / 2, s, s);
      }
      if (!still) raf = requestAnimationFrame(draw);
    };
    draw(t0);
    return () => cancelAnimationFrame(raf);
  }, [size]);
  return <canvas ref={ref} className="home-orb" style={{ width: size, height: size }} aria-hidden />;
}
