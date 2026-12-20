# Screen: Account, Role switcher, settings

| | |
|---|---|
| Route | `/account` (Role switcher = sheet from the top-bar role chip) |
| Who | All signed-in roles |
| Tier | Built |
| Spec / decisions | [accounts-roles §Role switcher, Profile](../../specs/accounts-roles.md) · [notifications §settings](../../specs/notifications.md) · D25, D90, D91 |

## Purpose
Profile, language, notification settings, held roles, sign out. Volunteer Availability also here (and on Jobs home).

## Mobile layout
```
┌──────────────────────────────┐
│ Account                      │
│ ( R )  Rajesh Sharma         │  avatar initial, name, email muted
│        Donor · Sharma Caterers│
│ ── Language ──────────────── │
│ [ English | हिंदी ]          │  segmented
│ ── Notifications ─────────── │
│ Email                 [●──]  │  switch rows (see notifications)
│ Push on this phone    [──○]  │
│ ── Roles ─────────────────── │
│ Donor · Sharma Caterers   ✓  │
│ Volunteer · finish setup  ›  │
│ ── Other ─────────────────── │
│ Terms · Privacy              │
│ [ Sign out ]                 │  outlined, confirm dialog
└──────────────────────────────┘
 Role switcher sheet (from role chip):
│ Switch role                  │
│ ● Donor · Sharma Caterers    │
│ ○ Site In-charge · Shahdara 1│
│ ○ Volunteer · finish setup › │
│ + Become a Donor             │
```

## Desktop
Untitled UI settings page: left section labels, right fields (two-column settings layout). Role switcher = dropdown at the sidebar top.

## Components
List sections with headers, segmented button, switches, radio list in modal bottom sheet, outlined button, dialog, banner.

## States
| State | Shows |
|---|---|
| View / edit | As above; name/phone edit inline with Save |
| Suspended role | Top banner (error container) "Your {role} role is suspended: {Reason}" |
| Terms updated | Blocking sheet with new terms + "I agree" (existing `TermsUpdate`) |
| Switching role | Brief loader, then that role's home |
| Push states | See [notifications](notifications.md) |
| Saving / error | Inline spinner / message + Retry |

## Copy
| EN | HI note |
|---|---|
| Account · Language · Roles · Sign out | "खाता · भाषा · भूमिकाएँ · साइन आउट" |
| Switch role | "भूमिका बदलें" |
| Your {role} role is suspended: {Reason} | "आपकी {role} भूमिका रोकी गई है: {Reason}" |
