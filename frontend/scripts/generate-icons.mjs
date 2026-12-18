// Generates placeholder PWA icons (a plate on the brand colour) with no dependencies.
// Run: node scripts/generate-icons.mjs. Replace with real artwork from the design document.
import { writeFileSync } from 'node:fs';
import { deflateSync } from 'node:zlib';

const BG = [0x1d, 0x5c, 0x8f]; // tokens.color.primary
const FG = [0xff, 0xff, 0xff];
const ACCENT = [0xb5, 0x54, 0x2a]; // tokens.color.secondary

const crcTable = Array.from({ length: 256 }, (_, n) => {
  let c = n;
  for (let k = 0; k < 8; k++) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1;
  return c >>> 0;
});
const crc32 = (buf) => {
  let c = 0xffffffff;
  for (const b of buf) c = crcTable[(c ^ b) & 0xff] ^ (c >>> 8);
  return (c ^ 0xffffffff) >>> 0;
};
const chunk = (type, data) => {
  const len = Buffer.alloc(4);
  len.writeUInt32BE(data.length);
  const td = Buffer.concat([Buffer.from(type), data]);
  const crc = Buffer.alloc(4);
  crc.writeUInt32BE(crc32(td));
  return Buffer.concat([len, td, crc]);
};

/** `scale` < 1 keeps the plate inside the maskable safe zone. */
function png(size, scale = 1) {
  const c = size / 2;
  const outer = size * 0.36 * scale;
  const inner = size * 0.26 * scale;
  const dot = size * 0.12 * scale;
  const rows = [];
  for (let y = 0; y < size; y++) {
    const row = Buffer.alloc(1 + size * 3);
    for (let x = 0; x < size; x++) {
      const d = Math.hypot(x + 0.5 - c, y + 0.5 - c);
      const px = d <= dot ? ACCENT : d <= inner ? BG : d <= outer ? FG : BG;
      row.set(px, 1 + x * 3);
    }
    rows.push(row);
  }
  const ihdr = Buffer.alloc(13);
  ihdr.writeUInt32BE(size, 0);
  ihdr.writeUInt32BE(size, 4);
  ihdr[8] = 8; // bit depth
  ihdr[9] = 2; // RGB
  return Buffer.concat([
    Buffer.from([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a]),
    chunk('IHDR', ihdr),
    chunk('IDAT', deflateSync(Buffer.concat(rows))),
    chunk('IEND', Buffer.alloc(0)),
  ]);
}

const out = new URL('../public/icons/', import.meta.url);
writeFileSync(new URL('icon-192.png', out), png(192));
writeFileSync(new URL('icon-512.png', out), png(512));
writeFileSync(new URL('maskable-512.png', out), png(512, 0.8));
writeFileSync(new URL('apple-touch-icon.png', out), png(180));
writeFileSync(
  new URL('icon.svg', out),
  `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100"><rect width="100" height="100" fill="#1d5c8f"/><circle cx="50" cy="50" r="36" fill="#fff"/><circle cx="50" cy="50" r="26" fill="#1d5c8f"/><circle cx="50" cy="50" r="12" fill="#b5542a"/></svg>\n`,
);
console.log('icons written');
