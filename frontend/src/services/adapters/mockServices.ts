import { ForbiddenError, NotFoundError, ValidationError, ConflictError, ActionRequiredError } from '../../lib/api/errors';
import type { Role } from '../../lib/api/roles';
import { session } from '../../lib/api/session';
import type {
  Donor,
  Job,
  Listing,
  Offer,
  SafetyReason,
  User,
  VerdictLevel,
} from '../../types';
import type {
  AdminService,
  AuthService,
  ImpactService,
  JobService,
  ListingService,
  NotificationService,
  OfferService,
  ServiceRegistry,
  SiteService,
} from '../api/contracts';
import {
  DEMO_TERMS,
  SEED_AUDIT,
  SEED_DONORS,
  SEED_IMPACT,
  SEED_JOBS,
  SEED_LISTINGS,
  SEED_NOTIFICATIONS,
  SEED_OFFERS,
  SEED_ORGS,
  SEED_SITES,
  SEED_USERS,
  SEED_VOLUNTEERS,
} from './mockData';

const clone = <T,>(v: T): T => structuredClone(v);
const delay = (ms = 180) => new Promise((r) => setTimeout(r, ms));
const uid = (prefix: string) => `${prefix}_${Math.random().toString(36).slice(2, 8).toUpperCase()}`;

/**
 * Sample Verdict fixture adapter for mock mode ONLY.
 * Real food-safety rules live in the Python backend; this helper returns clearly marked
 * sample responses (`rulesVersion: 'mock-sample-v1'`) so UI states can be demonstrated.
 */
function sampleMockVerdict(listing: Pick<Listing, 'dishes' | 'cookedAtUnknown' | 'holdingState' | 'servedOrDisplayed'>): {
  verdict: VerdictLevel;
  reasons: SafetyReason[];
  safeUntil: string;
  setByDish?: string;
} {
  const now = Date.now();
  const hasDiscard = listing.dishes.some(
    (d) => d.foodCategories.includes('CUT_FRUIT_SALAD') || /scrambled\s*egg|anda\s*bhurji/i.test(d.name),
  );
  if (hasDiscard) {
    const culprit = listing.dishes.find(
      (d) => d.foodCategories.includes('CUT_FRUIT_SALAD') || /scrambled\s*egg|anda\s*bhurji/i.test(d.name),
    );
    return {
      verdict: 'UNSAFE',
      reasons: [{ code: 'DISCARD_LIST', params: { dish: culprit?.name ?? 'Dish' } }],
      safeUntil: new Date(now + 30 * 60_000).toISOString(),
      setByDish: culprit?.name,
    };
  }

  const reasons: SafetyReason[] = [];
  if (listing.cookedAtUnknown) reasons.push({ code: 'COOKED_TIME_ASSUMED', params: { hours: 2 } });
  if (listing.holdingState === 'ROOM_TEMP' || listing.holdingState === null) {
    reasons.push({ code: 'HIGH_RISK_ROOM_TEMP', params: { dish: listing.dishes[0]?.name ?? 'Meal' } });
  }
  if (listing.servedOrDisplayed) reasons.push({ code: 'ON_DISPLAY', params: {} });

  if (reasons.length > 0) {
    return {
      verdict: 'CAUTION',
      reasons,
      safeUntil: new Date(now + 90 * 60_000).toISOString(),
      setByDish: listing.dishes[0]?.name,
    };
  }

  return {
    verdict: 'SAFE',
    reasons: [{ code: 'HOT_HELD', params: {} }],
    safeUntil: new Date(now + 4 * 3_600_000).toISOString(),
    setByDish: listing.dishes[0]?.name,
  };
}

