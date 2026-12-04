"use client";

import { useState, type FormEvent } from "react";
import { AlertTriangle, FlaskConical, Loader2, Trash2 } from "lucide-react";
import { toast } from "sonner";

import { Field } from "@/components/app/field";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Switch } from "@/components/ui/switch";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import * as api from "@/lib/endpoints";
import { errorText, num, parseNum, todayISO } from "@/lib/helpers";
import { patternLabel } from "@/lib/crop-names";
import { useI18n } from "@/lib/i18n";
import { adviceMessage } from "@/lib/advice-messages";
import { useResource } from "@/lib/use-resource";
import type { CropCycle, FertilizerAdvice, FertilizerLog, Land, NutrientDose, Season, SoilTestInput } from "@/lib/types";

// Yield goals that FRG-2024 prints; only suggestions for the input (the API validates and lists the valid ones).
const GOAL_SUGGESTIONS = ["2.5", "3.0", "4.0", "5.0", "6.0", "7.5"];
// Suggestions for the material name (free text). Chemical names match the engine's conversion table; organic names are
// the manures listed in FRG-2024 Appendix 4 (p.213). Same lists as the mobile app.
const CHEMICAL_MATERIALS = ["Urea", "TSP or DAP", "Potassium chloride (MoP)", "Gypsum", "Zinc sulphate monohydrate", "Diammonium phosphate (DAP)", "Triple super phosphate (TSP)"];
// FRG-2024 Appendix 6 (p.214): kg of N, P, K that one tonne of each manure supplies to the crop (after mineralization).
// Used to pre-fill N, P, K for an organic log; the backend applies the same table when they are left empty.
const ORGANIC_SUPPLY: Record<string, [number, number, number | null]> = {
  "Cowdung (decomposed)": [5.0, 1.5, 2.3],
  "Farmyard manure": [3.0, 0.7, 2.5],
  "Poultry manure (decomposed)": [6.0, 3.5, 4.8],
  "Compost (rural)": [2.5, 1.0, 3.0],
  "Mustard oilcake": [25.5, 4.0, 5.0],
  "Linseed oilcake": [28.0, 3.0, 5.0],
  "Sesame oilcake": [31.5, 4.5, 5.0],
  "Groundnut oilcake": [36.0, 3.5, 5.5],
  "Bone meal": [19.5, 52.0, null],
  "Dried blood": [59.5, 2.5, 3.0],
  "Dhaincha (Sesbania)": [2.5, 0.3, 2.0],
  "Mungbean residues": [4.5, 0.5, 4.5],
  "Rice straw": [2.0, 0.5, 6.5],
  "Wheat straw": [3.0, 0.5, 5.5],
};
const ORGANIC_MATERIALS = Object.keys(ORGANIC_SUPPLY);

/** N, P, K (kg) the given amount of a listed manure supplies, as text for the inputs; null if the manure is not listed. */
function organicFill(name: string, amount: string): Record<string, string> | null {
  const key = Object.keys(ORGANIC_SUPPLY).find((k) => k.toLowerCase() === name.trim().toLowerCase());
  const amt = parseNum(amount);
  if (!key || amt === null || Number.isNaN(amt) || amt <= 0) return null;
  const fmt = (v: number | null) => (v === null ? "" : String(Math.round((v * amt) / 1000 * 1000) / 1000));
  const [n, p, k] = ORGANIC_SUPPLY[key];
  return { N: fmt(n), P: fmt(p), K: fmt(k) };
}
const SOIL_FIELDS = ["N", "P", "K", "S", "Zn"] as const;

export function FertilizerTab({ land, active }: { land: Land; active: CropCycle | null }) {
  const logs = useResource(() => api.listFertilizerLogs(land.id), `flogs:${land.id}`);
  const [advice, setAdvice] = useState<FertilizerAdvice | null>(null);

  return (
    <div className="grid gap-6">
      <AdviceForm land={land} active={active} advice={advice} setAdvice={setAdvice} />
      <LogForm land={land} onSaved={() => { void logs.reload(); setAdvice(null); }} />
      <LogHistory landId={land.id} logs={logs.data ?? []} loading={logs.loading && !logs.data} reload={logs.reload} />
    </div>
  );
}

