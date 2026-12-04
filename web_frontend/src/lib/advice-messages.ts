import type { TKey } from "./i18n-en";

type Vars = Record<string, string | number>;
type Fmt = { t: (key: TKey, vars?: Vars) => string; n: (v: number, digits?: number) => string; d: (iso: string) => string };

const season = (s: string, f: Fmt) => (["Aus", "Aman", "Boro"].includes(s) ? f.t(`season.${s}` as TKey) : s);
// "[5.0, 6.0, 7.5]" -> "5, 6, 7.5" in the reader's digits
const goals = (list: string, f: Fmt) =>
  list.split(",").map((g) => f.n(Number(g.trim()), 1)).join(", ");

/**
 * The advice engines (irrigation, fertilizer) write their errors and warnings in English. These patterns turn the known
 * ones into the reader's language, with numbers, dates and seasons formatted for it; anything not listed is shown as
 * sent. Same list as the mobile app (`mobile_app/lib/features/advice_messages.dart`).
 */
const PATTERNS: { re: RegExp; key: TKey; vars?: (m: RegExpExecArray, f: Fmt) => Vars }[] = [
  // ---- irrigation: warnings
  { re: /^advice assumes the crop is not flowering; from flowering keep 2-4 cm of standing water/, key: "irr.warn.notFlowering" },
  {
    re: /^forecast: assumes you irrigate about (\d+(?:\.\d+)?) mm on (\d{4}-\d{2}-\d{2}) as advised/,
    key: "irr.warn.forecastAssumed",
    vars: (m, f) => ({ mm: f.n(Number(m[1]), 0), date: f.d(m[2]) }),
  },
  { re: /^no sowing_date: the Kc stage clock starts from transplanting_date/, key: "irr.warn.noSowing" },
  { re: /^variety has no plant height/, key: "irr.warn.noHeight" },
  {
    re: /^no stored water state: assumed the field was at the target level \(\+?(-?\d+) mm\)/,
    key: "irr.warn.noState",
    vars: (m, f) => ({ mm: f.n(Number(m[1]), 0) }),
  },
  { re: /^land has no elevation_m/, key: "irr.warn.noElevation" },
  { re: /^the crop is past its maturity duration/, key: "irr.warn.pastMaturity" },
  {
    re: /^already logged (\d+) mm of irrigation on (\d{4}-\d{2}-\d{2}); about (\d+) mm more is needed/,
    key: "irr.warn.loggedMore",
    vars: (m, f) => ({ done: f.n(Number(m[1]), 0), date: f.d(m[2]), more: f.n(Number(m[3]), 0) }),
  },
  {
    re: /^already logged (\d+) mm of irrigation on (\d{4}-\d{2}-\d{2}); no more is needed today/,
    key: "irr.warn.loggedEnough",
    vars: (m, f) => ({ done: f.n(Number(m[1]), 0), date: f.d(m[2]) }),
  },
  { re: /^yesterday's tube reading is above the irrigation level/, key: "irr.warn.waitForPipe" },
  {
    re: /^last weeks before harvest: stop irrigating from (\d{4}-\d{2}-\d{2}) \(expected harvest (\d{4}-\d{2}-\d{2})\)/,
    key: "irr.warn.harvestStop",
    vars: (m, f) => ({ from: f.d(m[1]), harvest: f.d(m[2]) }),
  },
  // ---- irrigation: errors
  {
    re: /^water state unknown: the field reached the AWD trigger on (\d{4}-\d{2}-\d{2})/,
    key: "irr.err.unknown",
    vars: (m, f) => ({ date: f.d(m[1]) }),
  },
  {
    re: /^the computed irrigation \((\d+) mm\) is more than one irrigation can be \(about (\d+) mm\)/,
    key: "irr.err.tooMuch",
    vars: (m, f) => ({ mm: f.n(Number(m[1]), 0), max: f.n(Number(m[2]), 0) }),
  },
  { re: /^no transplanting date/, key: "irr.err.noTransplanting" },
  {
    re: /^the crop is still in the seedbed \(transplanting on (\d{4}-\d{2}-\d{2})\)/,
    key: "irr.err.seedbed",
    vars: (m, f) => ({ date: f.d(m[1]) }),
  },
  { re: /^the crop cycle has not started yet/, key: "irr.err.notStarted" },
  { re: /^no active crop cycle/, key: "irr.err.noCycle" },
  { re: /^the crop cycle has no variety/, key: "irr.err.noVariety" },
  { re: /^land has no soil_type/, key: "irr.err.noSoil" },
  { re: /^land has no bund_height_mm/, key: "irr.err.noBund" },
  { re: /^no sourced .*percolation/, key: "irr.err.noPerc" },
  { re: /^last water state is more than \d+ days old/, key: "irr.err.tooOld" },
  {
    re: /^weather missing for (\d+) day\(s\), e\.g\. (\d{4}-\d{2}-\d{2})/,
    key: "irr.err.weatherMissing",
    vars: (m, f) => ({ n: f.n(Number(m[1]), 0), date: f.d(m[2]) }),
  },
  // ---- fertilizer: warnings
  { re: /^Appendix 9 organic-manure adjustment not applied/, key: "fert.warn.organicNotApplied" },
  { re: /^(\w+): no soil-test value given, no dose computed/, key: "fert.warn.noSoilValue", vars: (m) => ({ nut: m[1] }) },
  { re: /^(\w+): no dose row for /, key: "fert.warn.noDoseRow", vars: (m) => ({ nut: m[1] }) },
  // ---- fertilizer: errors
  {
    re: /^FRG Ch\.8 prints no (\w+) pattern for AEZ (\d+) at yield goal ([\d.]+)/,
    key: "fert.err.noPatternGoal",
    vars: (m, f) => ({ season: season(m[1], f), aez: f.n(Number(m[2]), 0), goal: f.n(Number(m[3]), 1) }),
  },
  {
    re: /^FRG Ch\.8 prints no (\w+) pattern for AEZ (\d+)/,
    key: "fert.err.noPattern",
    vars: (m, f) => ({ season: season(m[1], f), aez: f.n(Number(m[2]), 0) }),
  },
  { re: /^land has no AEZ/, key: "fert.err.noAez" },
  {
    re: /^yield_goal_t_ha required for (\w+); available: \[([^\]]*)\]/,
    key: "fert.err.needGoal",
    vars: (m, f) => ({ season: season(m[1], f), goals: goals(m[2], f) }),
  },
  {
    re: /^no (\w+) table for yield goal ([\d.]+); available: \[([^\]]*)\]/,
    key: "fert.err.noGoal",
    vars: (m, f) => ({ season: season(m[1], f), goal: f.n(Number(m[2]), 1), goals: goals(m[3], f) }),
  },
];

export function adviceMessage(msg: string, f: Fmt): string {
  for (const p of PATTERNS) {
    const m = p.re.exec(msg);
    if (m) return f.t(p.key, p.vars ? p.vars(m, f) : undefined);
  }
  return msg;
}
