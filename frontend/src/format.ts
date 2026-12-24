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
