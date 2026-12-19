/** Centralized REST endpoint paths matching `docs/api.md` (`/v1`). */
export const ENDPOINTS = {
  auth: {
    sendCode: '/auth/otp/send',
    verifyCode: '/auth/otp/verify',
  },
  me: {
    profile: '/me',
    donorRole: '/me/roles/donor',
    roleOnboard: (role: string, scopeId: string) => `/me/roles/${encodeURIComponent(role)}/${encodeURIComponent(scopeId)}/onboard`,
    terms: '/me/terms',
    notificationPrefs: '/me/notification-prefs',
  },
  terms: {
    current: '/terms/current',
  },
  uploads: '/uploads',
  listings: {
    root: '/listings',
    byId: (id: string) => `/listings/${encodeURIComponent(id)}`,
    voiceTurns: (id: string) => `/listings/${encodeURIComponent(id)}/voice-turns`,
    voiceSkip: (id: string) => `/listings/${encodeURIComponent(id)}/voice-turns/skip`,
    confirm: (id: string) => `/listings/${encodeURIComponent(id)}/confirm`,
    withdraw: (id: string) => `/listings/${encodeURIComponent(id)}/withdraw`,
    remainder: (id: string) => `/listings/${encodeURIComponent(id)}/remainder`,
    label: (id: string) => `/listings/${encodeURIComponent(id)}/label`,
    audit: (id: string) => `/listings/${encodeURIComponent(id)}/audit`,
  },
  sites: {
    byId: (siteId: string) => `/sites/${encodeURIComponent(siteId)}`,
    offers: (siteId: string) => `/sites/${encodeURIComponent(siteId)}/offers`,
    headcount: (siteId: string, date: string, mealServiceId: string) =>
      `/sites/${encodeURIComponent(siteId)}/headcount/${encodeURIComponent(date)}/${encodeURIComponent(mealServiceId)}`,
    pause: (siteId: string) => `/sites/${encodeURIComponent(siteId)}/pause`,
    jobs: (siteId: string) => `/sites/${encodeURIComponent(siteId)}/jobs`,
  },
  shares: {
    accept: (shareId: string) => `/shares/${encodeURIComponent(shareId)}/accept`,
    reject: (shareId: string) => `/shares/${encodeURIComponent(shareId)}/reject`,
    cancel: (shareId: string) => `/shares/${encodeURIComponent(shareId)}/cancel`,
    claim: (shareId: string) => `/shares/${encodeURIComponent(shareId)}/claim`,
  },
  orgs: {
    openShares: (orgId: string) => `/orgs/${encodeURIComponent(orgId)}/open-shares`,
    overview: (orgId: string) => `/orgs/${encodeURIComponent(orgId)}/overview`,
  },
  volunteers: {
    me: '/volunteers/me',
    jobs: '/volunteers/me/jobs',
    trainingComplete: '/volunteers/me/training-complete',
  },
  jobs: {
    byId: (jobId: string) => `/jobs/${encodeURIComponent(jobId)}`,
    startTrip: (jobId: string) => `/jobs/${encodeURIComponent(jobId)}/start-trip`,
    release: (jobId: string) => `/jobs/${encodeURIComponent(jobId)}/release`,
    pickup: (jobId: string) => `/jobs/${encodeURIComponent(jobId)}/pickup`,
    splitProof: (jobId: string) => `/jobs/${encodeURIComponent(jobId)}/split-proof`,
    handover: (jobId: string) => `/jobs/${encodeURIComponent(jobId)}/handover`,
    confirmDelivery: (jobId: string) => `/jobs/${encodeURIComponent(jobId)}/confirm-delivery`,
    siteOutcome: (jobId: string) => `/jobs/${encodeURIComponent(jobId)}/site-outcome`,
    discard: (jobId: string) => `/jobs/${encodeURIComponent(jobId)}/discard`,
    positions: (jobId: string) => `/jobs/${encodeURIComponent(jobId)}/positions`,
    position: (jobId: string) => `/jobs/${encodeURIComponent(jobId)}/position`,
  },
  notifications: {
    root: '/notifications',
    read: (id: string) => `/notifications/${encodeURIComponent(id)}/read`,
    readAll: '/notifications/read-all',
  },
  impact: {
    publicSummary: '/public/impact',
    publicView: (view: string) => `/public/impact/views/${encodeURIComponent(view)}`,
    me: '/impact/me',
  },
  admin: {
    orgs: '/admin/orgs',
    orgStatus: (orgId: string) => `/admin/orgs/${encodeURIComponent(orgId)}/status`,
    donors: '/admin/donors',
    donorStatus: (donorId: string) => `/admin/donors/${encodeURIComponent(donorId)}/status`,
    alerts: '/admin/alerts',
    safetyMetrics: '/admin/safety-metrics',
    hideJourney: (listingId: string) => `/admin/journeys/${encodeURIComponent(listingId)}/hide`,
  },
} as const;
