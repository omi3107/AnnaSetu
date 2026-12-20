/**
 * Design tokens (D112, docs/design/design.md §3): the one source of brand colour, spacing,
 * type, shape, elevation and motion. Both shells (Material 3 on mobile, Untitled UI on
 * desktop) read these as CSS custom properties (`--as-*`). Light theme only.
 */
export const tokens = {
  color: {
    // Muted Sage (#6B8E78) deepened one step so white text passes WCAG AA (5.1:1).
    primary: '#557662',
    onPrimary: '#ffffff',
    primaryContainer: '#e2ebe4',
    onPrimaryContainer: '#2f4a3a',
    // One accent only: the hero action (List food, mic) uses the same sage.
    secondary: '#557662',
    onSecondary: '#ffffff',
    secondaryContainer: '#dfe8e1',
    onSecondaryContainer: '#2f4a3a',
    // Warm Alabaster canvas, Soft Oatmeal cards, hairline borders instead of heavy shadows.
    surface: '#f9f8f6',
    surfaceContainerLow: '#f1efea',
    surfaceContainer: '#ebe8e2',
    surfaceContainerHigh: '#e1ddd6',
    onSurface: '#2c2e2d',
    // Muted Slate (#767A77) deepened for AA on oatmeal cards.
    onSurfaceMuted: '#656966',
    outline: '#e5e2dc',
    outlineStrong: '#a9a59e',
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
    scrim: 'rgba(44, 46, 45, 0.45)',
    mapRoute: '#557662',
    mapVolunteer: '#8c5a33',
    // Hero screens only (splash, landing, sign-in).
    winterSkyTop: '#24332b',
    winterSkyBottom: '#6b8e78',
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
    md: '16px',
    lg: '24px',
    xl: '28px',
    full: '9999px',
  },
  elevation: {
    // Level one is a hairline border, not a shadow.
    one: '0 0 0 1px #e5e2dc',
    two: '0 0 0 1px #e5e2dc, 0 6px 16px rgba(44, 46, 45, 0.06)',
    three: '0 12px 32px rgba(44, 46, 45, 0.14)',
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
