import { tokens as defaultTokens } from './tokens';

type TokenGroup = Record<string, string | number>;

const kebab = (s: string) => s.replace(/[A-Z]/g, (c) => `-${c.toLowerCase()}`);

/** `--as-<group>-<name>` for every token, e.g. `--as-color-on-primary`. */
export function cssVarName(group: string, name: string): string {
  return `--as-${kebab(group)}-${kebab(name)}`;
}

/** Flattens tokens into CSS custom properties. Numbers (breakpoints) become `px`. */
export function tokensToCssVars(tokens: Record<string, TokenGroup> = defaultTokens): Record<string, string> {
  const vars: Record<string, string> = {};
  for (const [group, values] of Object.entries(tokens)) {
    for (const [name, value] of Object.entries(values)) {
      vars[cssVarName(group, name)] = typeof value === 'number' ? `${value}px` : value;
    }
  }
  return vars;
}

/** Writes the tokens onto `:root` before first render, so no unstyled flash. */
export function applyTokens(root: HTMLElement = document.documentElement): void {
  for (const [name, value] of Object.entries(tokensToCssVars())) {
    root.style.setProperty(name, value);
  }
}
