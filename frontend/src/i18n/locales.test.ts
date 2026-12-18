import { resources, SUPPORTED_LANGUAGES } from '.';

type Tree = { [key: string]: string | Tree };

function flatten(tree: Tree, prefix = ''): Record<string, string> {
  const out: Record<string, string> = {};
  for (const [key, value] of Object.entries(tree)) {
    const path = prefix ? `${prefix}.${key}` : key;
    if (typeof value === 'string') out[path] = value;
    else Object.assign(out, flatten(value, path));
  }
  return out;
}

const flat = Object.fromEntries(
  SUPPORTED_LANGUAGES.map((lng) => [lng, flatten(resources[lng].translation as Tree)]),
) as Record<(typeof SUPPORTED_LANGUAGES)[number], Record<string, string>>;

const enKeys = Object.keys(flat.en).sort();

// Every `t('…')` / `i18nKey="…"` literal in the app code.
const sources = import.meta.glob(['/src/**/*.{ts,tsx}', '!/src/**/*.test.{ts,tsx}', '!/src/**/*.d.ts'], {
  query: '?raw',
  import: 'default',
  eager: true,
}) as Record<string, string>;
const usedKeys = new Set<string>();
for (const code of Object.values(sources)) {
  for (const m of code.matchAll(/\bt\(\s*['"]([\w.]+)['"]/g)) usedKeys.add(m[1]!);
  for (const m of code.matchAll(/i18nKey=["']([\w.]+)["']/g)) usedKeys.add(m[1]!);
}

describe('locales', () => {
  it.each(SUPPORTED_LANGUAGES)('%s has exactly the same keys as en', (lng) => {
    expect(Object.keys(flat[lng]).sort()).toEqual(enKeys);
  });

  it.each(SUPPORTED_LANGUAGES)('%s has no empty strings', (lng) => {
    const empty = Object.entries(flat[lng]).filter(([, v]) => v.trim() === '');
    expect(empty).toEqual([]);
  });

  it('defines every key used in the code', () => {
    expect(usedKeys.size).toBeGreaterThan(0);
    const missing = [...usedKeys].filter((k) => !(k in flat.en));
    expect(missing).toEqual([]);
  });
});
