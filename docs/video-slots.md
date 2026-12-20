# Video-slot data model

A lesson app can ship before every lesson video exists if each lesson owns
exactly one **video slot** and filling it later is a data change only.

## Model

| Field | Ready slot | Empty slot |
|---|---|---|
| `slotId` | `slot-l3` (stable forever) | same |
| `status` | `'ready'` | `'empty'` |
| `videoUrl` | `/videos/lesson3-stability.mp4` | `null` |
| `posterUrl` | `/videos/lesson3-stability.jpg` | `null` (cover art) |
| `captionsUrl` | `/videos/lesson3-stability.en.vtt` or `null` | `null` |
| `durationSec` | measured seconds | `null` |
| `version` | `1` first fill, bump on replace | `0` |
| `updatedAt` | ISO date registered | `null` |
| `aspectRatio` | `'9:16'` | `'9:16'` |

TypeScript types and a `validateVideoSlot` function live in
`src/videoSlots.ts`. A ready slot cannot exist without a poster, a measured
duration, and an ISO `updatedAt`.

## Semantics that matter

- **Empty is completable.** While a slot is empty, the lesson opens from a
  chapter cover (key points + diagram), then check question, practice set,
  and summary. Students are never blocked by a missing video.
- **Drop-in is data only.** Add the MP4 (H.264, 9:16, faststart), poster,
  and optional WebVTT captions; flip the slot to `ready`. No component
  changes, no progress reset, XP/streak carry over.
- **Credit carries over.** Questions answered while the slot was empty still
  count after the video arrives. A completed lesson stays completed.
- **Captions area is reserved** in the player chrome from day one: lower
  third, max 2 lines, above transport controls, never over the title.
