# Screen: Sign-in

| | |
|---|---|
| Route | `/sign-in` |
| Who | All roles (Rajesh, Sunita, Arjun, Farah, admins) |
| Tier | Built |
| Spec / decisions | [accounts-roles §Sign-in](../../specs/accounts-roles.md) · D91, D95, D57, D112 |

## Purpose
Passwordless email + 6-digit code. Fast, calm, winter header.

## Mobile layout
```
┌──────────────────────────────┐
│ ←            [हिं/EN]   [❄]  │
│ ·  ˙  ( logo )  ˙   ·   ˙    │  winter header ≈ 35 %
│     Welcome to AnnaSetu      │  headline white
│ ░░░░░░░ mist ░░░░░░░░░░░░░░░ │
├──────────────────────────────┤
│ ┌──────────────────────────┐ │  form card (plain surface,
│ │ Email                    │ │   elevation 1, overlaps
│ │ [ rajesh@example.com   ] │ │   header by 24 px)
│ │                          │ │
│ │ [      Send code       ] │ │  filled, full width
│ └──────────────────────────┘ │
│  See the impact dashboard →  │  text button
└──────────────────────────────┘
   Code step (same card):
│ Code sent to r***@example.com│
│ [ ][ ][ ][ ][ ][ ]           │  6 boxes, numeric keypad, autofill
│ Resend in 0:24 · Change email│
│ [        Sign in           ] │
```

## Desktop
Untitled UI split layout: left 50 % winter panel (snow, logo, tagline), right form centred (max 400).

## Components
Winter layer, outlined text field, OTP input (6 boxes, paste-friendly, `autocomplete="one-time-code"`), filled button, text button, inline error.

## States
| State | Shows |
|---|---|
| Email entry | Email field, "Send code", link to dashboard |
| Sending | Button shows progress spinner, disabled |
| Code entry | 6 boxes, "Resend" after 30 s countdown, "Change email" |
| Wrong / expired code | Boxes outlined `error` + text "That code didn't work. Try again or resend." |
| Too many tries | Banner "Too many tries. Wait a few minutes, then try again." |
| Signed in | Cross-fade to last role's home or Welcome |
| Offline | Banner "You're offline"; Send disabled |

## Copy
| EN | HI note |
|---|---|
| Welcome to AnnaSetu | "अन्नसेतु में आपका स्वागत है" |
| Send code · Sign in | "कोड भेजें" · "साइन इन करें" |
| Code sent to {email} | "{email} पर कोड भेजा गया" |
| Resend in {s} · Change email | "{s} में फिर भेजें" · "ईमेल बदलें" |
