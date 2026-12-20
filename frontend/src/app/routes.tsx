import type { RouteObject } from 'react-router';
import { AccountPage, AdminPage, DonorSignUpPage, RoleSetupPage, RequireAuth, SignInPage, WelcomePage } from '../features/accounts-roles';
import { ImpactDashboardPage, MyImpactPage } from '../features/impact-dashboard';
import { LandingGate } from '../features/landing';
import { JobsPage } from '../features/jobs-tracking';
import { OfferInboxPage } from '../features/matching-offers';
import { NotificationsPage } from '../features/notifications';
import { OrgOverviewPage, SitePage, SiteSettingsPage } from '../features/site-ops';
import { DraftReviewPage, SpeakToListPage } from '../features/speak-to-list';
import { HomePage } from './HomePage';
import { NotFoundPage } from './NotFoundPage';
import { AppShell } from './shells/AppShell';

export const routes: RouteObject[] = [
  { path: 'sign-in', element: <SignInPage /> },
  {
    element: <LandingGate />,
    children: [
      {
        element: <AppShell />,
        children: [
          // Public: no sign-in (D50).
          { path: 'impact', element: <ImpactDashboardPage /> },
          {
            element: <RequireAuth />,
            children: [
              { index: true, element: <HomePage /> },
              { path: 'welcome', element: <WelcomePage /> },
              { path: 'welcome/donor', element: <DonorSignUpPage /> },
              { path: 'roles/:role/:scopeId/setup', element: <RoleSetupPage /> },
              { path: 'list', element: <SpeakToListPage /> },
              { path: 'list/:listingId', element: <DraftReviewPage /> },
              { path: 'offers', element: <OfferInboxPage /> },
              { path: 'jobs', element: <JobsPage /> },
              { path: 'site', element: <SitePage /> },
              { path: 'site/settings', element: <SiteSettingsPage /> },
              { path: 'site/:siteId', element: <SitePage /> },
              { path: 'site/:siteId/settings', element: <SiteSettingsPage /> },
              { path: 'org', element: <OrgOverviewPage /> },
              { path: 'notifications', element: <NotificationsPage /> },
              { path: 'account', element: <AccountPage /> },
              { path: 'admin', element: <AdminPage /> },
              { path: 'impact/me', element: <MyImpactPage /> },
            ],
          },
          { path: '*', element: <NotFoundPage /> },
        ],
      },
    ],
  },
];
