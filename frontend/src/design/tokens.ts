/**
 * Design tokens: the single source of brand colour, spacing, typography, shape, elevation and breakpoints.
 * Both shells (Material 3 on mobile, Untitled UI on desktop) read these as CSS custom
 * properties (`--as-*`), keeping one unified visual identity across form factors (D56).
 */
export const tokens = {
  color: {
    // Primary: Deep Forest Green
    primary: '#1B4332',
    primaryHover: '#143326',
    onPrimary: '#FFFFFF',
    primaryContainer: '#D8EBE0',
    onPrimaryContainer: '#0C261A',

    // Secondary: Fresh Sage Green
    secondary: '#3E7B5B',
    onSecondary: '#FFFFFF',
    secondaryContainer: '#E4F0E9',
    onSecondaryContainer: '#193727',

    // Highlight / Warm Amber
    accent: '#D97706',
    onAccent: '#FFFFFF',
    accentContainer: '#FEF3C7',
    onAccentContainer: '#78350F',

    // Warm Ivory / Cream surfaces & Dark Charcoal text
    surface: '#FAF7F0',
    surfaceElevated: '#FFFFFF',
    surfaceContainer: '#F2ECE1',
    surfaceContainerHigh: '#E7DFD0',
    onSurface: '#1E2723',
    onSurfaceMuted: '#515E57',
    outline: '#D8D0C2',
    outlineStrong: '#B5AC9C',

    // Verdict & semantic states (always paired with icon + text label, D52)
    verdictSafe: '#1B7F4B',
    verdictSafeBg: '#E6F4EC',
    verdictCaution: '#B45309',
    verdictCautionBg: '#FEF3C7',
    verdictUnsafe: '#B42318',
    verdictUnsafeBg: '#FEE4E2',

    error: '#B42318',
    errorContainer: '#FEE4E2',
    onError: '#FFFFFF',
    onErrorContainer: '#7A1A12',

    // Winter hero palette (used only on initial hero/landing sections per D57)
    winterSkyTop: '#0F2B46',
    winterSkyMid: '#1C4E78',
    winterSkyBottom: '#D6ECFA',
    winterSnow: '#F8FCFF',
    winterFrost: 'rgba(255, 255, 255, 0.88)',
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
    sm: '6px',
    md: '10px',
    lg: '16px',
    xl: '24px',
    full: '9999px',
  },
  shadow: {
    xs: '0 1px 2px rgba(27, 67, 50, 0.06)',
    sm: '0 2px 6px rgba(27, 67, 50, 0.08), 0 1px 2px rgba(27, 67, 50, 0.04)',
    md: '0 8px 20px rgba(27, 67, 50, 0.10), 0 2px 6px rgba(27, 67, 50, 0.05)',
    lg: '0 16px 36px rgba(27, 67, 50, 0.14), 0 4px 12px rgba(27, 67, 50, 0.06)',
  },
  font: {
    family: "'Noto Sans', 'Noto Sans Devanagari', system-ui, -apple-system, 'Segoe UI', Roboto, sans-serif",
    mono: "ui-monospace, 'SFMono-Regular', Menlo, Consolas, monospace",
    sizeXs: '0.75rem',
    sizeSm: '0.875rem',
    sizeMd: '1rem',
    sizeLg: '1.25rem',
    sizeXl: '1.75rem',
    size2xl: '2.25rem',
    weightRegular: '400',
    weightMedium: '500',
    weightSemibold: '600',
    weightBold: '700',
    lineHeight: '1.5',
  },
  size: {
    // Minimum touch target (M3 recommends 48dp).
    touchTarget: '48px',
    topBar: '64px',
    bottomBar: '80px',
    sidebar: '280px',
    maxContent: '1240px',
  },
  breakpoint: {
    /** At or above this width the desktop (Untitled UI) shell is used. */
    desktop: 1024,
  },
} as const;

export type Tokens = typeof tokens;
