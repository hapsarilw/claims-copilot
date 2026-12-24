import type { Field, Page } from "./api/client";

export const PAGE_TITLES: Record<Page, string> = {
  receipt: "Receipt",
  invoice: "Invoice",
  summary: "Medical summary",
};

// The space is a non-breaking one, so "Rp" and the number stay on one line.
export const rupiah = (amount: number) => `Rp\u00a0${amount.toLocaleString("en-US")}`;

export const day = (isoDate: string) =>
  // Noon keeps the date the same in every time zone.
  new Date(`${isoDate}T12:00:00`).toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric" });

export const moment = (isoTime: string) =>
  new Date(isoTime).toLocaleString("en-GB", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });

export function fieldValue({ kind, value }: Field): string {
  if (value === null) return "Could not be read";
  if (kind === "date") return day(value);
  if (kind === "money" && /^\d+$/.test(value)) return rupiah(Number(value));
  return value;
}

export const weekday = (iso: string) =>
  new Date(iso.length === 10 ? `${iso}T12:00:00` : iso).toLocaleDateString("en-GB", { weekday: "short", day: "numeric", month: "short" });

/** How long ago, in the largest unit that fits: 25 min, 6 h or 3 days. */
export function waited(isoTime: string): string {
  const minutes = Math.max(0, Math.round((Date.now() - new Date(isoTime).getTime()) / 60_000));
  if (minutes < 60) return `${minutes} min`;
  if (minutes < 48 * 60) return `${Math.floor(minutes / 60)} h`;
  return `${Math.floor(minutes / 1440)} days`;
}
