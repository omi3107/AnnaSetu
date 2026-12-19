import { useIsDesktop } from '../../design';
import { InboxProvider } from '../../features/notifications';
import { DesktopShell } from './DesktopShell';
import { MobileShell } from './MobileShell';
import './shells.css';

/** Picks the shell by viewport width (breakpoint from the design tokens); the inbox is app-wide. */
export function AppShell() {
  const desktop = useIsDesktop();
  return <InboxProvider>{desktop ? <DesktopShell /> : <MobileShell />}</InboxProvider>;
}