function AdviceForm({ land, active, advice, setAdvice }: { land: Land; active: CropCycle | null; advice: FertilizerAdvice | null; setAdvice: (a: FertilizerAdvice | null) => void }) {
  const { t, n, d } = useI18n();
  const [season, setSeason] = useState<Season>(active?.season ?? "Boro");
  const [goal, setGoal] = useState(active?.yield_goal_t_ha != null ? String(active.yield_goal_t_ha) : "");
  const [amanType, setAmanType] = useState<"T.Aman" | "B.Aman">("T.Aman");
  const [useSoil, setUseSoil] = useState(false);
  const [soil, setSoil] = useState<Record<string, string>>({});
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function run(e: FormEvent) {
    e.preventDefault();
    setError(null);
    const g = parseNum(goal);
    const goalVal = g === null || Number.isNaN(g) ? null : g;
    let soilTest: SoilTestInput | null = null;
    if (useSoil) {
      soilTest = {};
      for (const k of SOIL_FIELDS) {
        const v = parseNum(soil[k] ?? "");
        if (v !== null && !Number.isNaN(v)) soilTest[k] = v;
      }
      if (Object.keys(soilTest).length === 0) soilTest = null;
      else if (goalVal === null) {
        setError(t("fert.needGoal"));
        return;
      }
    }
    setBusy(true);
    try {
      setAdvice(await api.fertilizerAdvice(land.id, { season, yield_goal_t_ha: goalVal, soil_test: soilTest, aman_type: amanType }));
    } catch (err) {
      setAdvice(null);
      setError(errorText(err, t("common.networkError"), t("common.somethingWrong")));
    } finally {
      setBusy(false);
    }
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-lg">{t("fert.title")}</CardTitle>
        <CardDescription>{t("fert.sub")}</CardDescription>
      </CardHeader>
      <CardContent className="grid gap-5">
        <form onSubmit={run} className="grid gap-4 sm:grid-cols-2" noValidate>
          <Field id="fe-season" label={t("common.season")}>
            <Select value={season} onValueChange={(v) => setSeason(v as Season)}>
              <SelectTrigger id="fe-season">
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                {(["Aus", "Aman", "Boro"] as const).map((s) => (
                  <SelectItem key={s} value={s}>
                    {t(`season.${s}`)}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </Field>
          <Field id="fe-goal" label={t("fert.yieldGoal")} optional optionalLabel={t("common.optional")}>
            <Input id="fe-goal" inputMode="decimal" list="fe-goal-list" value={goal} onChange={(e) => setGoal(e.target.value)} placeholder={t("fert.yieldGoal.any")} />
            <datalist id="fe-goal-list">
              {GOAL_SUGGESTIONS.map((g) => (
                <option key={g} value={g} />
              ))}
            </datalist>
          </Field>
          {season === "Aman" && useSoil ? (
            <Field id="fe-aman" label={t("fert.amanType")}>
              <Select value={amanType} onValueChange={(v) => setAmanType(v as typeof amanType)}>
                <SelectTrigger id="fe-aman">
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="T.Aman">T. Aman</SelectItem>
                  <SelectItem value="B.Aman">B. Aman</SelectItem>
                </SelectContent>
              </Select>
            </Field>
          ) : null}

          <div className="rounded-xl border bg-muted/40 p-3 sm:col-span-2">
            <div className="flex items-start justify-between gap-4">
              <div>
                <label htmlFor="fe-soil" className="text-sm font-bold">
                  {t("fert.haveSoilTest")}
                </label>
                <p className="text-xs text-muted-foreground">{t("fert.soilTestHint")}</p>
              </div>
              <Switch id="fe-soil" checked={useSoil} onCheckedChange={setUseSoil} />
            </div>
            {useSoil ? (
              <div className="mt-4 grid gap-4 sm:grid-cols-3">
                {SOIL_FIELDS.map((k) => (
                  <Field key={k} id={`fe-s-${k}`} label={t(`fert.soil.${k}`)}>
                    <Input id={`fe-s-${k}`} inputMode="decimal" value={soil[k] ?? ""} onChange={(e) => setSoil((s) => ({ ...s, [k]: e.target.value }))} />
                  </Field>
                ))}
              </div>
            ) : null}
          </div>

          <div className="sm:col-span-2">
            <Button type="submit" size="lg" disabled={busy} className="w-full sm:w-auto">
              {busy ? <Loader2 className="animate-spin" /> : <FlaskConical />} {t("fert.get")}
            </Button>
          </div>
        </form>

        {error ? (
          <Alert variant="destructive">
            <AlertTriangle />
            <AlertDescription>{adviceMessage(error, { t, n, d })}</AlertDescription>
          </Alert>
        ) : null}
        {advice ? <AdviceResult advice={advice} /> : null}
      </CardContent>
    </Card>
  );
}

function range(a: number | null, b: number | null, n: (v: number | null, d?: number) => string, digits = 1) {
  if (a === null && b === null) return "—";
  if (a === null || b === null || a === b) return n(b ?? a, digits);
  return `${n(a, digits)}–${n(b, digits)}`;
}

function AdviceResult({ advice }: { advice: FertilizerAdvice }) {
  const { t, n, d, lang } = useI18n();
  const applied = Object.entries(advice.applied_so_far_kg_ha ?? {}).filter(([, v]) => Number(v) > 0);

  return (
    <div className="grid gap-5" aria-live="polite">
      <div className="flex flex-wrap items-center gap-2">
        <Badge variant={advice.method === "soil_test" ? "success" : "lime"}>{t(`fert.method.${advice.method}`)}</Badge>
        <Badge variant="outline">{t(`season.${advice.season}`)}</Badge>
        {advice.aez_no !== null ? <Badge variant="secondary">{t("lands.aez", { no: n(advice.aez_no, 0) })}</Badge> : null}
      </div>

      {applied.length > 0 ? (
        <Alert variant="info">
          <AlertTitle>{t("fert.applied")}</AlertTitle>
          <AlertDescription>
            <p className="flex flex-wrap gap-2">
              {applied.map(([k, v]) => (
                <Badge key={k} variant="lime">
                  {k}: {n(v, 1)} {t("unit.kgHa")}
                </Badge>
              ))}
            </p>
            <p className="mt-2 text-xs">{t("fert.appliedNote")}</p>
          </AlertDescription>
        </Alert>
      ) : null}

      {advice.options.map((opt, i) => (
        <section key={`${opt.table_id}-${i}`} className="overflow-hidden rounded-2xl border bg-card">
          <header className="flex flex-wrap items-center justify-between gap-2 border-b bg-accent/60 px-4 py-3">
            <h3 className="font-extrabold">
              {advice.options.length > 1 ? `${t("fert.option", { n: n(i + 1, 0) })} · ` : ""}
              {opt.yield_goal_t_ha !== null ? `${n(opt.yield_goal_t_ha, 1)} ${t("unit.tHa")}` : ""}
            </h3>
            <span className="text-xs text-muted-foreground">
              {opt.pages.length > 0 ? t("fert.pageRef", { page: opt.pages.map((p) => n(p, 0)).join(", ") }) : ""}
            </span>
          </header>
          {opt.patterns && opt.patterns.length > 0 ? (
            <div className="border-b px-4 py-2 text-sm">
              <span className="font-semibold">{t("fert.patterns")}:</span>{" "}
              {opt.patterns.map((p) => patternLabel(p, lang)).join(" / ")}
              {opt.patterns.length > 1 ? <p className="text-xs text-muted-foreground">{t("fert.patternsSame")}</p> : null}
            </div>
          ) : null}
          <div className="overflow-x-auto p-2">
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>{t("fert.nutrient")}</TableHead>
                  {advice.method === "soil_test" ? <TableHead>{t("fert.class")}</TableHead> : null}
                  <TableHead>
                    {t("fert.perHa")} ({t("unit.kgHa")})
                  </TableHead>
                  <TableHead>{t("fert.product")}</TableHead>
                  <TableHead>
                    {t("fert.forLand")} ({t("unit.kg")})
                  </TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {opt.doses.map((dose) => (
                  <DoseRow key={dose.nutrient} dose={dose} showClass={advice.method === "soil_test"} />
                ))}
              </TableBody>
            </Table>
          </div>
          {opt.organic_t_ha_as_printed ? (
            <p className="border-t px-4 py-2 text-xs text-muted-foreground">
              {t("fert.organic")}: {t("fert.tonnes", { n: opt.organic_t_ha_as_printed })}
            </p>
          ) : null}
          {opt.warnings.length > 0 ? (
            <ul className="list-disc space-y-0.5 border-t px-8 py-2 text-xs text-muted-foreground">
              {Array.from(new Set(opt.warnings)).map((w) => (
                <li key={w}>{adviceMessage(w, { t, n, d })}</li>
              ))}
            </ul>
          ) : null}
        </section>
      ))}
      <p className="text-xs text-muted-foreground">
        {advice.source} · {t("common.engine")} {advice.engine_version}
      </p>
    </div>
  );
}

function DoseRow({ dose, showClass }: { dose: NutrientDose; showClass: boolean }) {
  const { t, n, tx } = useI18n();
  const none = dose.min_kg_ha === null && dose.max_kg_ha === null;
  return (
    <TableRow>
      <TableCell className="font-bold whitespace-nowrap">{tx(`fert.nutrientName.${dose.nutrient}`, dose.nutrient)}</TableCell>
      {showClass ? (
        <TableCell>{dose.soil_class ? <Badge variant={none ? "secondary" : "warning"}>{tx(`fert.class.${dose.soil_class}`, dose.soil_class)}</Badge> : "—"}</TableCell>
      ) : null}
      <TableCell className="whitespace-nowrap">
        {none ? <span className="text-xs text-muted-foreground">{t("fert.noResponse")}</span> : range(dose.min_kg_ha, dose.max_kg_ha, n, 1)}
      </TableCell>
      <TableCell className="whitespace-nowrap">
        {dose.product ? (
          <>
            <span className="text-xs text-muted-foreground">{tx(`fert.product.${dose.product}`, dose.product)}: </span>
            <b>{range(dose.product_min_kg_ha, dose.product_max_kg_ha, n, 0)}</b> <span className="text-xs text-muted-foreground">{t("unit.kgHa")}</span>
          </>
        ) : (
          "—"
        )}
      </TableCell>
      <TableCell className="whitespace-nowrap">
        {dose.product && dose.for_land_product_kg_max != null ? (
          <>
            <b>{range(num(dose.for_land_product_kg_min), num(dose.for_land_product_kg_max), n, 2)}</b> <span className="text-xs text-muted-foreground">{t("unit.kg")}</span>
          </>
        ) : dose.for_land_nutrient_kg_max != null ? (
          <>
            <b>{range(num(dose.for_land_nutrient_kg_min), num(dose.for_land_nutrient_kg_max), n, 2)}</b> <span className="text-xs text-muted-foreground">{t("unit.kg")}</span>
          </>
        ) : (
          "—"
        )}
        <StillNeeded dose={dose} />
      </TableCell>
    </TableRow>
  );
}

/** What is left of the season dose after the logged applications (shown only once something was applied). */
function StillNeeded({ dose }: { dose: NutrientDose }) {
  const { t, n } = useI18n();
  if (!dose.applied_kg_ha) return null;
  if (dose.enough_applied) return <p className="mt-1 text-xs font-semibold text-destructive">{t("fert.enough")}</p>;
  if (dose.for_land_still_needed_product_kg_max == null) return null;
  return (
    <p className="mt-1 text-xs">
      {t("fert.stillNeeded")}:{" "}
      <b className="text-primary">
        {range(num(dose.for_land_still_needed_product_kg_min), num(dose.for_land_still_needed_product_kg_max), n, 2)}
      </b>{" "}
      {t("unit.kg")}
    </p>
  );
}

function LogForm({ land, onSaved }: { land: Land; onSaved: () => void }) {
  const { t } = useI18n();
  const [date, setDate] = useState(todayISO());
  const [kind, setKind] = useState<"chemical" | "organic">("chemical");
  const [name, setName] = useState("");
  const [amount, setAmount] = useState("");
  const [purpose, setPurpose] = useState("");
  const [nut, setNut] = useState<Record<string, string>>({});
  const [nutEdited, setNutEdited] = useState(false); // the farmer typed N/P/K: stop pre-filling
  const auto = kind === "organic" && !nutEdited ? organicFill(name, amount) : null;
  const shownNut: Record<string, string> = auto ? { ...nut, ...auto } : nut;
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function submit(e: FormEvent) {
    e.preventDefault();
    const amt = parseNum(amount);
    if (amt === null || Number.isNaN(amt) || amt <= 0) return;
    const nv = (k: string) => {
      const v = parseNum(shownNut[k] ?? "");
      return v === null || Number.isNaN(v) ? null : v;
    };
    setBusy(true);
    setError(null);
    try {
      const saved = await api.addFertilizerLog(land.id, {
        applied_on: date,
        material_kind: kind,
        material_name: name.trim(),
        amount_kg: amt,
        purpose: purpose || null,
        n_kg: nv("N"),
        p_kg: nv("P"),
        k_kg: nv("K"),
        s_kg: nv("S"),
        zn_kg: nv("Zn"),
      });
      toast.success(t("fert.log.saved"), saved.nutrient_basis ? { description: saved.nutrient_basis } : undefined);
      setName("");
      setAmount("");
      setNut({});
      setNutEdited(false);
      onSaved();
    } catch (err) {
      setError(errorText(err, t("common.networkError"), t("common.somethingWrong")));
    } finally {
      setBusy(false);
    }
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle>{t("fert.log.title")}</CardTitle>
        <CardDescription>{t("fert.log.nutrientsHint")}</CardDescription>
      </CardHeader>
      <CardContent>
        <form onSubmit={submit} className="grid gap-4 sm:grid-cols-2" noValidate>
          <Field id="fl-date" label={t("common.date")}>
            <Input id="fl-date" type="date" value={date} onChange={(e) => setDate(e.target.value)} required />
          </Field>
          <Field id="fl-kind" label={t("fert.log.kind")}>
            <Select value={kind} onValueChange={(v) => setKind(v as typeof kind)}>
              <SelectTrigger id="fl-kind">
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="chemical">{t("fert.log.chemical")}</SelectItem>
                <SelectItem value="organic">{t("fert.log.organic")}</SelectItem>
              </SelectContent>
            </Select>
          </Field>
          <Field id="fl-name" label={t("fert.log.name")} hint={t(kind === "organic" ? "fert.log.nameHintOrganic" : "fert.log.nameHint")}>
            <Input id="fl-name" value={name} onChange={(e) => { setName(e.target.value); setNutEdited(false); }} required list="fl-names" />
            <datalist id="fl-names">
              {(kind === "organic" ? ORGANIC_MATERIALS : CHEMICAL_MATERIALS).map((x) => (
                <option key={x} value={x} />
              ))}
            </datalist>
          </Field>
          <Field id="fl-amount" label={t("fert.log.amount")}>
            <Input id="fl-amount" inputMode="decimal" value={amount} onChange={(e) => setAmount(e.target.value)} required />
          </Field>
          <Field id="fl-purpose" label={t("fert.log.purpose")} optional optionalLabel={t("common.optional")} className="sm:col-span-2">
            <Select value={purpose || "none"} onValueChange={(v) => setPurpose(v === "none" ? "" : v)}>
              <SelectTrigger id="fl-purpose">
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="none">{t("common.none")}</SelectItem>
                {(["basal", "top_dress_1", "top_dress_2", "top_dress_3"] as const).map((p) => (
                  <SelectItem key={p} value={p}>
                    {t(`fert.log.purpose.${p}`)}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </Field>
          {kind === "organic" ? (
            <div className="grid grid-cols-2 gap-3 sm:col-span-2 sm:grid-cols-5">
              {SOIL_FIELDS.map((k) => (
                <Field key={k} id={`fl-n-${k}`} label={`${k} (${t("unit.kg")})`}>
                  <Input
                    id={`fl-n-${k}`}
                    inputMode="decimal"
                    value={shownNut[k] ?? ""}
                    onChange={(e) => {
                      setNut({ ...shownNut, [k]: e.target.value });
                      setNutEdited(true);
                    }}
                  />
                </Field>
              ))}
              {auto ? <p className="col-span-full text-xs text-muted-foreground">{t("fert.log.autoFilled")}</p> : null}
            </div>
          ) : null}
          {error ? (
            <Alert variant="destructive" className="sm:col-span-2">
              <AlertDescription>{error}</AlertDescription>
            </Alert>
          ) : null}
          <div className="sm:col-span-2">
            <Button type="submit" disabled={busy || !name.trim() || amount.trim() === ""}>
              {busy ? <Loader2 className="animate-spin" /> : null} {t("common.add")}
            </Button>
          </div>
        </form>
      </CardContent>
    </Card>
  );
}

function LogHistory({ landId, logs, loading, reload }: { landId: string; logs: FertilizerLog[]; loading: boolean; reload: () => Promise<void> }) {
  const { t, n, d, tx } = useI18n();
  const [confirm, setConfirm] = useState<string | null>(null);

  async function remove(id: string) {
    try {
      await api.deleteFertilizerLog(landId, id);
      toast.success(t("common.deleted"));
      await reload();
    } catch (err) {
      toast.error(errorText(err, t("common.networkError"), t("common.somethingWrong")));
    } finally {
      setConfirm(null);
    }
  }

  const nutrients = (l: FertilizerLog) =>
    (
      [
        ["N", l.n_kg],
        ["P", l.p_kg],
        ["K", l.k_kg],
        ["S", l.s_kg],
        ["Zn", l.zn_kg],
      ] as const
    )
      .filter(([, v]) => num(v) !== null && Number(v) > 0)
      .map(([k, v]) => `${k} ${n(v, 2)}`)
      .join(" · ");

  return (
    <Card>
      <CardHeader>
        <CardTitle>{t("fert.history")}</CardTitle>
      </CardHeader>
      <CardContent>
        {loading ? (
          <p className="text-sm text-muted-foreground">{t("common.loading")}</p>
        ) : logs.length === 0 ? (
          <p className="text-sm text-muted-foreground">{t("fert.history.empty")}</p>
        ) : (
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>{t("common.date")}</TableHead>
                <TableHead>{t("fert.log.name")}</TableHead>
                <TableHead>{t("unit.kg")}</TableHead>
                <TableHead>{t("fert.nutrient")} ({t("unit.kg")})</TableHead>
                <TableHead className="text-right">{t("common.actions")}</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {logs.map((l) => (
                <TableRow key={l.id}>
                  <TableCell className="whitespace-nowrap">{d(l.applied_on)}</TableCell>
                  <TableCell>
                    <span className="font-bold">{l.material_name}</span>
                    {l.purpose ? <span className="ml-2 text-xs text-muted-foreground">{tx(`fert.log.purpose.${l.purpose}`, l.purpose)}</span> : null}
                  </TableCell>
                  <TableCell>{n(l.amount_kg, 2)}</TableCell>
                  <TableCell className="text-xs" title={l.nutrient_basis ?? undefined}>
                    {nutrients(l) || "—"}
                  </TableCell>
                  <TableCell className="text-right">
                    {confirm === l.id ? (
                      <span className="inline-flex items-center gap-1">
                        <Button size="sm" variant="destructive" onClick={() => void remove(l.id)}>
                          {t("common.delete")}
                        </Button>
                        <Button size="sm" variant="ghost" onClick={() => setConfirm(null)}>
                          {t("common.cancel")}
                        </Button>
                      </span>
                    ) : (
                      <Button size="icon" variant="ghost" className="size-8" onClick={() => setConfirm(l.id)} aria-label={t("common.delete")}>
                        <Trash2 className="size-4" />
                      </Button>
                    )}
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        )}
      </CardContent>
    </Card>
  );
}
