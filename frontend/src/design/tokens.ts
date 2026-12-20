/**
 * Design tokens (D112, docs/design/design.md §3): the one source of brand colour, spacing,
 * type, shape, elevation and motion. Both shells (Material 3 on mobile, Untitled UI on
 * desktop) read these as CSS custom properties (`--as-*`). Light theme only.
 */
export const tokens = {
  color: {
    primary: '#1f4e8c',
    onPrimary: '#ffffff',
    primaryContainer: '#d8e4f6',
    onPrimaryContainer: '#0b2547',
    secondary: '#c2571a',
    onSecondary: '#ffffff',
    secondaryContainer: '#fce3d3',
    onSecondaryContainer: '#4a1d05',
    surface: '#f7f9fc',
    surfaceContainerLow: '#ffffff',
    surfaceContainer: '#eef2f7',
    surfaceContainerHigh: '#e4eaf2',
    onSurface: '#141c26',
    onSurfaceMuted: '#4f5b68',
    outline: '#c3ccd7',
    outlineStrong: '#8794a3',
    // Verdict colours: always paired with an icon + label, never colour alone (colour-blind safe, D52).
    verdictSafe: '#1b7f4b',
    verdictSafeContainer: '#ddf3e6',
    verdictCaution: '#8a5300',
    verdictCautionContainer: '#fdf0d2',
    verdictUnsafe: '#b42318',
    verdictUnsafeContainer: '#fde4e1',
    error: '#b42318',
    onError: '#ffffff',
    success: '#1b7f4b',
    scrim: 'rgba(11, 22, 38, 0.45)',
    mapRoute: '#1f4e8c',
    mapVolunteer: '#c2571a',
    // Hero screens only (splash, landing, sign-in).
    winterSkyTop: '#0e2a4f',
    winterSkyBottom: '#5b8fc7',
    frost: 'rgba(255, 255, 255, 0.72)',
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
    sm: '8px',
    md: '12px',
    lg: '20px',
    xl: '28px',
    full: '9999px',
  },
  elevation: {
    one: '0 1px 2px rgba(20, 28, 38, 0.08), 0 1px 3px rgba(20, 28, 38, 0.06)',
    two: '0 4px 8px rgba(20, 28, 38, 0.12)',
    three: '0 8px 24px rgba(20, 28, 38, 0.18)',
  },
  motion: {
    easeStandard: 'cubic-bezier(0.2, 0, 0, 1)',
    easeDecel: 'cubic-bezier(0.05, 0.7, 0.1, 1)',
    durShort: '150ms',
    durMedium: '300ms',
    durLong: '500ms',
  },
  font: {
    family: "'Noto Sans', 'Noto Sans Devanagari', system-ui, -apple-system, 'Segoe UI', Roboto, sans-serif",
    sizeXs: '0.75rem',
    sizeSm: '0.875rem',
    sizeMd: '1rem',
    sizeLg: '1.375rem',
    sizeXl: '1.75rem',
    sizeDisplay: '2.5rem',
    weightRegular: '400',
    weightMedium: '600',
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
    medium: 600,
  },
} as const;

export type Tokens = typeof tokens;
