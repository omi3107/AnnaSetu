import { useEffect, useRef } from 'react';
import { useReducedMotion } from '../../hooks';

interface Flake {
  x: number;
  y: number;
  size: number;
  speedY: number;
  speedX: number;
  phase: number;
  alpha: number;
}

const LOGICAL_WIDTH = 320;
const LOGICAL_HEIGHT = 180;

function createFlakes(count: number): Flake[] {
  const flakes: Flake[] = [];
  for (let i = 0; i < count; i += 1) {
    const layer = i % 3; // 0 = far, 1 = mid, 2 = near
    flakes.push({
      x: Math.random() * LOGICAL_WIDTH,
      y: Math.random() * LOGICAL_HEIGHT,
      size: layer === 0 ? 1 : layer === 1 ? 2 : 3,
      speedY: layer === 0 ? 8 : layer === 1 ? 14 : 22,
      speedX: layer === 0 ? 2 : layer === 1 ? 4 : 6,
      phase: Math.random() * Math.PI * 2,
      alpha: layer === 0 ? 0.45 : layer === 1 ? 0.7 : 0.9,
    });
  }
  return flakes;
}

/**
 * Low-resolution pixel snowfall canvas scoped to the landing hero only (D57).
 * Pauses when tab is hidden and renders static snowflakes when reduced motion is preferred.
 */
export function PixelSnowCanvas() {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const reducedMotion = useReducedMotion();

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    let ctx: CanvasRenderingContext2D | null = null;
    try {
      ctx = canvas.getContext('2d');
    } catch {
      ctx = null;
    }
    if (!ctx) return;

    const flakes = createFlakes(54);

    const drawFrame = (timeSec: number) => {
      if (!ctx) return;
      ctx.clearRect(0, 0, LOGICAL_WIDTH, LOGICAL_HEIGHT);
      const gust = Math.sin(timeSec * 0.35) * 3;

      for (const f of flakes) {
        const px = Math.floor(f.x);
        const py = Math.floor(f.y);
        ctx.fillStyle = `rgba(248, 252, 255, ${f.alpha})`;
        ctx.fillRect(px, py, f.size, f.size);
        if (f.size === 3) {
          // Crisp pixel cross highlight for foreground flakes
          ctx.fillStyle = 'rgba(214, 236, 250, 0.55)';
          ctx.fillRect(px - 1, py + 1, 1, 1);
          ctx.fillRect(px + 3, py + 1, 1, 1);
        }
      }
      return gust;
    };

    if (reducedMotion) {
      drawFrame(0);
      return;
    }

    let rafId = 0;
    let lastMs = performance.now();

    const tick = (nowMs: number) => {
      const dt = Math.min(0.05, (nowMs - lastMs) / 1000);
      lastMs = nowMs;

      if (!document.hidden) {
        const t = nowMs / 1000;
        const gust = Math.sin(t * 0.35) * 3;
        for (const f of flakes) {
          f.y += f.speedY * dt;
          f.x += (Math.sin(t * 1.2 + f.phase) * f.speedX + gust) * dt;
          if (f.y > LOGICAL_HEIGHT) {
            f.y = -f.size;
            f.x = Math.random() * LOGICAL_WIDTH;
          }
          if (f.x > LOGICAL_WIDTH) f.x = 0;
          if (f.x < 0) f.x = LOGICAL_WIDTH;
        }
        drawFrame(t);
      }

      rafId = window.requestAnimationFrame(tick);
    };

    rafId = window.requestAnimationFrame(tick);
    return () => window.cancelAnimationFrame(rafId);
  }, [reducedMotion]);

  return (
    <canvas
      ref={canvasRef}
      width={LOGICAL_WIDTH}
      height={LOGICAL_HEIGHT}
      className="landing-hero__snow-canvas"
      aria-hidden="true"
    />
  );
}
