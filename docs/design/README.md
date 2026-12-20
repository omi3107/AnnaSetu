# Design docs

UI/UX redesign for AnnaSetu, phone-first (390×844), desktop second. Main doc: [design.md](design.md) (principles, Zomato-style patterns, tokens, kits, components, charts, winter effect, Hindi/English, accessibility). Decision D112 · ADR [0006](../adr/0006-carbon-for-mobile-charts.md).

## Screens in demo-video order

| # | Screen | Role | Tier | Winter effect |
|---|---|---|---|---|
| 1 | [Splash](screens/splash.md) | All | Built (new) | Yes |
| 2 | [Landing](screens/landing.md) | Public | Built (new) | Yes (hero only) |
| 3 | [Sign-in](screens/sign-in.md) | All | Built | Yes (header only) |
| 4 | [Donor home](screens/donor-home.md) | Donor | Built (new) | No |
| 5 | [Speak-to-List](screens/speak-to-list.md) | Donor | Built | No |
| 6 | [Draft review](screens/draft-review.md) | Donor | Built | No |
| 7 | [FSSAI Label](screens/fssai-label.md) | Donor (+ read by others) | Built | No |
| 8 | [Listing detail](screens/listing-detail.md) (matching, escalation, tracking) | Donor | Built | No |
| 9 | [Offer inbox & detail](screens/offer-inbox.md) | Site In-charge | Built | No |
| 10 | [Volunteer Jobs](screens/volunteer-jobs.md) | Volunteer | Built | No |
| 11 | [Job screen](screens/job-screen.md) | Volunteer | Built | No |
| 12 | [Site deliveries](screens/site-delivery.md) | Site In-charge | Built | No |
| 13 | [Impact dashboard](screens/impact-dashboard.md) | Public | Built | Optional header frost (off) |
| 14 | [Org overview + Jobs map](screens/org-overview.md) | Org Admin (desktop shot) | Built (minimal) | No |

## Other screens (not in the video)

| Screen | Role | Tier |
|---|---|---|
| [Welcome (no role yet)](screens/welcome.md) | New account | Built |
| [Donor sign-up](screens/donor-sign-up.md) | Donor | Built |
| [Role setup / Volunteer setup](screens/role-setup.md) | Volunteer, invited roles | Built (training Stubbed) |
| [Site home](screens/site-home.md) | Site In-charge | Built |
| [Site settings](screens/site-settings.md) | Site In-charge, Org Admin | Built |
| [My impact](screens/my-impact.md) | All signed-in roles | Built |
| [Notifications](screens/notifications.md) | All signed-in roles | Built |
| [Account + Role switcher](screens/account.md) | All signed-in roles | Built |
| [Platform Admin](screens/platform-admin.md) | Platform Admin | Stubbed |

## Shared components

| Doc | Used on |
|---|---|
| [Verdict card, Decision sheet, Spoilage Clock](screens/safety-components.md) | Draft review, Listing detail, Offer detail, Job screen, Site deliveries |

Full beat-by-beat video order (incl. repeat visits to Listing detail): [design.md §10](design.md#10-demo-video-screen-order).
