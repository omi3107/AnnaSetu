import { useIsDesktop } from '../../design';
import { DesktopShell } from './DesktopShell';
import { MobileShell } from './MobileShell';
import './shells.css';

/** Picks the shell by viewport width (breakpoint from the design tokens). */
export function AppShell() {
  return useIsDesktop() ? <DesktopShell /> : <MobileShell />;
}
