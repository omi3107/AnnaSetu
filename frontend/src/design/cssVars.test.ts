import { applyTokens, cssVarName, tokensToCssVars } from './cssVars';
import { tokens } from './tokens';

describe('design tokens', () => {
  it('names CSS variables in kebab case under --as-', () => {
    expect(cssVarName('color', 'onPrimaryContainer')).toBe('--as-color-on-primary-container');
  });

  it('emits one CSS variable per token', () => {
    const vars = tokensToCssVars();
    const count = Object.values(tokens).reduce((n, group) => n + Object.keys(group).length, 0);
    expect(Object.keys(vars)).toHaveLength(count);
    expect(vars['--as-color-primary']).toBe(tokens.color.primary);
    expect(vars['--as-breakpoint-desktop']).toBe(`${tokens.breakpoint.desktop}px`);
  });

  it('applies the variables to the root element', () => {
    const el = document.createElement('div');
    applyTokens(el);
    expect(el.style.getPropertyValue('--as-space-md')).toBe(tokens.space.md);
  });
});
