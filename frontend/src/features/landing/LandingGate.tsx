import { Outlet, useLocation } from 'react-router';
import { useAuth } from '../accounts-roles';
import { LandingPage } from './LandingPage';

/** Signed-out visitors at `/` see the Landing; everyone else gets the app. */
export function LandingGate() {
  const { status } = useAuth();
  const { pathname } = useLocation();
  return status === 'signedOut' && pathname === '/' ? <LandingPage /> : <Outlet />;
}
