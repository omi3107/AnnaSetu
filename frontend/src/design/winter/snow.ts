import { tokens } from '../tokens';

/** Three depth layers (design.md §8.2): radius px, fall px/s, opacity, share. */
const LAYERS = [
  { r: [0.6, 1], v: [20, 35], a: 0.35, share: 0.5 },
  { r: [1, 2], v: [35, 60], a: 0.6, share: 0.35 },
  { r: [2.5, 4], v: [60, 90], a: 0.85, share: 0.15 },
] as const;

const rand = (min: number, max: number) => min + Math.random() * (max - min);

interface Flake {
  x: number;
  y: number;
  r: number;
  v: number;
  a: number;
  near: boolean;
  sway: number;
  period: number;
  phase: number;
}

/**
 * Realistic but cheap snow on one canvas: parallax, sine sway, an occasional gust.
 * `animate=false` paints one still frame (reduced motion). Returns a stop function.
 */
export function startSnow(canvas: HTMLCanvasElement, animate: boolean): () => void {
  if (typeof CanvasRenderingContext2D === 'undefined') return () => {};
  const ctx = canvas.getContext('2d');
  if (!ctx) return () => {};
  const dpr = Math.min(window.devicePixelRatio || 1, 2);
  const weak = (navigator.hardwareConcurrency || 8) <= 4;
  let width = 0;
  let height = 0;
  let flakes: Flake[] = [];

  // Soft sprite for the near layer (no CSS blur filter).
  const sprite = document.createElement('canvas');
  sprite.width = sprite.height = 32;
  const s = sprite.getContext('2d')!;
  const glow = s.createRadialGradient(16, 16, 0, 16, 16, 16);
  glow.addColorStop(0, '#fff');
  glow.addColorStop(0.5, tokens.color.frost);
  glow.addColorStop(1, 'rgba(255,255,255,0)');
  s.fillStyle = glow;
  s.fillRect(0, 0, 32, 32);

  function seed() {
    width = canvas.clientWidth;
    height = canvas.clientHeight;
    canvas.width = width * dpr;
    canvas.height = height * dpr;
    ctx!.setTransform(dpr, 0, 0, dpr, 0, 0);
    const max = width < 600 ? 140 : 220;
    const count = Math.round(Math.min((width * height) / 3000, max) / (weak ? 2 : 1));
    flakes = LAYERS.flatMap((l, i) =>
      Array.from({ length: Math.round(count * l.share) }, () => ({
        x: rand(0, width),
        y: rand(0, height),
        r: rand(l.r[0], l.r[1]),
        v: rand(l.v[0], l.v[1]),
        a: l.a,
        near: i === 2,
        sway: rand(6, 20),
        period: rand(3, 7),
        phase: rand(0, Math.PI * 2),
      })),
    );
  }

  function draw(time: number) {
    ctx!.clearRect(0, 0, width, height);
    ctx!.fillStyle = '#fff';
    for (const f of flakes) {
      const x = f.x + Math.sin((time / f.period) * Math.PI * 2 + f.phase) * f.sway;
      ctx!.globalAlpha = f.a;
      if (f.near) ctx!.drawImage(sprite, x - f.r * 1.5, f.y - f.r * 1.5, f.r * 3, f.r * 3);
      else {
        ctx!.beginPath();
        ctx!.arc(x, f.y, f.r, 0, Math.PI * 2);
        ctx!.fill();
      }
    }
    ctx!.globalAlpha = 1;
  }

  seed();
  draw(0);
  const onResize = () => {
    seed();
    draw(0);
  };
  window.addEventListener('resize', onResize);
  if (!animate) return () => window.removeEventListener('resize', onResize);

  let frame = 0;
  let last = performance.now();
  let gustAt = last + rand(12, 20) * 1000;
  let slow = 0;
  const tick = (now: number) => {
    const raw = now - last;
    const dt = Math.min(raw, 50) / 1000;
    last = now;
    // Gust: wind ramps up and back over 3 s.
    const g = (now - gustAt) / 3000;
    if (g > 1) gustAt = now + rand(12, 20) * 1000;
    const wind = 6 + (g > 0 && g < 1 ? Math.sin(g * Math.PI) * 34 : 0);
    for (const f of flakes) {
      f.y += f.v * dt;
      f.x += wind * dt * (f.v / 45);
      if (f.y > height + f.r * 2) {
        f.y = -f.r * 2;
        f.x = rand(0, width);
      }
      if (f.x > width + 24) f.x = -24;
    }
    draw(now / 1000);
    slow = raw > 24 && raw < 200 ? slow + 1 : 0;
    if (slow === 3) flakes = flakes.filter((_, i) => i % 2 === 0);
    frame = requestAnimationFrame(tick);
  };
  frame = requestAnimationFrame(tick);
  // rAF already pauses in hidden tabs.
  return () => {
    cancelAnimationFrame(frame);
    window.removeEventListener('resize', onResize);
  };
}
