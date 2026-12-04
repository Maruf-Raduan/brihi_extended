"use client";

import { useState, type FormEvent } from "react";
import { AlertTriangle, CheckCircle2, Droplets, Loader2, Trash2, Waves } from "lucide-react";
import { toast } from "sonner";

import { Field } from "@/components/app/field";
import { WaterChart } from "@/components/app/water-chart";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Switch } from "@/components/ui/switch";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { ApiError } from "@/lib/api";
import * as api from "@/lib/endpoints";
import { errorText, litres, num, parseNum, todayISO } from "@/lib/helpers";
import { useI18n } from "@/lib/i18n";
import { adviceMessage } from "@/lib/advice-messages";
import { useResource } from "@/lib/use-resource";
import type { CropCycle, IrrigationAdvice, IrrigationLog, Land, PercolationScenario } from "@/lib/types";
import type { TKey } from "@/lib/i18n-en";

interface Props {
  land: Land;
  active: CropCycle | null;
  onEditLand: () => void;
  goToCrops: () => void;
}

export function IrrigationTab({ land, active, onEditLand, goToCrops }: Props) {
  const { t } = useI18n();
  const logs = useResource(() => api.listIrrigationLogs(land.id), `logs:${land.id}`);
  const [advice, setAdvice] = useState<IrrigationAdvice | null>(null);

  if (!active) {
    return (
      <Alert variant="info">
        <Droplets />
        <AlertTitle>{t("irr.needCrop")}</AlertTitle>
        <AlertDescription>
          <Button size="sm" onClick={goToCrops}>
            {t("crops.new")}
          </Button>
        </AlertDescription>
      </Alert>
    );
  }

  return (
    <div className="grid gap-6">
      <AdviceCard land={land} onEditLand={onEditLand} advice={advice} setAdvice={setAdvice} onLogged={() => void logs.reload()} />
      <div className="grid gap-6 lg:grid-cols-2">
        <ObservationCard land={land} onSaved={() => setAdvice(null)} />
        <LogCard land={land} onSaved={() => void logs.reload()} />
      </div>
      <HistoryCard landId={land.id} logs={logs.data ?? []} loading={logs.loading && !logs.data} reload={logs.reload} />
    </div>
  );
}