export function createMockServices(): ServiceRegistry {
  let users = clone(SEED_USERS);
  let donors = clone(SEED_DONORS);
  let orgs = clone(SEED_ORGS);
  let sites = clone(SEED_SITES);
  let volunteers = clone(SEED_VOLUNTEERS);
  let listings = clone(SEED_LISTINGS);
  let offers = clone(SEED_OFFERS);
  let jobs = clone(SEED_JOBS);
  let audit = clone(SEED_AUDIT);
  let notifications = clone(SEED_NOTIFICATIONS);
  let impactState = clone(SEED_IMPACT);
  let currentUserEmail: string | null = null;

  const getCurrentUser = (): User => {
    if (!currentUserEmail || !users[currentUserEmail]) {
      throw new ForbiddenError({ status: 401, code: 'UNAUTHENTICATED', message: 'Please sign in first.' });
    }
    return users[currentUserEmail]!;
  };

  const auth: AuthService = {
    async sendCode({ email }) {
      await delay();
      if (!email.includes('@')) {
        throw new ValidationError({ status: 400, code: 'VALIDATION_FAILED', message: 'Enter a valid email address.' });
      }
      return { sent: true, hint: 'Demo OTP: use any 6 digits (e.g. 123456).' };
    },
    async verifyCode({ email, code }) {
      await delay();
      const normalized = email.trim().toLowerCase();
      if (!/^\d{6}$/.test(code.trim())) {
        throw new ValidationError({ status: 400, code: 'VALIDATION_FAILED', message: 'Enter the 6-digit verification code.' });
      }
      if (!users[normalized]) {
        users[normalized] = {
          userId: uid('USR'),
          name: normalized.split('@')[0] || 'AnnaSetu Member',
          email: normalized,
          preferredLanguage: 'en',
          notificationPrefs: { email: true, push: true },
          memberships: [],
          createdAt: new Date().toISOString(),
        };
      }
      currentUserEmail = normalized;
      const user = users[normalized]!;
      const token = `mock-token-${user.userId}`;
      session.setTokenProvider(async () => token);
      if (user.lastActiveRole) {
        const [role, scopeId] = user.lastActiveRole.split(':') as [Role, string | undefined];
        session.setActiveRole({ role, scopeId });
      } else {
        session.setActiveRole(null);
      }
      return {
        token,
        user: clone(user),
        expiresAt: new Date(Date.now() + 30 * 86_400_000).toISOString(),
      };
    },
    async getMe() {
      await delay(80);
      return clone(getCurrentUser());
    },
    async updateMe(req) {
      await delay();
      const user = getCurrentUser();
      Object.assign(user, req);
      return clone(user);
    },
    async signUpDonor(req) {
      await delay();
      const user = getCurrentUser();
      const fssai = req.fssaiNumber?.trim() || req.licensedCaterer?.fssaiNumber?.trim() || '';
      if (!/^[12]\d{13}$/.test(fssai)) {
        throw new ValidationError({
          status: 400,
          code: 'FSSAI_FORMAT_INVALID',
          message: 'FSSAI number must be 14 digits starting with 1 or 2.',
        });
      }
      const donorId = uid('DON');
      const donor: Donor = {
        donorId,
        donorType: req.donorType,
        businessName: req.businessName,
        fssaiNumber: req.fssaiNumber,
        licensedCaterer: req.licensedCaterer,
        pickupAddress: req.pickupAddress,
        termsAcceptedAt: new Date().toISOString(),
        termsVersion: req.termsVersion,
        status: 'ACTIVE',
        reliabilityScore: 0.9,
      };
      donors = [donor, ...donors];
      user.memberships.push({
        role: 'DONOR',
        scopeId: donorId,
        scopeName: req.businessName,
        status: 'ACTIVE',
        onboardedAt: new Date().toISOString(),
      });
      user.lastActiveRole = `DONOR:${donorId}`;
      session.setActiveRole({ role: 'DONOR', scopeId: donorId });
      return { user: clone(user), donor: clone(donor) };
    },
    async onboardRole(req) {
      await delay();
      const user = getCurrentUser();
      const m = user.memberships.find((item) => item.role === req.role && (item.scopeId ?? '') === (req.scopeId ?? ''));
      if (m) {
        m.status = 'ACTIVE';
        m.onboardedAt = new Date().toISOString();
      }
      if (req.name) user.name = req.name;
      if (req.phone) user.phone = req.phone;
      if (req.role === 'VOLUNTEER') {
        const existing = volunteers.find((v) => v.userId === user.userId);
        if (existing) {
          if (req.vehicle) existing.vehicle = req.vehicle;
          if (req.capacityPlates) existing.capacityPlates = req.capacityPlates;
          if (req.trainingAccepted) existing.trainingCompletedAt = new Date().toISOString();
        }
      }
      user.lastActiveRole = req.scopeId ? `${req.role}:${req.scopeId}` : req.role;
      session.setActiveRole({ role: req.role, scopeId: req.scopeId || undefined });
      return clone(user);
    },
    async getCurrentTerms() {
      return clone(DEMO_TERMS);
    },
    async acceptTerms() {
      await delay(80);
    },
    async signOut() {
      currentUserEmail = null;
      session.setTokenProvider(async () => null);
      session.setActiveRole(null);
    },
  };

  const listingsService: ListingService = {
    async createDraft() {
      await delay();
      const active = session.getActiveRole();
      const donor = donors.find((d) => d.donorId === active?.scopeId) ?? donors[0]!;
      const listingId = uid('LST');
      const nowIso = new Date().toISOString();
      const draft: Listing = {
        listingId,
        donorId: donor.donorId,
        donorName: donor.businessName,
        donorType: donor.donorType,
        state: 'DRAFT',
        plates: 0,
        cookedAtUnknown: false,
        holdingState: 'HOT',
        servedOrDisplayed: false,
        pickupAddress: donor.pickupAddress,
        pickupWindow: { start: nowIso, end: new Date(Date.now() + 3_600_000).toISOString() },
        photoKeys: [],
        photoUrls: [],
        dishes: [],
        verdict: 'CAUTION',
        reasons: [{ code: 'COOKED_TIME_ASSUMED', params: { hours: 2 } }],
        safeUntil: new Date(Date.now() + 2 * 3_600_000).toISOString(),
        assessedAt: nowIso,
        rulesVersion: 'mock-sample-v1',
        expired: false,
        intake: { status: 'CAPTURING', round: 0, turns: [] },
        fieldSources: {},
        discardedPlates: 0,
        shares: [],
        jobs: [],
        createdAt: nowIso,
        version: 1,
      };
      listings = [draft, ...listings];
      return clone(draft);
    },
    async listOwn(state) {
      await delay(100);
      const filtered = state ? listings.filter((l) => l.state === state) : listings;
      return { items: clone(filtered) };
    },
    async getListing(listingId) {
      await delay(80);
      const found = listings.find((l) => l.listingId === listingId);
      if (!found) throw new NotFoundError({ status: 404, code: 'NOT_FOUND', message: 'Listing not found.' });
      return clone(found);
    },
    async presignUpload(req) {
      await delay(120);
      const key = `${req.kind.toLowerCase()}/${req.listingId ?? req.jobId ?? 'tmp'}/${Date.now()}.bin`;
      return { key, url: `mock://upload/${key}`, expiresAt: new Date(Date.now() + 300_000).toISOString() };
    },
    async submitVoiceTurn(listingId, req) {
      await delay(500);
      const found = listings.find((l) => l.listingId === listingId);
      if (!found) throw new NotFoundError({ status: 404, code: 'NOT_FOUND', message: 'Listing not found.' });
      const transcript =
        req.text?.trim() ||
        '200 plate veg pulao aur paneer butter masala bacha hai, 8 baje bana aur abhi garam rakha hai';
      const round = (found.intake?.round ?? 0) + 1;
      const hasTime = /baje|pm|am|hour|min|abhi/i.test(transcript) || Boolean(found.cookedAt);
      const dishes = found.dishes.length
        ? found.dishes
        : [
            {
              dishId: uid('DSH'),
              listingId,
              name: 'Veg Pulao',
              foodCategories: ['RICE' as const],
              holdingState: 'HOT' as const,
              diet: 'VEG' as const,
              allergens: [],
              indivisible: false,
              plates: 100,
            },
            {
              dishId: uid('DSH'),
              listingId,
              name: 'Paneer Butter Masala',
              foodCategories: ['GRAVY' as const, 'DAIRY' as const],
              holdingState: 'HOT' as const,
              diet: 'VEG' as const,
              allergens: ['Dairy'],
              indivisible: false,
              plates: 100,
            },
          ];
      found.dishes = dishes;
      found.plates = found.plates || 200;
      found.originalQuantity = found.originalQuantity ?? { value: 80, unit: 'kg' };
      found.holdingState = 'HOT';
      if (hasTime && !found.cookedAt) {
        found.cookedAt = new Date(Date.now() - 60 * 60_000).toISOString();
        found.cookedAtUnknown = false;
      }
      const nextVerdict = sampleMockVerdict(found);
      Object.assign(found, nextVerdict);
      found.intake = {
        status: !hasTime && round < 3 ? 'ASKING' : 'REVIEW',
        round,
        detectedLanguage: 'hinglish',
        turns: [
          ...(found.intake?.turns ?? []),
          {
            turnNo: round,
            speaker: 'DONOR',
            audioKey: req.audioKey,
            transcript,
            language: 'hinglish',
            at: new Date().toISOString(),
          },
        ],
        pendingQuestion:
          !hasTime && round < 3
            ? {
                questionText: 'Khana lagbhag kitne baje bana tha? (About what time was the food cooked?)',
                targetFields: ['cookedAt'],
                round,
              }
            : undefined,
      };
      found.aiExtraction = {
        model: 'mock-bedrock-adapter',
        fallbackUsed: false,
        confidence: { plates: 0.91, dishes: 0.88, cookedAt: hasTime ? 0.86 : 0.45 },
      };
      return clone(found);
    },
    async skipFollowUp(listingId) {
      await delay(100);
      const found = listings.find((l) => l.listingId === listingId);
      if (!found) throw new NotFoundError({ status: 404, code: 'NOT_FOUND', message: 'Listing not found.' });
      if (found.intake) {
        found.intake.status = 'REVIEW';
        found.intake.pendingQuestion = undefined;
      }
      return clone(found);
    },
    async patchListing(listingId, req) {
      await delay(150);
      const found = listings.find((l) => l.listingId === listingId);
      if (!found) throw new NotFoundError({ status: 404, code: 'NOT_FOUND', message: 'Listing not found.' });
      if (req.plates !== undefined) found.plates = req.plates;
      if (req.originalQuantity !== undefined) found.originalQuantity = req.originalQuantity;
      if (req.cookedAt !== undefined) found.cookedAt = req.cookedAt ?? undefined;
      if (req.cookedAtUnknown !== undefined) found.cookedAtUnknown = req.cookedAtUnknown;
      if (req.holdingState !== undefined) found.holdingState = req.holdingState;
      if (req.servedOrDisplayed !== undefined) found.servedOrDisplayed = req.servedOrDisplayed;
      if (req.pickupAddress) found.pickupAddress = req.pickupAddress;
      if (req.pickupWindow) found.pickupWindow = req.pickupWindow;
      if (req.photoKeys) {
        found.photoKeys = req.photoKeys;
        if (!found.photoUrls?.length && req.photoKeys.length > 0) {
          found.photoUrls = ['https://images.unsplash.com/photo-1585937421612-70a008356fbe?auto=format&fit=crop&w=800&q=80'];
        }
      }
      if (req.dishes) {
        found.dishes = req.dishes.map((d) => ({ ...d, dishId: d.dishId ?? uid('DSH'), listingId }));
      }
      const next = sampleMockVerdict(found);
      Object.assign(found, next);
      found.assessedAt = new Date().toISOString();
      found.version += 1;
      return clone(found);
    },
    async confirmListing(listingId, decision) {
      await delay(250);
      const found = listings.find((l) => l.listingId === listingId);
      if (!found) throw new NotFoundError({ status: 404, code: 'NOT_FOUND', message: 'Listing not found.' });
      if (found.photoKeys.length === 0) {
        throw new ValidationError({ status: 400, code: 'VALIDATION_FAILED', message: 'Attach at least 1 food photo.' });
      }
      if ((found.verdict === 'UNSAFE' || found.expired) && (!decision.reason?.trim() || decision.decision !== 'ACCEPT')) {
        throw new ActionRequiredError({
          status: 422,
          code: 'ACCEPT_REQUIRED',
          message: 'Unsafe or Expired food requires explicit I accept with a Reason.',
        });
      }
      found.state = 'OPEN';
      found.confirmedAt = new Date().toISOString();
      found.fssaiLabel = {
        foodNames: found.dishes.map((d) => d.name),
        sourceName: found.donorName ?? 'Donor Kitchen',
        sourceArea: found.pickupAddress.area,
        fssaiNumber: found.catererLicence ?? '11524001000123',
        preparedAt: found.cookedAt ?? found.createdAt,
        preparedAtAssumed: found.cookedAtUnknown,
        consumeBy: found.safeUntil,
        diets: Array.from(new Set(found.dishes.map((d) => d.diet))),
        allergens: Array.from(new Set(found.dishes.flatMap((d) => d.allergens))),
        listingRef: found.listingId,
      };
      // Mock matching generates one sample Offer for Shahdara Site 1
      const share: Offer = {
        shareId: uid('SHR'),
        listingId: found.listingId,
        siteId: 'SITE_SHAHDARA_1',
        siteName: 'Shahdara Site 1',
        siteArea: 'Shahdara',
        sensitiveSite: false,
        orgId: 'ORG_DFRN',
        state: 'OFFERED',
        platesOffered: found.plates,
        platesAccepted: 0,
        platesUnclaimed: 0,
        dishes: found.dishes.map((d) => ({
          dishId: d.dishId,
          name: d.name,
          plates: d.plates ?? found.plates,
          ratio: 1,
          indivisible: d.indivisible,
        })),
        matchScore: 0.89,
        matchReason: { distanceKm: 4.5, travelMin: 15, need: 145, marginMin: 120 },
        caution: found.verdict !== 'SAFE',
        isTopUp: false,
        offeredAt: new Date().toISOString(),
        replyBy: new Date(Date.now() + 10 * 60_000).toISOString(),
        donorArea: found.pickupAddress.area,
        donorType: found.donorType ?? 'CATERER',
        photoUrls: found.photoUrls ?? [],
        verdict: found.verdict,
        reasons: found.reasons,
        safeUntil: found.safeUntil,
        expired: found.expired,
        expectedArrival: new Date(Date.now() + 30 * 60_000).toISOString(),
        mealServiceName: 'Dinner',
      };
      found.shares = [share];
      offers = [share, ...offers];
      audit.unshift({
        entryId: uid('AUD'),
        listingId: found.listingId,
        at: new Date().toISOString(),
        entity: 'LISTING',
        entityId: found.listingId,
        action: 'VERDICT_SET',
        fromState: 'DRAFT',
        toState: 'OPEN',
        actorUserId: getCurrentUser().userId,
        actorRole: 'DONOR',
        decision: decision.decision,
        reason: decision.reason ?? 'Confirmed by Donor',
        verdict: found.verdict,
        safeUntil: found.safeUntil,
        rulesVersion: found.rulesVersion,
        plates: found.plates,
        area: found.pickupAddress.area,
      });
      return clone(found);
    },
    async withdrawListing(listingId, reason) {
      await delay();
      const found = listings.find((l) => l.listingId === listingId);
      if (!found) throw new NotFoundError({ status: 404, code: 'NOT_FOUND', message: 'Listing not found.' });
      if (!reason.trim()) throw new ValidationError({ status: 400, code: 'REASON_REQUIRED', message: 'Reason is required.' });
      found.state = 'WITHDRAWN';
      found.shares.forEach((s) => {
        if (s.state === 'OFFERED') s.state = 'WITHDRAWN';
      });
      return clone(found);
    },
    async handleRemainder(listingId, req) {
      await delay();
      const found = listings.find((l) => l.listingId === listingId);
      if (!found) throw new NotFoundError({ status: 404, code: 'NOT_FOUND', message: 'Listing not found.' });
      if (req.action === 'DISCARD') {
        found.discardedPlates += Math.max(0, found.plates - found.shares.reduce((s, sh) => s + sh.platesAccepted, 0));
        found.state = 'CLOSED';
      }
      return clone(found);
    },
    async getFssaiLabel(listingId) {
      await delay(80);
      const found = listings.find((l) => l.listingId === listingId);
      if (!found?.fssaiLabel) throw new NotFoundError({ status: 404, code: 'NOT_FOUND', message: 'Label not generated yet.' });
      return clone(found.fssaiLabel);
    },
    async getAuditTrail(listingId) {
      await delay(80);
      return clone(audit.filter((a) => a.listingId === listingId));
    },
  };

  const offerService: OfferService = {
    async getSiteOffers(siteId, state) {
      await delay(100);
      const list = offers.filter((o) => o.siteId === siteId && (!state || o.state === state));
      return clone(list);
    },
    async acceptShare(shareId, req) {
      await delay();
      const offer = offers.find((o) => o.shareId === shareId);
      if (!offer) throw new NotFoundError({ status: 404, code: 'NOT_FOUND', message: 'Offer not found.' });
      if (offer.state !== 'OFFERED') {
        throw new ConflictError({ status: 409, code: 'SHARE_NOT_OFFERED', message: 'Already offered elsewhere.' });
      }
      if ((offer.verdict === 'UNSAFE' || offer.expired) && !req.reason?.trim()) {
        throw new ActionRequiredError({
          status: 422,
          code: 'ACCEPT_REQUIRED',
          message: 'Accepting Unsafe or Expired food requires a Reason.',
        });
      }
      const acceptedPlates = req.plates ?? offer.platesOffered;
      offer.state = 'ACCEPTED';
      offer.platesAccepted = acceptedPlates;
      offer.platesUnclaimed = acceptedPlates;
      offer.decidedAt = new Date().toISOString();
      offer.reason = req.reason;
      const listing = listings.find((l) => l.listingId === offer.listingId);
      if (listing) {
        const sh = listing.shares.find((s) => s.shareId === shareId);
        if (sh) Object.assign(sh, { state: 'ACCEPTED', platesAccepted: acceptedPlates, platesUnclaimed: acceptedPlates });
        listing.state = 'MATCHED';
      }
      return clone(offer);
    },
    async rejectShare(shareId, reason) {
      await delay();
      if (!reason.trim()) throw new ValidationError({ status: 400, code: 'REASON_REQUIRED', message: 'Reason is required.' });
      const offer = offers.find((o) => o.shareId === shareId);
      if (!offer) throw new NotFoundError({ status: 404, code: 'NOT_FOUND', message: 'Offer not found.' });
      offer.state = 'REJECTED';
      offer.reason = reason;
      return clone(offer);
    },
    async cancelShare(shareId, reason) {
      await delay();
      if (!reason.trim()) throw new ValidationError({ status: 400, code: 'REASON_REQUIRED', message: 'Reason is required.' });
      const offer = offers.find((o) => o.shareId === shareId);
      if (!offer) throw new NotFoundError({ status: 404, code: 'NOT_FOUND', message: 'Offer not found.' });
      offer.state = 'CANCELLED';
      offer.reason = reason;
      return clone(offer);
    },
  };

  const siteService: SiteService = {
    async getSite(siteId) {
      await delay(100);
      const found = sites.find((s) => s.siteId === siteId) ?? sites[0]!;
      return clone(found);
    },
    async setHeadcount(siteId, date, mealServiceId, headcount) {
      await delay();
      const site = sites.find((s) => s.siteId === siteId);
      if (!site) throw new NotFoundError({ status: 404, code: 'NOT_FOUND', message: 'Site not found.' });
      const hc = site.headcounts?.find((h) => h.mealServiceId === mealServiceId);
      if (hc) {
        hc.date = date;
        hc.headcount = headcount;
        hc.estimated = false;
        hc.need = Math.max(0, headcount - hc.platesReceived);
      }
      return clone(site);
    },
    async pauseOffers(siteId, paused) {
      await delay();
      const site = sites.find((s) => s.siteId === siteId);
      if (!site) throw new NotFoundError({ status: 404, code: 'NOT_FOUND', message: 'Site not found.' });
      site.offersPausedUntil = paused ? new Date(Date.now() + 8 * 3_600_000).toISOString() : undefined;
      return clone(site);
    },
    async updateSite(siteId, req) {
      await delay();
      const site = sites.find((s) => s.siteId === siteId);
      if (!site) throw new NotFoundError({ status: 404, code: 'NOT_FOUND', message: 'Site not found.' });
      Object.assign(site, req);
      return clone(site);
    },
    async getSiteJobs(siteId, state) {
      await delay(100);
      return clone(jobs.filter((j) => j.siteId === siteId && (!state || j.state === state)));
    },
    async getOrgOverview(orgId) {
      await delay(140);
      const org = orgs.find((o) => o.orgId === orgId) ?? orgs[0]!;
      return clone({
        org,
        sites: sites.filter((s) => s.orgId === org.orgId),
        volunteers: volunteers.filter((v) => v.orgId === org.orgId),
        activeJobs: jobs.filter((j) => j.orgId === org.orgId && ['ASSIGNED', 'PICKED_UP', 'HANDED_OVER'].includes(j.state)),
        pendingOffers: offers.filter((o) => o.orgId === org.orgId && o.state === 'OFFERED'),
        escalationsAndDecisions: audit.slice(0, 8),
        impact: { mealsServed: 4920, estimatedKg: 1968, deliveriesCount: 38 },
      });
    },
  };

  const jobService: JobService = {
    async getOpenShares(orgId) {
      await delay(100);
      return clone(
        offers
          .filter((o) => o.orgId === orgId && o.state === 'ACCEPTED' && o.platesUnclaimed > 0)
          .map((o) => ({ ...o })), // Sensitive Site exact address never appears on open shares (D27)
      );
    },
    async getMyJobs(state) {
      await delay(100);
      return clone(jobs.filter((j) => !state || j.state === state));
    },
    async getVolunteerProfile() {
      await delay(80);
      const userId = currentUserEmail ? users[currentUserEmail]?.userId : 'USR_VOL_ARJUN';
      return clone(volunteers.find((v) => v.userId === userId) ?? volunteers[0]!);
    },
    async updateVolunteerProfile(req) {
      await delay();
      const vol = volunteers[0]!;
      Object.assign(vol, req);
      return clone(vol);
    },
    async completeTraining() {
      await delay();
      const vol = volunteers[0]!;
      vol.trainingCompletedAt = new Date().toISOString();
      return clone(vol);
    },
    async getJob(jobId) {
      await delay(80);
      const job = jobs.find((j) => j.jobId === jobId);
      if (!job) throw new NotFoundError({ status: 404, code: 'NOT_FOUND', message: 'Job not found.' });
      return clone(job);
    },
    async claimShare(shareId, req) {
      await delay();
      const offer = offers.find((o) => o.shareId === shareId);
      if (!offer) throw new NotFoundError({ status: 404, code: 'NOT_FOUND', message: 'Share not found.' });
      if (req.plates > offer.platesUnclaimed) {
        throw new ConflictError({ status: 409, code: 'PLATES_ALREADY_CLAIMED', message: 'Someone took these Plates first.' });
      }
      offer.platesUnclaimed -= req.plates;
      const site = sites.find((s) => s.siteId === offer.siteId);
      const hasIndivisible = offer.dishes.some((d) => d.indivisible);
      const job: Job = {
        jobId: uid('JOB'),
        shareId: offer.shareId,
        listingId: offer.listingId,
        siteId: offer.siteId,
        siteName: offer.siteName,
        siteArea: offer.siteArea,
        sensitiveSite: offer.sensitiveSite,
        orgId: offer.orgId,
        volunteerId: volunteers[0]!.userId,
        volunteerName: volunteers[0]!.name,
        state: 'ASSIGNED',
        plates: req.plates,
        dishes: offer.dishes,
        pickupArea: offer.donorArea,
        pickupAddress: SEED_DONORS[0]!.pickupAddress,
        siteAddress: site?.exactAddress ?? `Verified shelter point, ${offer.siteArea}, Delhi`,
        siteLocation: site?.location,
        verdict: offer.verdict,
        reasons: offer.reasons,
        safeUntil: offer.safeUntil,
        expired: offer.expired,
        holdingState: 'HOT',
        splitDuty: hasIndivisible,
        splitRatioPercent: Math.round((req.plates / Math.max(1, offer.platesAccepted)) * 100),
        expectedArrival: new Date(Date.now() + 28 * 60_000).toISOString(),
        simulated: false,
        version: 1,
      };
      jobs = [job, ...jobs];
      return clone(job);
    },
    async startTrip(jobId) {
      await delay();
      const job = jobs.find((j) => j.jobId === jobId);
      if (!job) throw new NotFoundError({ status: 404, code: 'NOT_FOUND', message: 'Job not found.' });
      job.tripStartedAt = new Date().toISOString();
      job.latestPosition = { lat: 28.645, lng: 77.299, at: new Date().toISOString(), etaMin: 11, simulated: job.simulated };
      return clone(job);
    },
    async releaseJob(jobId, reason) {
      await delay();
      if (!reason.trim()) throw new ValidationError({ status: 400, code: 'REASON_REQUIRED', message: 'Reason is required.' });
      const job = jobs.find((j) => j.jobId === jobId);
      if (!job) throw new NotFoundError({ status: 404, code: 'NOT_FOUND', message: 'Job not found.' });
      job.state = 'CANCELLED';
      const offer = offers.find((o) => o.shareId === job.shareId);
      if (offer) offer.platesUnclaimed += job.plates;
      return clone(job);
    },
    async submitPickup(jobId, req) {
      await delay();
      const job = jobs.find((j) => j.jobId === jobId);
      if (!job) throw new NotFoundError({ status: 404, code: 'NOT_FOUND', message: 'Job not found.' });
      if (req.decision === 'REJECT') {
        if (!req.reason?.trim()) throw new ValidationError({ status: 400, code: 'REASON_REQUIRED', message: 'Reason required.' });
        job.state = 'REJECTED_AT_PICKUP';
        return clone(job);
      }
      if (job.splitDuty && !job.splitProofKey && !job.cannotPhotographReason) {
        throw new ActionRequiredError({
          status: 422,
          code: 'SPLIT_PROOF_REQUIRED',
          message: 'Upload Split Proof or record camera failure reason before finishing pickup.',
        });
      }
      job.checklist = req.checklist;
      job.platesActual = req.platesActual;
      job.holdingState = req.holdingState;
      job.state = 'PICKED_UP';
      return clone(job);
    },
    async uploadSplitProof(jobId, req) {
      await delay();
      const job = jobs.find((j) => j.jobId === jobId);
      if (!job) throw new NotFoundError({ status: 404, code: 'NOT_FOUND', message: 'Job not found.' });
      if (req.photoKey) {
        job.splitProofKey = req.photoKey;
        job.splitProofUrl = 'https://images.unsplash.com/photo-1596797038530-2c107229654b?auto=format&fit=crop&w=600&q=80';
      }
      if (req.cannotPhotograph) job.cannotPhotographReason = req.cannotPhotograph;
      return clone(job);
    },
    async submitHandover(jobId, photoKey) {
      await delay();
      const job = jobs.find((j) => j.jobId === jobId);
      if (!job) throw new NotFoundError({ status: 404, code: 'NOT_FOUND', message: 'Job not found.' });
      job.handoverPhotoKey = photoKey;
      job.handoverPhotoUrl = 'https://images.unsplash.com/photo-1585937421612-70a008356fbe?auto=format&fit=crop&w=600&q=80';
      job.state = 'HANDED_OVER';
      return clone(job);
    },
    async confirmDelivery(jobId, decision) {
      await delay();
      const job = jobs.find((j) => j.jobId === jobId);
      if (!job) throw new NotFoundError({ status: 404, code: 'NOT_FOUND', message: 'Job not found.' });
      if (decision.decision === 'REJECT') {
        if (!decision.reason?.trim()) throw new ValidationError({ status: 400, code: 'REASON_REQUIRED', message: 'Reason required.' });
        job.state = 'DISCARDED';
        return clone(job);
      }
      if (job.expired && !decision.reason?.trim()) {
        throw new ActionRequiredError({ status: 422, code: 'ACCEPT_REQUIRED', message: 'Reason required for Expired food.' });
      }
      const deliveredPlates = job.platesActual ?? job.plates;
      job.state = 'DELIVERED';
      job.deliveredAt = new Date().toISOString();
      job.deliveredWithinSafeTime = !job.expired;
      impactState.summaryByPeriod.TODAY.mealsServed += deliveredPlates;
      impactState.summaryByPeriod.TODAY.estimatedKg += Math.round(deliveredPlates * 0.4);
      impactState.summaryByPeriod.WEEK.mealsServed += deliveredPlates;
      impactState.summaryByPeriod.WINTER.mealsServed += deliveredPlates;
      return clone(job);
    },
    async recordSiteOutcome(jobId, req) {
      await delay();
      const job = jobs.find((j) => j.jobId === jobId);
      if (!job) throw new NotFoundError({ status: 404, code: 'NOT_FOUND', message: 'Job not found.' });
      job.siteOutcome = req.outcome;
      job.siteOutcomeReason = req.reason;
      return clone(job);
    },
    async discardJob(jobId, reason) {
      await delay();
      if (!reason.trim()) throw new ValidationError({ status: 400, code: 'REASON_REQUIRED', message: 'Reason required.' });
      const job = jobs.find((j) => j.jobId === jobId);
      if (!job) throw new NotFoundError({ status: 404, code: 'NOT_FOUND', message: 'Job not found.' });
      job.state = 'DISCARDED';
      return clone(job);
    },
    async postPositions(jobId, positions) {
      const job = jobs.find((j) => j.jobId === jobId);
      const latest = positions[positions.length - 1];
      if (job && latest) {
        job.latestPosition = { lat: latest.lat, lng: latest.lng, at: latest.at, etaMin: 9, simulated: job.simulated };
      }
    },
    async getLatestPosition(jobId) {
      const job = jobs.find((j) => j.jobId === jobId);
      return job?.latestPosition ? clone(job.latestPosition) : null;
    },
  };

  const notificationService: NotificationService = {
    async list(unreadOnly) {
      await delay(80);
      return clone(unreadOnly ? notifications.filter((n) => !n.readAt) : notifications);
    },
    async markRead(notificationId) {
      const found = notifications.find((n) => n.notificationId === notificationId);
      if (found) found.readAt = new Date().toISOString();
    },
    async markAllRead() {
      const nowIso = new Date().toISOString();
      notifications.forEach((n) => {
        if (!n.readAt) n.readAt = nowIso;
      });
    },
    async updatePrefs(prefs) {
      const user = getCurrentUser();
      user.notificationPrefs = prefs;
      return clone(prefs);
    },
  };

  const impactService: ImpactService = {
    async getPublicSummary(query) {
      await delay(100);
      return clone(impactState.summaryByPeriod[query.period]);
    },
    async getHungerGap() {
      return clone(impactState.hungerGap);
    },
    async getFunnel() {
      return clone(impactState.funnel);
    },
    async getLiveMap() {
      return clone(impactState.hotspots);
    },
    async getMealJourney() {
      return impactState.mealJourney.hidden ? null : clone(impactState.mealJourney);
    },
    async getFestiveCalendar() {
      return clone(impactState.festiveCalendar);
    },
    async getRoleImpact() {
      await delay(100);
      const active = session.getActiveRole();
      if (active?.role === 'DONOR') {
        return {
          scope: 'DONOR',
          mealsServed: 1240,
          estimatedKg: 496,
          listingsCount: listings.length,
          recentOutcomes: listings.map((l) => ({
            listingId: l.listingId,
            createdAt: l.createdAt,
            plates: l.plates,
            platesDelivered: 150,
            platesServed: 150,
            platesDiscarded: l.discardedPlates,
            verdict: l.verdict,
          })),
        };
      }
      return {
        scope: active?.role === 'ORG_ADMIN' ? 'ORG' : 'SITE',
        mealsServed: 4920,
        estimatedKg: 1968,
        perSite: sites.slice(0, 3).map((s) => ({
          siteId: s.siteId,
          siteName: s.name,
          mealServiceName: s.mealServices[0]?.name ?? 'Dinner',
          headcount: s.headcounts?.[0]?.headcount ?? Math.round(s.capacity * 0.7),
          platesReceived: s.headcounts?.[0]?.platesReceived ?? 0,
        })),
      };
    },
    async getSafetyMetrics() {
      return clone(impactState.safetyMetrics);
    },
    async hideMealJourney() {
      impactState.mealJourney.hidden = true;
    },
  };

  const adminService: AdminService = {
    async listOrgs(status) {
      return clone(status ? orgs.filter((o) => o.verificationStatus === status) : orgs);
    },
    async listDonors(status) {
      return clone(status ? donors.filter((d) => d.status === status) : donors);
    },
    async setOrgStatus(orgId, status) {
      const org = orgs.find((o) => o.orgId === orgId);
      if (!org) throw new NotFoundError({ status: 404, code: 'NOT_FOUND', message: 'Organization not found.' });
      org.verificationStatus = status;
      return clone(org);
    },
    async setDonorStatus(donorId, status, reason) {
      const donor = donors.find((d) => d.donorId === donorId);
      if (!donor) throw new NotFoundError({ status: 404, code: 'NOT_FOUND', message: 'Donor not found.' });
      donor.status = status;
      donor.statusReason = reason;
      return clone(donor);
    },
    async getAlerts() {
      return clone(audit);
    },
  };

  return {
    auth,
    listings: listingsService,
    offers: offerService,
    sites: siteService,
    jobs: jobService,
    notifications: notificationService,
    impact: impactService,
    admin: adminService,
  };
}
