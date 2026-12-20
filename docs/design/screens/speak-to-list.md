# Screen: Speak-to-List (capture + Follow-up Questions)

| | |
|---|---|
| Route | `/list` → creates Draft → `/list/:listingId` while capturing |
| Who | Donor (Rajesh, busy kitchen, one hand) |
| Tier | Built (browser speech + Gemini for demo, D111) |
| Spec / decisions | [speak-to-list §Capture, Follow-up](../../specs/speak-to-list.md) · D26, D28, D32, D66, D99, D100, D111 |

## Purpose
List food by voice in under a minute. Every voice state is visible (D66).

## Mobile layout
```
┌──────────────────────────────┐
│ ✕  List food                 │  full focus: no bottom nav
│ Photos (1 needed)            │
│ ┌─────┐┌─────┐┌─────┐        │  photo slots, first = camera
│ │ 📷+ ││     ││     │        │
│ └─────┘└─────┘└─────┘        │
│                              │
│ Tell us what's left          │  title-lg, centred
│ "300 plate bacha hai, dal    │  live words as heard (body-lg)
│  makhani, jeera rice…"       │
│                              │
│          ╭───────╮           │
│          │  🎙   │           │  mic FAB 96 px, level ring
│          ╰───────╯           │
│            0:12 / 2:00       │
│      ● Listening   [ Stop ]  │
│                              │
│ Type instead · Fill in myself│  text buttons
└──────────────────────────────┘
 Processing: step indicator
   ✓ Heard you → ● Filling the form → ○ Review
 Follow-up panel (bottom sheet, half height):
│ Round 1 of 5                 │
│ 🔊 "Khana kab bana tha?"     │  question text + play/replay/mute
│      ╭─────╮                 │
│      │ 🎙  │  or [Type answer]│
│      ╰─────╯                 │
│ Skip questions               │
```

## Desktop
Two columns: left capture (mic, photos), right live transcript + step indicator. Same states.

## Components
Photo slots, mic FAB with level ring (only idle animation allowed on task screens besides map pulse), timer, step indicator (3 steps), bottom sheet, text field, text buttons.

## States
| State | Shows |
|---|---|
| Idle | Photo slots (1 required), big mic, "Type instead", "Fill in myself" |
| Mic denied | Card how to allow mic + typing box open |
| No Web Speech (e.g. Firefox) | Typing box shown first; mic hidden; note "Voice works in Chrome" |
| Recording | Timer to 2:00, level ring, words as heard, Stop; auto-stop at 2:00 |
| Uploading (voice-upload flag on) | Progress + Cancel |
| Upload failed | "Couldn't upload" + Retry (recording kept) |
| Transcribing / Filling form | Step indicator; transcript visible |
| Error (AI) | Reason + "Try again" / "Type instead" / "Fill in myself" |
| Daily limit (D110) | "You've reached today's voice limit. Type or fill in yourself." |
| Follow-up: Asking | Question, play/replay/mute, "Round n of 5", mic + type, Skip |
| Follow-up: Playing | Audio progress bar under the question |
| Follow-up: Autoplay blocked | Big play button |
| Answer processing | Same steps as capture |

## Copy
| EN | HI note |
|---|---|
| Tell us what's left | "बताइए क्या बचा है" |
| Listening · Stop | "सुन रहे हैं · रोकें" |
| Type instead · Fill in myself | "लिखकर बताएँ · खुद भरें" |
| Heard you · Filling the form · Review | "सुन लिया · फ़ॉर्म भर रहे हैं · जाँचें" |
| Round {n} of 5 · Skip questions | "5 में से {n} सवाल · सवाल छोड़ें" |
