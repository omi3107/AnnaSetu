/**
 * Design tokens: the one source of brand colour, spacing, type, shape and breakpoints.
 * Both shells (Material 3 on mobile, Untitled UI on desktop) read these as CSS custom
 * properties (`--as-*`), so the two design languages still feel like one product (D56).
 *
 * Values are placeholders until the user's design document arrives. Change them here only.
 */
export const tokens = {
  color: {
    primary: '#1d5c8f',
    onPrimary: '#ffffff',
    primaryContainer: '#d3e4f5',
    onPrimaryContainer: '#0a2a45',
    secondary: '#b5542a',
    onSecondary: '#ffffff',
    surface: '#f8fafc',
    surfaceContainer: '#eef2f6',
    onSurface: '#17202a',
    onSurfaceMuted: '#4f5b67',
    outline: '#c5ced8',
    // Verdict colours: always paired with an icon + label, never colour alone (colour-blind safe, D52).
    verdictSafe: '#1b7f4b',
    verdictCaution: '#a16207',
    verdictUnsafe: '#b42318',
    error: '#b42318',
    onError: '#ffffff',
  },
  space: {
    xs: '4px',
    sm: '8px',
    md: '16px',
    lg: '24px',
    xl: '32px',
    xxl: '48px',
  },
  radius: {
    sm: '4px',
    md: '8px',
    lg: '16px',
    full: '9999px',
  },
  font: {
    family: "'Noto Sans', 'Noto Sans Devanagari', system-ui, -apple-system, 'Segoe UI', Roboto, sans-serif",
    sizeSm: '0.875rem',
    sizeMd: '1rem',
    sizeLg: '1.25rem',
    sizeXl: '1.75rem',
    weightRegular: '400',
    weightMedium: '500',
    weightBold: '700',
    lineHeight: '1.5',
  },
  size: {
    // Minimum touch target (M3 recommends 48dp).
    touchTarget: '48px',
    topBar: '64px',
    bottomBar: '80px',
    sidebar: '280px',
  },
  breakpoint: {
    /** At or above this width the desktop (Untitled UI) shell is used. */
    desktop: 1024,
  },
} as const;

export type Tokens = typeof tokens;
