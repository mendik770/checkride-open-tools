// Video-slot data model for lesson apps. MIT licensed.
// Each lesson owns exactly one slot; filling it is a data change only.

export interface CaptionsSpec {
  placement: "lower-third";
  maxLines: 2;
  /** Fraction of player height kept clear at the bottom (controls + safe area). */
  bottomSafeArea: number;
}

export const DEFAULT_CAPTIONS: CaptionsSpec = {
  placement: "lower-third",
  maxLines: 2,
  bottomSafeArea: 0.22,
};

interface SlotBase {
  slotId: string;
  aspectRatio: "9:16";
  captions: CaptionsSpec;
}

export interface EmptySlot extends SlotBase {
  status: "empty";
  videoUrl: null;
  posterUrl: null;
  captionsUrl: null;
  durationSec: null;
  version: 0;
  updatedAt: null;
}

export interface ReadySlot extends SlotBase {
  status: "ready";
  videoUrl: string;
  posterUrl: string;
  captionsUrl: string | null;
  durationSec: number;
  version: number;
  updatedAt: string; // ISO date
}

export type VideoSlot = EmptySlot | ReadySlot;

export function emptySlot(lessonId: string): EmptySlot {
  return {
    slotId: `slot-${lessonId}`,
    status: "empty",
    videoUrl: null,
    posterUrl: null,
    captionsUrl: null,
    durationSec: null,
    version: 0,
    updatedAt: null,
    aspectRatio: "9:16",
    captions: DEFAULT_CAPTIONS,
  };
}

export function readySlot(
  lessonId: string,
  videoUrl: string,
  posterUrl: string,
  durationSec: number,
  captionsUrl: string | null = null,
  opts: { version?: number; updatedAt?: string } = {},
): ReadySlot {
  return {
    slotId: `slot-${lessonId}`,
    status: "ready",
    videoUrl,
    posterUrl,
    captionsUrl,
    durationSec,
    version: opts.version ?? 1,
    updatedAt: opts.updatedAt ?? new Date().toISOString().slice(0, 10),
    aspectRatio: "9:16",
    captions: DEFAULT_CAPTIONS,
  };
}

export function slotReady(slot: VideoSlot): slot is ReadySlot {
  return slot.status === "ready";
}

/** Returns a list of problems; empty list means the slot is valid. */
export function validateVideoSlot(slot: VideoSlot): string[] {
  const problems: string[] = [];
  if (!slot.slotId.startsWith("slot-")) problems.push("slotId must start with 'slot-'");
  if (slot.aspectRatio !== "9:16") problems.push("aspectRatio must be '9:16'");
  if (slot.status === "ready") {
    if (!slot.videoUrl.endsWith(".mp4")) problems.push("ready slot videoUrl must end with .mp4");
    if (!slot.posterUrl) problems.push("ready slot needs a posterUrl");
    if (!(slot.durationSec > 0)) problems.push("ready slot needs measured durationSec > 0");
    if (!/^\d{4}-\d{2}-\d{2}$/.test(slot.updatedAt)) problems.push("updatedAt must be an ISO date");
    if (slot.version < 1) problems.push("ready slot version must be >= 1");
  } else {
    if (slot.version !== 0) problems.push("empty slot version must be 0");
  }
  return problems;
}
