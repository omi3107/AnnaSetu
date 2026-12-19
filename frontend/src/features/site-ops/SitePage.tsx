import { useTranslation } from 'react-i18next';
import { useParams } from 'react-router';
import { useAuth } from '../accounts-roles';
import { SiteHome } from './SiteHome';
import { SiteSettingsForm } from './SiteSettings';

/** `/site` (Site In-charge's own) and `/site/:siteId` (Org Admin for one of their Sites).
 *  The server decides access (D27); this only picks the Site. Spec: docs/specs/site-ops.md */
function useSiteId(): { siteId: string | null; isOrgAdmin: boolean } {
  const { activeRole } = useAuth();
  const params = useParams();
  const isOrgAdmin = activeRole?.role === 'ORG_ADMIN';
  if (params.siteId) return { siteId: isOrgAdmin ? params.siteId : null, isOrgAdmin };
  return { siteId: activeRole?.role === 'SITE_INCHARGE' ? (activeRole.scopeId ?? null) : null, isOrgAdmin };
}

function NeedRole() {
  const { t } = useTranslation();
  return (
    <section className="so-page">
      <h1>{t('pages.site.title')}</h1>
      <p>{t('site.needRole')}</p>
    </section>
  );
}

export function SitePage() {
  const { siteId, isOrgAdmin } = useSiteId();
  return siteId ? <SiteHome siteId={siteId} onBehalf={isOrgAdmin} /> : <NeedRole />;
}

export function SiteSettingsPage() {
  const { siteId, isOrgAdmin } = useSiteId();
  return siteId ? <SiteSettingsForm siteId={siteId} isOrgAdmin={isOrgAdmin} /> : <NeedRole />;
}
