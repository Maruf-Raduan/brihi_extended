"use client";

import { useEffect, useState, type FormEvent } from "react";
import { CheckCircle2, Loader2, Plus, Wheat } from "lucide-react";
import { toast } from "sonner";

import { EmptyState, ErrorState } from "@/components/app/states";
import { Field } from "@/components/app/field";
import { Stepper } from "@/components/app/stepper";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { ApiError } from "@/lib/api";
import * as api from "@/lib/endpoints";
import { errorText, parseNum, todayISO } from "@/lib/helpers";
import { useI18n } from "@/lib/i18n";
import { varietyLabel } from "@/lib/land-data";
import { useResource } from "@/lib/use-resource";
import { cn } from "@/lib/utils";
import type { CropCycle, Land, Season } from "@/lib/types";

const SEASONS: Season[] = ["Aus", "Aman", "Boro"];

/** The new-crop form in short steps (like the land form) so none of them needs scrolling. */
const CROP_STEPS = [
  { key: "crops.step.crop", focus: "cy-season" },
  { key: "crops.step.planting", focus: "cy-est" },
  { key: "crops.step.goal", focus: "cy-goal" },
] as const;
const CROP_LAST = CROP_STEPS.length - 1;

export function CropsTab({ land, cycles, loading, error, reload }: { land: Land; cycles: CropCycle[]; loading: boolean; error: unknown; reload: () => Promise<void> }) {
  const { t, d, n, lang } = useI18n();
  const [newOpen, setNewOpen] = useState(false);
  const [harvesting, setHarvesting] = useState<CropCycle | null>(null);
  const varieties = useResource(() => api.listVarieties(), "varieties");
  const vmap = new Map((varieties.data ?? []).map((v) => [v.variety_id, v]));

  return (
    <div className="grid gap-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2 className="text-lg font-extrabold">{t("crops.title")}</h2>
        <Button onClick={() => setNewOpen(true)}>
          <Plus /> {t("crops.new")}
        </Button>
      </div>
      <p className="text-xs text-muted-foreground">{t("crops.clockNote")}</p>

      {error ? (
        <ErrorState error={error} onRetry={() => void reload()} />
      ) : loading ? (
        <p className="text-sm text-muted-foreground">{t("common.loading")}</p>
      ) : cycles.length === 0 ? (
        <EmptyState icon={<Wheat className="size-6" />} title={t("crops.empty")} action={<Button onClick={() => setNewOpen(true)}><Plus /> {t("crops.new")}</Button>} />
      ) : (
        <div className="grid gap-3">
          {cycles.map((c) => (
            <Card key={c.id} className="gap-3">
              <CardContent className="flex flex-wrap items-start justify-between gap-3">
                <div className="grid gap-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <h3 className="font-extrabold">
                      {t(`season.${c.season}`)}
                      {c.variety_id ? ` · ${varietyLabel(vmap.get(c.variety_id), lang)}` : ""}
                    </h3>
                    <Badge variant={c.status === "active" ? "success" : c.status === "planned" ? "lime" : "secondary"}>{t(`crops.status.${c.status}`)}</Badge>
                  </div>
                  <p className="text-sm text-muted-foreground">
                    {t(`crops.${c.establishment}`)}
                    {c.sowing_date ? ` · ${t("crops.sowing")}: ${d(c.sowing_date)}` : ""}
                    {c.transplanting_date ? ` · ${t("crops.transplanting")}: ${d(c.transplanting_date)}` : ""}
                  </p>
                  <p className="text-sm text-muted-foreground">
                    {c.yield_goal_t_ha ? `${t("crops.goal")}: ${n(c.yield_goal_t_ha, 2)}` : ""}
                    {c.harvested_on ? ` ${t("crops.harvestedOn")}: ${d(c.harvested_on)}` : ""}
                  </p>
                </div>
                {c.status === "active" ? (
                  <Button variant="outline" size="sm" onClick={() => setHarvesting(c)}>
                    <CheckCircle2 /> {t("crops.harvest")}
                  </Button>
                ) : null}
              </CardContent>
            </Card>
          ))}
        </div>
      )}

      <NewCycleDialog open={newOpen} onOpenChange={setNewOpen} land={land} hasActive={cycles.some((c) => c.status === "active")} onSaved={() => void reload()} />
      <HarvestDialog landId={land.id} cycle={harvesting} onClose={() => setHarvesting(null)} onSaved={() => void reload()} />
    </div>
  );
}

