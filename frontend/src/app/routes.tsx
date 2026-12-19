
import type { RouteObject } from 'react-router';

import { AccountPage } from '../features/accounts-roles';
import { DonorDashboard } from '../features/accounts-roles/DonorDashboard';
import { OrganizationAdminPage } from '../features/accounts-roles/OrganizationAdminPage';
import { ImpactDashboardPage } from '../features/impact-dashboard';
import { JobsPage } from '../features/jobs-tracking';
import { OfferInboxPage } from '../features/matching-offers';
import { NotificationsPage } from '../features/notifications';
import { SitePage } from '../features/site-ops';
import { SpeakToListPage } from '../features/speak-to-list';

import { HomePage } from './HomePage';
import { NotFoundPage } from './NotFoundPage';
import { AppShell } from './shells/AppShell';

export const routes: RouteObject[] = [
  {
    element: <AppShell />,
    children: [
      { index: true, element: <HomePage /> },
      { path: 'dashboard', element: <DonorDashboard /> },
      { path: 'admin', element: <OrganizationAdminPage /> },
      { path: 'list', element: <SpeakToListPage /> },
      { path: 'offers', element: <OfferInboxPage /> },
      { path: 'jobs', element: <JobsPage /> },
      { path: 'site', element: <SitePage /> },
      { path: 'impact', element: <ImpactDashboardPage /> },
      { path: 'notifications', element: <NotificationsPage /> },
      { path: 'account', element: <AccountPage /> },
      { path: '*', element: <NotFoundPage /> },
    ],
  },
];
