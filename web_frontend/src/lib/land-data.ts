import * as api from "./endpoints";
import type { CropCycle, Land, VarietyRow } from "./types";

export interface LandWithCrop {
  land: Land;
  active: CropCycle | null;
}

/** Lands plus the active crop of each (one extra request per land; farmers have a handful). */
export async function loadLandsWithCrops(): Promise<LandWithCrop[]> {
  const lands = await api.listLands();
  const cycles = await Promise.all(lands.map((l) => api.listCycles(l.id).catch(() => [] as CropCycle[])));
  return lands.map((land, i) => ({ land, active: cycles[i].find((c) => c.status === "active") ?? null }));
}

export function varietyLabel(v: Pick<VarietyRow, "variety_name" | "variety_name_bn"> | undefined, lang: "bn" | "en"): string {
  if (!v) return "—";
  return lang === "bn" && v.variety_name_bn ? v.variety_name_bn : v.variety_name;
}
