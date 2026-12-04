"use client";

import { useEffect, useRef, useState, type FormEvent } from "react";
import { Crosshair, Loader2 } from "lucide-react";
import { toast } from "sonner";

import { AezNotice } from "@/components/app/aez-badge";
import { Field } from "@/components/app/field";
import { Stepper } from "@/components/app/stepper";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import * as api from "@/lib/endpoints";
import { errorText, parseNum } from "@/lib/helpers";
import { useI18n } from "@/lib/i18n";
import { useResource } from "@/lib/use-resource";
import type { AezLookup, Land, LandInput, LandType } from "@/lib/types";

const LAND_TYPES: LandType[] = ["HL", "MHL", "MLL", "LL", "VLL"];
const NONE = "__none__";

/** The form is split into short steps so none of them needs scrolling; the first control of each step gets focus. */
const STEPS = [
  { key: "lands.step.location", focus: "land-name" },
  { key: "lands.step.field", focus: "land-area" },
  { key: "lands.step.water", focus: "land-soil" },
] as const;
const LAST = STEPS.length - 1;

const isNum = (v: string) => {
  const n = parseNum(v);
  return n !== null && !Number.isNaN(n);
};

interface Props {
  open: boolean;
  onOpenChange: (v: boolean) => void;
  /** when set the dialog edits this land */
  land?: Land;
  onSaved: (land: Land) => void;
}

