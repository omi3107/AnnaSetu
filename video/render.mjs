// Render deck.html to JPEG frames via headless Edge (DevTools protocol), then mux with the voiceover.
// Usage: node render.mjs [fps] [only-times-comma-separated]
import { spawn, execFileSync } from 'node:child_process';
import { existsSync, mkdirSync, mkdtempSync, writeFileSync, readFileSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

const HERE = fileURLToPath(new URL('.', import.meta.url));
const FPS = +(process.argv[2] || 24);
const ONLY = process.argv[3] && process.argv[3] !== '-' && process.argv[3] !== 'mux' ? process.argv[3].split(',').map(Number) : null;
// Parallel: node render.mjs FPS - WORKER COUNT  (frames only); node render.mjs FPS mux
const W = process.argv[4] !== undefined ? +process.argv[4] : null, WN = +(process.argv[5] || 1);
const MUX = process.argv[3] === 'mux';
const PAD = 0.4;
const ids = JSON.parse(readFileSync(join(HERE, 'script.json'), 'utf8')).map((b) => b.id);
const dur = {};
for (const id of ids) {
  const s = execFileSync('ffprobe', ['-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', join(HERE, 'audio', id + '.mp3')]).toString();
  dur[id] = +(+s + PAD + (id === 'close' ? 1.5 : 0)).toFixed(3);
}
const frames = join(HERE, 'frames');

mkdirSync(frames, { recursive: true });

const profile = mkdtempSync(join(tmpdir(), 'as-deck-'));
const edge = spawn('C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe', [
  '--headless=new', `--remote-debugging-port=${9344 + (W ?? 0)}`, `--user-data-dir=${profile}`, '--hide-scrollbars',
  '--no-first-run', '--allow-file-access-from-files', 'about:blank',
]);
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
let target;
for (let i = 0; i < 50 && !target; i++) {
  await sleep(200);
  try { target = (await (await fetch(`http://127.0.0.1:${9344 + (W ?? 0)}/json`)).json()).find((t) => t.type === 'page'); } catch {}
}
const ws = new WebSocket(target.webSocketDebuggerUrl);
await new Promise((r) => (ws.onopen = r));
let id = 0;
const pending = new Map();
ws.onmessage = ({ data }) => { const m = JSON.parse(data); if (m.id) pending.get(m.id)?.(m.result); };
const send = (method, params = {}) => new Promise((res) => { pending.set(++id, res); ws.send(JSON.stringify({ id, method, params })); });
await send('Page.enable');
await send('Emulation.setDeviceMetricsOverride', { width: 1920, height: 1080, deviceScaleFactor: 1, mobile: false });
await send('Page.addScriptToEvaluateOnNewDocument', { source: `window.NO_AUTOPLAY=true;window.DUR=${JSON.stringify(dur)};` });
await send('Page.navigate', { url: pathToFileURL(join(HERE, 'deck.html')).href });
await sleep(2500);
const total = (await send('Runtime.evaluate', { expression: 'TOTAL', returnByValue: true })).result.value;
console.log('total', total.toFixed(2), 's');
const all = Array.from({ length: Math.ceil(total * FPS) }, (_, i) => i);
const idx = MUX ? [] : ONLY ? ONLY : all.filter((i) => W === null || i % WN === W);
let n = 0;
for (const i of idx) {
  if (!ONLY && existsSync(join(frames, `f${String(i).padStart(5, '0')}.jpg`))) continue;
  const t = ONLY ? i : i / FPS;
  await send('Runtime.evaluate', { expression: `render(${t})` });
  const { data } = await send('Page.captureScreenshot', { format: 'jpeg', quality: 92 });
  writeFileSync(join(frames, ONLY ? `test-${t}.jpg` : `f${String(i).padStart(5, '0')}.jpg`), Buffer.from(data, 'base64'));
  if (++n % 240 === 0) console.log(n, '/', idx.length);
}
ws.close();
edge.kill();
if (ONLY || W !== null) process.exit(0);

// Voice track: each clip at its scene start.
const inputs = [], filters = [];
let t = 0;
ids.forEach((k, i) => {
  inputs.push('-i', join(HERE, 'audio', k + '.mp3'));
  filters.push(`[${i + 1}:a]adelay=${Math.round((t + 0.25) * 1000)}:all=1[a${i}]`);
  t += dur[k];
});
const M = ids.length + 1;
inputs.push('-i', join(HERE, 'audio', 'music.wav'));
const T = total.toFixed(2);
const mix = filters.join(';') + `;[${M}:a]volume=0.22,afade=t=out:st=${(total - 3).toFixed(2)}:d=3[bg];` + ids.map((_, i) => `[a${i}]`).join('') + `[bg]amix=inputs=${ids.length + 1}:normalize=0,atrim=0:${T}[voice]`;
mkdirSync(join(HERE, 'out'), { recursive: true });
execFileSync('ffmpeg', ['-y', '-loglevel', 'error', '-framerate', String(FPS), '-i', join(frames, 'f%05d.jpg'), ...inputs,
  '-filter_complex', mix, '-map', '0:v', '-map', '[voice]', '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '18',
  '-c:a', 'aac', '-b:a', '192k', '-t', T, join(HERE, 'out', 'annasetu-demo.mp4')], { stdio: 'inherit' });
console.log('done out/annasetu-demo.mp4');
process.exit(0);
