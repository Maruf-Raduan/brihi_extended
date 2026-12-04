import { ApiError } from "./api";

/** Today's date as YYYY-MM-DD in the *local* timezone (toISOString would give the UTC date, wrong around midnight in Bangladesh). */
export function todayISO(offsetDays = 0): string {
  const d = new Date();
  d.setDate(d.getDate() + offsetDays);
  const y = d.getFullYear();
  const m = String(d.getMonth() + 1).padStart(2, "0");
  const day = String(d.getDate()).padStart(2, "0");
  return `${y}-${m}-${day}`;
}

/** Parse a number input; empty -> null, junk -> NaN. Accepts Bangla digits typed on a Bangla keyboard. */
export function parseNum(v: string): number | null {
  const s = v
    .trim()
    .replace(/[০-৯]/g, (c) => String("০১২৩৪৫৬৭৮৯".indexOf(c)))
    .replace(/−/g, "-")
    .replace(",", ".");
  if (s === "") return null;
  return Number(s);
}

export const SQM_PER_DECIMAL = 40.46856;
/** litres in `mm` millimetres of water over `decimal` decimal of land (1 mm over 1 m² = 1 litre). */
export function litres(mm: number, decimal: number): number {
  return mm * decimal * SQM_PER_DECIMAL;
}

export function errorText(e: unknown, networkMessage: string, fallback: string): string {
  if (e instanceof ApiError) return e.isNetwork ? networkMessage : e.message;
  if (e instanceof Error) return e.message;
  return fallback;
}

export function num(v: unknown): number | null {
  if (v === null || v === undefined || v === "") return null;
  const n = Number(v);
  return Number.isFinite(n) ? n : null;
}