export function LandFormDialog({ open, onOpenChange, land, onSaved }: Props) {
  const { t, tx } = useI18n();
  const soils = useResource((s) => { void s; return api.listSoilTypes(); }, open ? "soils" : null);

  const [step, setStep] = useState(0);
  const [name, setName] = useState("");
  const [area, setArea] = useState("");
  const [lat, setLat] = useState("");
  const [lon, setLon] = useState("");
  const [landType, setLandType] = useState<string>(NONE);
  const [soil, setSoil] = useState<string>(NONE);
  const [bund, setBund] = useState("");
  const [perc, setPerc] = useState("");
  const [elev, setElev] = useState("");
  const [busy, setBusy] = useState(false);
  const [locating, setLocating] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [aez, setAez] = useState<AezLookup | null>(null);
  const [aezChecking, setAezChecking] = useState(false);
  const lookupSeq = useRef(0);

  // which steps are complete: a step can be entered only when every step before it is valid
  const stepValid = [Boolean(name.trim()) && isNum(lat) && isNum(lon), isNum(area), true];
  const canReach = (i: number) => stepValid.slice(0, i).every(Boolean);

  // fill the form whenever it opens
  useEffect(() => {
    if (!open) return;
    /* eslint-disable react-hooks/set-state-in-effect -- reset form state when the dialog opens */
    setStep(0);
    setName(land?.name ?? "");
    setArea(land ? String(land.area_decimal) : "");
    setLat(land ? String(land.latitude) : "");
    setLon(land ? String(land.longitude) : "");
    setLandType(land?.land_type ?? NONE);
    setSoil(land?.soil_type_id ?? NONE);
    setBund(land?.bund_height_mm != null ? String(land.bund_height_mm) : "");
    setPerc(land?.percolation_mm_day != null ? String(land.percolation_mm_day) : "");
    setElev(land?.elevation_m != null ? String(land.elevation_m) : "");
    setError(null);
    setAez(null);
    /* eslint-enable react-hooks/set-state-in-effect */
  }, [open, land]);

  // move focus to the first control of the step the user just reached
  useEffect(() => {
    if (!open) return;
    const id = setTimeout(() => document.getElementById(STEPS[step].focus)?.focus(), 0);
    return () => clearTimeout(id);
  }, [step, open]);

  // live zone lookup (debounced) while the coordinates are valid
  useEffect(() => {
    if (!open) return;
    const la = parseNum(lat);
    const lo = parseNum(lon);
    if (la === null || lo === null || Number.isNaN(la) || Number.isNaN(lo)) {
      // eslint-disable-next-line react-hooks/set-state-in-effect -- clears the stale result
      setAez(null);
      return;
    }
    const id = ++lookupSeq.current;
    const timer = setTimeout(async () => {
      setAezChecking(true);
      try {
        const res = await api.lookupAez(la, lo);
        if (id === lookupSeq.current) setAez(res);
      } catch {
        if (id === lookupSeq.current) setAez(null);
      } finally {
        if (id === lookupSeq.current) setAezChecking(false);
      }
    }, 450);
    return () => clearTimeout(timer);
  }, [lat, lon, open]);

  function goTo(i: number) {
    if (i === step || !canReach(i)) return;
    setError(null);
    setStep(i);
  }

  function fillFromGps() {
    if (!navigator.geolocation) {
      toast.error(t("lands.form.locationDenied"));
      return;
    }
    setLocating(true);
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        setLat(pos.coords.latitude.toFixed(6));
        setLon(pos.coords.longitude.toFixed(6));
        setLocating(false);
      },
      () => {
        toast.error(t("lands.form.locationDenied"));
        setLocating(false);
      },
      { enableHighAccuracy: true, timeout: 15000 },
    );
  }

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    // Enter or "Next" on an earlier step moves on; only the last step saves
    if (step < LAST) {
      if (stepValid[step]) goTo(step + 1);
      else if (step === 0) setError(t("lands.form.coordsHint"));
      return;
    }
    setError(null);
    const la = parseNum(lat);
    const lo = parseNum(lon);
    const ar = parseNum(area);
    if (la === null || lo === null || ar === null || [la, lo, ar].some(Number.isNaN)) {
      setError(t("lands.form.coordsHint"));
      return;
    }
    const optional = (v: string) => {
      const num = parseNum(v);
      return num === null || Number.isNaN(num) ? null : num;
    };
    const body: LandInput = {
      name: name.trim(),
      latitude: la,
      longitude: lo,
      area_decimal: ar,
      land_type: landType === NONE ? null : (landType as LandType),
      soil_type_id: soil === NONE ? null : soil,
      bund_height_mm: optional(bund),
      percolation_mm_day: optional(perc),
      elevation_m: optional(elev),
    };
    setBusy(true);
    try {
      const saved = land ? await api.updateLand(land.id, body) : await api.createLand(body);
      toast.success(land ? t("lands.updated") : t("lands.created"));
      onSaved(saved);
      onOpenChange(false);
    } catch (err) {
      setError(errorText(err, t("common.networkError"), t("common.somethingWrong")));
    } finally {
      setBusy(false);
    }
  }

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-xl !max-w-xl">
        <DialogHeader>
          <DialogTitle>{land ? t("common.edit") : t("lands.new")}</DialogTitle>
          <DialogDescription>{t("lands.sub")}</DialogDescription>
        </DialogHeader>

        <Stepper steps={STEPS} step={step} valid={stepValid} busy={busy} onGo={goTo} />

        <form onSubmit={onSubmit} className="grid gap-4" noValidate>
          {step === 0 ? (
            <>
              <Field id="land-name" label={t("lands.form.name")} hint={t("lands.form.name.hint")}>
                <Input id="land-name" required value={name} onChange={(e) => setName(e.target.value)} maxLength={120} />
              </Field>

              <div className="grid gap-4 sm:grid-cols-2">
                <Field id="land-lat" label={t("lands.form.lat")}>
                  <Input id="land-lat" inputMode="decimal" required value={lat} onChange={(e) => setLat(e.target.value)} placeholder="24.600000" />
                </Field>
                <Field id="land-lon" label={t("lands.form.lon")}>
                  <Input id="land-lon" inputMode="decimal" required value={lon} onChange={(e) => setLon(e.target.value)} placeholder="90.400000" />
                </Field>
              </div>
              <div className="-mt-2 flex flex-col gap-2">
                <Button type="button" variant="outline" size="sm" className="w-fit" onClick={fillFromGps} disabled={locating}>
                  {locating ? <Loader2 className="animate-spin" /> : <Crosshair />} {locating ? t("lands.form.locating") : t("lands.form.useLocation")}
                </Button>
                <p className="text-xs text-muted-foreground">{t("lands.form.coordsHint")}</p>
              </div>

              {aezChecking ? <p className="text-sm text-muted-foreground">{t("lands.zone.checking")}</p> : aez ? <AezNotice lookup={aez} /> : null}
            </>
          ) : null}

          {step === 1 ? (
            <>
              <Field id="land-area" label={t("lands.form.area")} hint={t("lands.form.area.hint")}>
                <Input id="land-area" inputMode="decimal" required value={area} onChange={(e) => setArea(e.target.value)} />
              </Field>

              <Field id="land-type" label={t("lands.form.landType")} optional optionalLabel={t("common.optional")}>
                <Select value={landType} onValueChange={setLandType}>
                  <SelectTrigger id="land-type">
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value={NONE}>{t("landType.unknown")}</SelectItem>
                    {LAND_TYPES.map((lt) => (
                      <SelectItem key={lt} value={lt}>
                        {t(`landType.${lt}`)}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </Field>
            </>
          ) : null}

          {step === 2 ? (
            <>
              <p className="text-sm text-muted-foreground">{t("lands.step.waterNote")}</p>
              <Field id="land-soil" label={t("lands.form.soil")} hint={t("lands.form.soilHint")}>
                <Select value={soil} onValueChange={setSoil}>
                  <SelectTrigger id="land-soil">
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value={NONE}>{t("landType.unknown")}</SelectItem>
                    {(soils.data ?? []).map((s) => (
                      <SelectItem key={s.soil_type_id} value={s.soil_type_id}>
                        {tx(`soil.${s.soil_type_id}`, s.display_name)}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </Field>
              <div className="grid gap-4 sm:grid-cols-2">
                <Field id="land-bund" label={t("lands.form.bund")} hint={t("lands.form.bundHint")}>
                  <Input id="land-bund" inputMode="decimal" value={bund} onChange={(e) => setBund(e.target.value)} placeholder="100" />
                </Field>
                <Field id="land-elev" label={t("lands.form.elevation")}>
                  <Input id="land-elev" inputMode="decimal" value={elev} onChange={(e) => setElev(e.target.value)} />
                </Field>
              </div>
              <Field id="land-perc" label={t("lands.form.perc")} hint={t("lands.form.percHint")}>
                <Input id="land-perc" inputMode="decimal" value={perc} onChange={(e) => setPerc(e.target.value)} />
              </Field>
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
            {step < LAST ? (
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