function NewCycleDialog({ open, onOpenChange, land, hasActive, onSaved }: { open: boolean; onOpenChange: (v: boolean) => void; land: Land; hasActive: boolean; onSaved: () => void }) {
  const { t, lang, n, d } = useI18n();
  const [step, setStep] = useState(0);
  const [season, setSeason] = useState<Season>("Boro");
  const [variety, setVariety] = useState("");
  const [establishment, setEstablishment] = useState<"transplanted" | "direct_seeded">("transplanted");
  const [sowing, setSowing] = useState("");
  const [transplanting, setTransplanting] = useState("");
  const [goal, setGoal] = useState("");
  const [status, setStatus] = useState<"active" | "planned">("active");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const varieties = useResource(() => api.listVarieties(season), open ? `v:${season}` : null);

  useEffect(() => {
    if (!open) return;
    /* eslint-disable react-hooks/set-state-in-effect -- reset when opened */
    setStep(0);
    setVariety("");
    setSowing(todayISO());
    setTransplanting("");
    setGoal("");
    setError(null);
    setStatus(hasActive ? "planned" : "active");
    /* eslint-enable react-hooks/set-state-in-effect */
  }, [open, hasActive]);

  const g = parseNum(goal);
  const goalOk = goal.trim() === "" || (g !== null && !Number.isNaN(g) && g > 0);
  // step 2 needs a date for a crop that is in the field; step 3 a valid (or empty) yield goal
  const stepValid = [true, status === "planned" || Boolean(sowing || transplanting), goalOk];
  const canReach = (i: number) => stepValid.slice(0, i).every(Boolean);
  const vname = variety ? varietyLabel((varieties.data ?? []).find((v) => v.variety_id === variety), lang) : t("crops.noVariety");

  function goTo(i: number) {
    if (i === step || !canReach(i)) return;
    setError(null);
    setStep(i);
  }

  // move focus to the first control of the step the user just reached
  useEffect(() => {
    if (!open) return;
    const id = setTimeout(() => document.getElementById(CROP_STEPS[step].focus)?.focus(), 0);
    return () => clearTimeout(id);
  }, [step, open]);

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    // Enter or "Next" on an earlier step moves on; only the last step saves
    if (step < CROP_LAST) {
      if (stepValid[step]) goTo(step + 1);
      else if (step === 1) setError(t("crops.needDate"));
      return;
    }
    setError(null);
    if (status === "active" && !sowing && !transplanting) {
      setError(t("crops.needDate"));
      return;
    }
    setBusy(true);
    try {
      await api.createCycle(land.id, {
        season,
        variety_id: variety || null,
        establishment,
        sowing_date: sowing || null,
        transplanting_date: establishment === "transplanted" ? transplanting || null : null,
        yield_goal_t_ha: g === null || Number.isNaN(g) ? null : g,
        status,
      });
      toast.success(t("crops.created"));
      onSaved();
      onOpenChange(false);
    } catch (err) {
      setError(err instanceof ApiError && err.status === 409 ? t("crops.alreadyActive") : errorText(err, t("common.networkError"), t("common.somethingWrong")));
    } finally {
      setBusy(false);
    }
  }

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-xl !max-w-xl">
        <DialogHeader>
          <DialogTitle>{t("crops.new")}</DialogTitle>
          <DialogDescription>{land.name}</DialogDescription>
        </DialogHeader>
        <Stepper steps={CROP_STEPS} step={step} valid={stepValid} busy={busy} onGo={goTo} />

        <form onSubmit={onSubmit} className="grid gap-4" noValidate>
          {step === 0 ? (
            <>
              <Field id="cy-season" label={t("common.season")}>
                <Select
                  value={season}
                  onValueChange={(v) => {
                    setSeason(v as Season);
                    setVariety("");
                  }}
                >
                  <SelectTrigger id="cy-season">
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    {SEASONS.map((s) => (
                      <SelectItem key={s} value={s}>
                        {t(`season.${s}`)} — {t(`season.${s}.hint`)}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </Field>
              <Field id="cy-variety" label={t("crops.variety")} optional optionalLabel={t("common.optional")} hint={t("crops.variety.hint")}>
                <Select value={variety} onValueChange={setVariety}>
                  <SelectTrigger id="cy-variety">
                    <SelectValue placeholder={t("crops.variety.pick")} />
                  </SelectTrigger>
                  <SelectContent>
                    {(varieties.data ?? []).map((v) => (
                      <SelectItem key={v.variety_id} value={v.variety_id}>
                        {varietyLabel(v, lang)}
                        {v.maturity_days ? ` · ${n(v.maturity_days, 0)} ${t("unit.days")}` : ""}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </Field>
              <div className="grid gap-2">
                <span id="cy-status-label" className="text-sm font-semibold">{t("crops.statusLabel")}</span>
                <div role="radiogroup" aria-labelledby="cy-status-label" className="grid gap-2 sm:grid-cols-2">
                  {(["active", "planned"] as const).map((s) => {
                    const disabled = s === "active" && hasActive;
                    return (
                      <button
                        key={s}
                        type="button"
                        role="radio"
                        aria-checked={status === s}
                        disabled={disabled}
                        onClick={() => setStatus(s)}
                        className={cn(
                          "rounded-xl border px-3 py-2.5 text-left text-sm transition-colors outline-none focus-visible:ring-2 focus-visible:ring-ring disabled:cursor-not-allowed disabled:opacity-50",
                          status === s ? "border-primary bg-primary/10 font-semibold text-primary" : "border-border hover:bg-accent",
                        )}
                      >
                        {t(s === "active" ? "crops.status.activeLong" : "crops.status.plannedLong")}
                      </button>
                    );
                  })}
                </div>
                {hasActive ? <p className="text-xs text-muted-foreground">{t("crops.status.hasActive")}</p> : null}
              </div>
            </>
          ) : null}

          {step === 1 ? (
            <>
              <Field id="cy-est" label={t("crops.establishment")}>
                <Select value={establishment} onValueChange={(v) => setEstablishment(v as typeof establishment)}>
                  <SelectTrigger id="cy-est">
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value="transplanted">{t("crops.transplanted")}</SelectItem>
                    <SelectItem value="direct_seeded">{t("crops.direct_seeded")}</SelectItem>
                  </SelectContent>
                </Select>
              </Field>
              <Field id="cy-sow" label={t("crops.sowing")}>
                <Input id="cy-sow" type="date" value={sowing} onChange={(e) => setSowing(e.target.value)} />
              </Field>
              {establishment === "transplanted" ? (
                <Field id="cy-tp" label={t("crops.transplanting")} optional optionalLabel={t("common.optional")} hint={t("crops.transplanting.hint")}>
                  <Input id="cy-tp" type="date" value={transplanting} onChange={(e) => setTransplanting(e.target.value)} />
                </Field>
              ) : null}
            </>
          ) : null}

          {step === 2 ? (
            <>
              <Field id="cy-goal" label={t("crops.goal")} optional optionalLabel={t("common.optional")} hint={t("crops.goal.hint")}>
                <Input id="cy-goal" inputMode="decimal" value={goal} onChange={(e) => setGoal(e.target.value)} placeholder="6.0" />
              </Field>
              <div className="rounded-xl border bg-muted/40 p-3 text-sm">
                <p className="mb-1 font-semibold">{t("crops.review")}</p>
                <p>
                  {t(`season.${season}`)} · {vname} · {t(status === "active" ? "crops.status.active" : "crops.status.planned")}
                </p>
                <p className="text-muted-foreground">
                  {t(`crops.${establishment}`)}
                  {sowing ? ` · ${t("crops.sowing")}: ${d(sowing)}` : ""}
                  {establishment === "transplanted" && transplanting ? ` · ${t("crops.transplanting")}: ${d(transplanting)}` : ""}
                </p>
              </div>
            </>
          ) : null}

          {error ? (
            <Alert variant="destructive">
              <AlertDescription>{error}</AlertDescription>
            </Alert>
          ) : null}
          <DialogFooter>
            {step === 0 ? (
              <Button type="button" variant="ghost" onClick={() => onOpenChange(false)}>
                {t("common.cancel")}
              </Button>
            ) : (
              <Button type="button" variant="ghost" onClick={() => goTo(step - 1)} disabled={busy}>
                {t("common.back")}
              </Button>
            )}
            {step < CROP_LAST ? (
              <Button type="submit" disabled={!stepValid[step]}>
                {t("common.next")}
              </Button>
            ) : (
              <Button type="submit" disabled={busy || !stepValid.every(Boolean)}>
                {busy ? <Loader2 className="animate-spin" /> : null} {t("common.save")}
              </Button>
            )}
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}

function HarvestDialog({ landId, cycle, onClose, onSaved }: { landId: string; cycle: CropCycle | null; onClose: () => void; onSaved: () => void }) {
  const { t } = useI18n();
  const [date, setDate] = useState(todayISO());
  const [busy, setBusy] = useState(false);

  async function go() {
    if (!cycle) return;
    setBusy(true);
    try {
      await api.harvestCycle(landId, cycle.id, { harvested_on: date });
      toast.success(t("crops.harvested"));
      onSaved();
      onClose();
    } catch (e) {
      toast.error(errorText(e, t("common.networkError"), t("common.somethingWrong")));
    } finally {
      setBusy(false);
    }
  }

  return (
    <Dialog open={!!cycle} onOpenChange={(v) => !v && onClose()}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>{t("crops.harvest")}</DialogTitle>
        </DialogHeader>
        <Field id="hv-date" label={t("crops.harvestedOn")}>
          <Input id="hv-date" type="date" value={date} onChange={(e) => setDate(e.target.value)} />
        </Field>
        <DialogFooter>
          <Button variant="ghost" onClick={onClose}>
            {t("common.cancel")}
          </Button>
          <Button onClick={go} disabled={busy || !date}>
            {busy ? <Loader2 className="animate-spin" /> : <CheckCircle2 />} {t("common.save")}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