function AdviceCard({ land, advice, setAdvice, onEditLand, onLogged }: { land: Land; advice: IrrigationAdvice | null; setAdvice: (a: IrrigationAdvice | null) => void; onEditLand: () => void; onLogged: () => void }) {
  const { t, n, d } = useI18n();
  const [date, setDate] = useState(todayISO());
  const [flowering, setFlowering] = useState(false);
  const [scenario, setScenario] = useState<PercolationScenario>("typical");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [logging, setLogging] = useState(false);
  const [logged, setLogged] = useState(false);

  async function run(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    setLogged(false);
    try {
      setAdvice(await api.irrigationAdvice(land.id, { on: date, flowering, percolation_scenario: scenario }));
    } catch (err) {
      setAdvice(null);
      setError(err instanceof ApiError && err.isNetwork ? t("common.networkError") : errorText(err, t("common.networkError"), t("common.somethingWrong")));
    } finally {
      setBusy(false);
    }
  }

  async function logFollowed() {
    if (!advice || logged) return;
    setLogging(true);
    try {
      await api.addIrrigationLog(land.id, { irrigated_on: advice.date, amount_mm: advice.irrigation_mm, method: "AWD", source: "advice_followed" });
      toast.success(t("irr.log.saved"));
      setLogged(true);
      onLogged();
    } catch (err) {
      toast.error(errorText(err, t("common.networkError"), t("common.somethingWrong")));
    } finally {
      setLogging(false);
    }
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-lg">{t("irr.title")}</CardTitle>
        <CardDescription>{t("irr.sub")}</CardDescription>
      </CardHeader>
      <CardContent className="grid gap-5">
        <form onSubmit={run} className="grid gap-4 sm:grid-cols-2" noValidate>
          <Field id="ir-date" label={t("irr.date")}>
            <Input id="ir-date" type="date" value={date} onChange={(e) => setDate(e.target.value)} required />
          </Field>
          <Field id="ir-scn" label={t("irr.scenario")} hint={t("irr.scenarioHint")}>
            <Select value={scenario} onValueChange={(v) => setScenario(v as PercolationScenario)}>
              <SelectTrigger id="ir-scn">
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                {(["low", "typical", "high"] as const).map((s) => (
                  <SelectItem key={s} value={s}>
                    {t(`irr.scenario.${s}`)}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </Field>
          <div className="flex items-start justify-between gap-4 rounded-xl border bg-muted/40 p-3 sm:col-span-2">
            <div>
              <label htmlFor="ir-flower" className="text-sm font-bold">
                {t("irr.flowering")}
              </label>
              <p className="text-xs text-muted-foreground">{t("irr.floweringHint")}</p>
            </div>
            <Switch id="ir-flower" checked={flowering} onCheckedChange={setFlowering} />
          </div>
          <div className="sm:col-span-2">
            <Button type="submit" size="lg" disabled={busy || !date} className="w-full sm:w-auto">
              {busy ? <Loader2 className="animate-spin" /> : <Droplets />} {busy ? t("irr.running") : t("irr.get")}
            </Button>
          </div>
        </form>

        {error ? (
          <Alert variant="destructive">
            <AlertTriangle />
            <AlertDescription>
              <p>{adviceMessage(error, { t, n, d })}</p>
              {/soil|bund|percolation/i.test(error) ? (
                <Button size="sm" variant="outline" onClick={onEditLand}>
                  {t("common.edit")}
                </Button>
              ) : null}
            </AlertDescription>
          </Alert>
        ) : null}

        {advice ? <AdviceResult advice={advice} land={land} logging={logging} logged={logged} onLogFollowed={logFollowed} /> : null}
      </CardContent>
    </Card>
  );
}

function AdviceResult({ advice, land, logging, logged, onLogFollowed }: { advice: IrrigationAdvice; land: Land; logging: boolean; logged: boolean; onLogFollowed: () => void }) {
  const { t, n, d, tx } = useI18n();
  const area = Number(land.area_decimal);
  const irrWarning = (w: string) => adviceMessage(w, { t, n, d });
  const tube = advice.expected_tube_level_after_mm;
  const basis = advice.percolation?.basis ?? "none";

  const metrics: Array<[TKey, string]> = [
    ["irr.stage", `${tx(`irr.stage.${advice.stage}`, advice.stage)} (${n(advice.day_of_stage_clock, 0)})`],
    ["irr.et0", `${n(advice.et0_mm, 2)} ${t("unit.mmDay")}`],
    ["irr.kc", n(advice.kc, 2)],
    ["irr.etc", `${n(advice.etc_mm, 2)} ${t("unit.mmDay")}`],
    ["irr.rain", `${n(advice.rain_mm, 1)} ${t("unit.mm")}`],
    ["irr.effRain", `${n(advice.effective_rain_mm, 1)} ${t("unit.mm")}`],
    ["irr.perc", advice.percolation_mm == null ? "—" : `${n(advice.percolation_mm, 1)} ${t("unit.mmDay")}`],
    ["irr.storage", `${n(advice.s_provisional_mm, 1)} ${t("unit.mm")}`],
    ["irr.trigger", `${n(advice.s_trigger_mm, 1)} ${t("unit.mm")}`],
  ];

  return (
    <div className="grid gap-5" aria-live="polite">
      <div className={`flex flex-wrap items-center justify-between gap-4 rounded-2xl p-5 ${advice.irrigate ? "bg-primary text-primary-foreground" : "bg-accent text-accent-foreground"}`}>
        <div className="flex items-center gap-4">
          <span className={`grid size-14 place-items-center rounded-2xl ${advice.irrigate ? "bg-white/15" : "bg-card"}`}>{advice.irrigate ? <Waves className="size-7" /> : <CheckCircle2 className="size-7 text-primary" />}</span>
          <div>
            <p className="text-xl font-extrabold sm:text-2xl">{advice.irrigate ? t("irr.yes") : t("irr.no")}</p>
            <p className={`text-sm ${advice.irrigate ? "opacity-90" : "text-muted-foreground"}`}>{d(advice.date)}</p>
          </div>
        </div>
        {advice.irrigate ? (
          <div className="text-right">
            <p className="text-xs font-semibold opacity-80">{t("irr.amount")}</p>
            <p className="text-3xl font-extrabold">
              {n(advice.irrigation_mm, 0)} <span className="text-lg">{t("unit.mm")}</span>
            </p>
            <p className="text-xs opacity-90">{t("irr.litres", { l: n(litres(advice.irrigation_mm, area), 0), area: n(area, 2) })}</p>
          </div>
        ) : null}
      </div>

      {advice.irrigate ? (
        <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border bg-card p-3">
          <p className="text-sm text-muted-foreground">
            {t("irr.tubeAfter")}:{" "}
            <b className="text-foreground">{tube >= 0 ? t("irr.tubeAbove", { mm: n(tube, 0) }) : t("irr.tubeBelow", { mm: n(Math.abs(tube), 0) })}</b>
          </p>
          {/* an irrigation can be logged only once it has happened: advice for a later day is a forecast */}
          {advice.date > todayISO() ? (
            <p className="text-xs text-muted-foreground">{t("irr.log.future")}</p>
          ) : (
            <Button size="sm" variant="gold" onClick={onLogFollowed} disabled={logging || logged}>
              {logging ? <Loader2 className="animate-spin" /> : <CheckCircle2 />} {logged ? t("irr.log.done") : t("irr.log.followed")}
            </Button>
          )}
        </div>
      ) : null}

      <section>
        <h3 className="mb-2 text-sm font-extrabold">{t("irr.why")}</h3>
        <dl className="grid gap-2 sm:grid-cols-3">
          {metrics.map(([k, v]) => (
            <div key={k} className="rounded-xl border bg-card px-3 py-2">
              <dt className="text-xs text-muted-foreground">{t(k)}</dt>
              <dd className="font-bold">{v}</dd>
            </div>
          ))}
        </dl>
        <p className="mt-2 text-xs text-muted-foreground">{t("irr.volumeNote")}</p>
      </section>

      {advice.replayed_days.length > 1 ? (
        <section>
          <h3 className="mb-2 text-sm font-extrabold">{t("irr.chart")}</h3>
          <WaterChart days={advice.replayed_days} triggerMm={advice.s_trigger_mm} />
        </section>
      ) : null}

      <div className="flex flex-wrap items-center gap-2 text-xs">
        <Badge variant="outline">
          {t("irr.perc")}: {tx(`irr.percBasis.${basis}`, basis)}
        </Badge>
        {advice.percolation?.soil_status ? <Badge variant="secondary">{tx(`ref.status.${advice.percolation.soil_status}`, advice.percolation.soil_status)}</Badge> : null}
        <Badge variant={advice.protocol.verified ? "success" : "warning"}>
          {advice.protocol.id}
        </Badge>
      </div>

      {advice.warnings.length > 0 ? (
        <Alert variant="warning">
          <AlertTriangle />
          <AlertTitle>{t("common.warnings")}</AlertTitle>
          <AlertDescription>
            <ul className="list-disc space-y-1 pl-4">
              {advice.warnings.map((w) => (
                <li key={w}>{irrWarning(w)}</li>
              ))}
            </ul>
          </AlertDescription>
        </Alert>
      ) : null}

      <details className="rounded-xl border bg-muted/40 p-3 text-sm">
        <summary className="cursor-pointer font-bold">{t("common.assumptions")}</summary>
        <ul className="mt-2 list-disc space-y-1 pl-5 text-muted-foreground">
          {advice.assumptions.map((a) => (
            <li key={a}>{a}</li>
          ))}
          {advice.percolation?.soil_note ? <li>{advice.percolation.soil_note}</li> : null}
        </ul>
      </details>
    </div>
  );
}

function ObservationCard({ land, onSaved }: { land: Land; onSaved: () => void }) {
  const { t, n } = useI18n();
  const [date, setDate] = useState(todayISO());
  const [z, setZ] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function submit(e: FormEvent) {
    e.preventDefault();
    const v = parseNum(z);
    if (v === null || Number.isNaN(v)) return;
    setBusy(true);
    setError(null);
    try {
      const res = await api.addWaterObservation(land.id, { observed_on: date, z_obs_mm: v });
      toast.success(`${t("irr.obs.saved")}. ${t("irr.obs.result", { s: n(res.s_mm, 1) })}`);
      setZ("");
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
        <CardTitle>{t("irr.obs.title")}</CardTitle>
        <CardDescription>{t("irr.obs.sub")}</CardDescription>
      </CardHeader>
      <CardContent>
        <form onSubmit={submit} className="grid gap-4" noValidate>
          <Field id="ob-date" label={t("common.date")}>
            <Input id="ob-date" type="date" value={date} onChange={(e) => setDate(e.target.value)} required />
          </Field>
          <Field id="ob-z" label={t("irr.obs.z")} hint={t("irr.obs.zHint")}>
            <Input id="ob-z" inputMode="decimal" value={z} onChange={(e) => setZ(e.target.value)} placeholder="-150" required />
          </Field>
          {error ? (
            <Alert variant="destructive">
              <AlertDescription>{error}</AlertDescription>
            </Alert>
          ) : null}
          <Button type="submit" variant="secondary" disabled={busy || z.trim() === "" || !date}>
            {busy ? <Loader2 className="animate-spin" /> : null} {t("common.save")}
          </Button>
        </form>
      </CardContent>
    </Card>
  );
}

function LogCard({ land, onSaved }: { land: Land; onSaved: () => void }) {
  const { t } = useI18n();
  const [date, setDate] = useState(todayISO());
  const [amount, setAmount] = useState("");
  const [method, setMethod] = useState<IrrigationLog["method"]>("AWD");
  const [tube, setTube] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function submit(e: FormEvent) {
    e.preventDefault();
    const a = parseNum(amount);
    if (a === null || Number.isNaN(a) || a < 0) return;
    const tb = parseNum(tube);
    setBusy(true);
    setError(null);
    try {
      await api.addIrrigationLog(land.id, { irrigated_on: date, amount_mm: a, method, tube_level_before_mm: tb === null || Number.isNaN(tb) ? null : tb });
      toast.success(t("irr.log.saved"));
      setAmount("");
      setTube("");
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
        <CardTitle>{t("irr.log.title")}</CardTitle>
      </CardHeader>
      <CardContent>
        <form onSubmit={submit} className="grid gap-4" noValidate>
          <div className="grid gap-4 sm:grid-cols-2">
            <Field id="lg-date" label={t("common.date")}>
              <Input id="lg-date" type="date" value={date} onChange={(e) => setDate(e.target.value)} required />
            </Field>
            <Field id="lg-amount" label={t("irr.log.amount")}>
              <Input id="lg-amount" inputMode="decimal" value={amount} onChange={(e) => setAmount(e.target.value)} required />
            </Field>
          </div>
          <div className="grid gap-4 sm:grid-cols-2">
            <Field id="lg-method" label={t("irr.log.method")}>
              <Select value={method} onValueChange={(v) => setMethod(v as IrrigationLog["method"])}>
                <SelectTrigger id="lg-method">
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  {(["AWD", "continuous_flooding", "other"] as const).map((m) => (
                    <SelectItem key={m} value={m}>
                      {t(`irr.method.${m}`)}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </Field>
            <Field id="lg-tube" label={t("irr.log.tube")} optional optionalLabel={t("common.optional")}>
              <Input id="lg-tube" inputMode="decimal" value={tube} onChange={(e) => setTube(e.target.value)} />
            </Field>
          </div>
          {error ? (
            <Alert variant="destructive">
              <AlertDescription>{error}</AlertDescription>
            </Alert>
          ) : null}
          <Button type="submit" disabled={busy || amount.trim() === ""}>
            {busy ? <Loader2 className="animate-spin" /> : null} {t("common.add")}
          </Button>
        </form>
      </CardContent>
    </Card>
  );
}

function HistoryCard({ landId, logs, loading, reload }: { landId: string; logs: IrrigationLog[]; loading: boolean; reload: () => Promise<void> }) {
  const { t, n, d } = useI18n();
  const [confirm, setConfirm] = useState<string | null>(null);

  async function remove(id: string) {
    try {
      await api.deleteIrrigationLog(landId, id);
      toast.success(t("common.deleted"));
      await reload();
    } catch (err) {
      toast.error(errorText(err, t("common.networkError"), t("common.somethingWrong")));
    } finally {
      setConfirm(null);
    }
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle>{t("irr.history")}</CardTitle>
      </CardHeader>
      <CardContent>
        {loading ? (
          <p className="text-sm text-muted-foreground">{t("common.loading")}</p>
        ) : logs.length === 0 ? (
          <p className="text-sm text-muted-foreground">{t("irr.history.empty")}</p>
        ) : (
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>{t("common.date")}</TableHead>
                <TableHead>{t("irr.log.amount")}</TableHead>
                <TableHead>{t("irr.log.method")}</TableHead>
                <TableHead>{t("irr.log.tube")}</TableHead>
                <TableHead className="text-right">{t("common.actions")}</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {logs.map((l) => (
                <TableRow key={l.id}>
                  <TableCell className="whitespace-nowrap">{d(l.irrigated_on)}</TableCell>
                  <TableCell className="font-bold">{n(l.amount_mm, 1)}</TableCell>
                  <TableCell>
                    {t(`irr.method.${l.method}`)}
                    {l.source === "advice_followed" ? <Badge variant="lime" className="ml-2">brihi</Badge> : null}
                  </TableCell>
                  <TableCell>{num(l.tube_level_before_mm) === null ? "—" : n(l.tube_level_before_mm, 0)}</TableCell>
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
