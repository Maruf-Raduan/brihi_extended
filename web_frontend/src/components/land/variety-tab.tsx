"use client";

import { useState, type FormEvent } from "react";
import { AlertTriangle, ExternalLink, Loader2, Sprout } from "lucide-react";

import { Field } from "@/components/app/field";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import * as api from "@/lib/endpoints";
import { errorText, parseNum, todayISO } from "@/lib/helpers";
import { useI18n } from "@/lib/i18n";
import { cn } from "@/lib/utils";
import type { Land, Season, StressNeed, VarietyAdvice } from "@/lib/types";

const NEEDS: StressNeed[] = ["salinity", "drought", "flood", "cold", "tidal", "haor", "char"];

export function VarietyTab({ land }: { land: Land }) {
  const { t, n, lang, tx } = useI18n();
  const [season, setSeason] = useState<Season>("Boro");
  const [date, setDate] = useState(todayISO());
  const [needs, setNeeds] = useState<StressNeed[]>([]);
  const [maxDays, setMaxDays] = useState("");
  const [limit, setLimit] = useState("5");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<VarietyAdvice | null>(null);

  function toggle(k: StressNeed) {
    setNeeds((cur) => (cur.includes(k) ? cur.filter((x) => x !== k) : [...cur, k]));
  }

  async function run(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    const md = parseNum(maxDays);
    const lm = parseNum(limit);
    try {
      setResult(
        await api.varietyAdvice(land.id, {
          season,
          on: date,
          needs,
          max_duration_days: md === null || Number.isNaN(md) ? null : md,
          limit: lm === null || Number.isNaN(lm) ? 5 : Math.min(20, Math.max(1, lm)),
        }),
      );
    } catch (err) {
      setResult(null);
      setError(errorText(err, t("common.networkError"), t("common.somethingWrong")));
    } finally {
      setBusy(false);
    }
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-lg">{t("var.title")}</CardTitle>
        <CardDescription>{t("var.sub")}</CardDescription>
      </CardHeader>
      <CardContent className="grid gap-5">
        <form onSubmit={run} className="grid gap-4 sm:grid-cols-2" noValidate>
          <Field id="va-season" label={t("common.season")}>
            <Select value={season} onValueChange={(v) => setSeason(v as Season)}>
              <SelectTrigger id="va-season">
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                {(["Aus", "Aman", "Boro"] as const).map((s) => (
                  <SelectItem key={s} value={s}>
                    {t(`season.${s}`)} — {t(`season.${s}.hint`)}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </Field>
          <Field id="va-date" label={t("var.date")}>
            <Input id="va-date" type="date" value={date} onChange={(e) => setDate(e.target.value)} />
          </Field>
          <fieldset className="sm:col-span-2">
            <legend className="mb-2 text-sm font-bold">{t("var.needs")}</legend>
            <div className="flex flex-wrap gap-2">
              {NEEDS.map((k) => {
                const on = needs.includes(k);
                return (
                  <button
                    key={k}
                    type="button"
                    aria-pressed={on}
                    onClick={() => toggle(k)}
                    className={cn(
                      "rounded-full border px-3.5 py-1.5 text-sm font-semibold transition-colors focus-visible:ring-[3px] focus-visible:ring-ring/50 focus-visible:outline-none",
                      on ? "border-primary bg-primary text-primary-foreground" : "bg-card hover:bg-accent",
                    )}
                  >
                    {t(`var.need.${k}`)}
                  </button>
                );
              })}
            </div>
          </fieldset>
          <Field id="va-max" label={t("var.maxDays")} optional optionalLabel={t("common.optional")}>
            <Input id="va-max" inputMode="numeric" value={maxDays} onChange={(e) => setMaxDays(e.target.value)} placeholder="145" />
          </Field>
          <Field id="va-limit" label={t("var.limit")}>
            <Input id="va-limit" inputMode="numeric" value={limit} onChange={(e) => setLimit(e.target.value)} />
          </Field>
          <div className="sm:col-span-2">
            <Button type="submit" size="lg" disabled={busy || !date} className="w-full sm:w-auto">
              {busy ? <Loader2 className="animate-spin" /> : <Sprout />} {t("var.get")}
            </Button>
          </div>
        </form>

        {error ? (
          <Alert variant="destructive">
            <AlertTriangle />
            <AlertDescription>{error}</AlertDescription>
          </Alert>
        ) : null}

        {result ? (
          <div className="grid gap-4" aria-live="polite">
            {!land.land_type ? (
              <Alert variant="warning">
                <AlertTriangle />
                <AlertDescription>{t("var.noLandType")}</AlertDescription>
              </Alert>
            ) : null}
            <p className="text-sm font-semibold text-muted-foreground">{t("var.candidates", { n: n(result.candidates, 0) })}</p>

            {result.recommended.length === 0 ? (
              <Alert variant="info">
                <AlertDescription>{t("var.none")}</AlertDescription>
              </Alert>
            ) : (
              <ol className="grid gap-3">
                {result.recommended.map((v, i) => (
                  <li key={v.variety_id} className="rounded-2xl border bg-card p-4">
                    <div className="flex flex-wrap items-start justify-between gap-3">
                      <div className="flex items-center gap-3">
                        <span className="grid size-9 place-items-center rounded-full bg-primary text-sm font-extrabold text-primary-foreground">{n(i + 1, 0)}</span>
                        <div>
                          <h3 className="text-lg leading-tight font-extrabold">{lang === "bn" && v.name_bn ? v.name_bn : v.name}</h3>
                          {lang === "bn" && v.name_bn ? <p className="text-xs text-muted-foreground">{v.name}</p> : v.name_bn ? <p className="font-bn text-xs text-muted-foreground">{v.name_bn}</p> : null}
                        </div>
                      </div>
                      <div className="flex flex-wrap gap-2">
                        {v.yield_t_ha !== null ? (
                          <Badge variant="success">
                            {t("var.yield")}: {n(v.yield_t_ha, 2)} {t("unit.tHa")}
                          </Badge>
                        ) : null}
                        {v.maturity_days !== null ? (
                          <Badge variant="secondary">
                            {t("var.duration")}: {n(v.maturity_days, 0)} {t("unit.days")}
                          </Badge>
                        ) : null}
                      </div>
                    </div>
                    <dl className="mt-3 grid gap-x-6 gap-y-1 text-sm sm:grid-cols-2">
                      <div>
                        <dt className="text-xs font-semibold text-muted-foreground">{t("var.window")}</dt>
                        <dd>{v.transplanting_window ?? "—"}</dd>
                      </div>
                      <div>
                        <dt className="text-xs font-semibold text-muted-foreground">{t("var.seedling")}</dt>
                        <dd>{v.seedling_age ?? "—"}</dd>
                      </div>
                    </dl>
                    <p className="mt-2 text-xs">
                      <Badge variant={v.window_status === "no_window_data" ? "warning" : "lime"}>{tx(`var.window.${v.window_status}`, v.window_status)}</Badge>
                    </p>
                    {v.reasons.length > 0 ? (
                      <details className="mt-2 text-sm">
                        <summary className="cursor-pointer font-bold">{t("var.reasons")}</summary>
                        <ul className="mt-1 list-disc space-y-0.5 pl-5 text-muted-foreground">
                          {v.reasons.map((r) => (
                            <li key={r}>{r}</li>
                          ))}
                        </ul>
                      </details>
                    ) : null}
                    {v.source_url ? (
                      <a href={v.source_url} target="_blank" rel="noreferrer noopener" className="mt-2 inline-flex items-center gap-1 text-xs font-bold text-primary hover:underline">
                        {t("var.fromBrri")} <ExternalLink className="size-3" />
                      </a>
                    ) : null}
                  </li>
                ))}
              </ol>
            )}

            {Object.values(result.excluded_counts).some((c) => c > 0) ? (
              <details className="rounded-xl border bg-muted/40 p-3 text-sm">
                <summary className="cursor-pointer font-bold">{t("var.excluded")}</summary>
                <ul className="mt-2 grid gap-1 sm:grid-cols-2">
                  {Object.entries(result.excluded_counts)
                    .filter(([, c]) => c > 0)
                    .map(([k, c]) => (
                      <li key={k} className="flex justify-between gap-3 text-muted-foreground">
                        <span>{tx(`var.excl.${k}`, k)}</span>
                        <b className="text-foreground">{n(c, 0)}</b>
                      </li>
                    ))}
                </ul>
              </details>
            ) : null}

            {result.notes.length > 0 ? (
              <ul className="list-disc space-y-1 pl-5 text-xs text-muted-foreground">
                {result.notes.map((x) => (
                  <li key={x}>{x}</li>
                ))}
              </ul>
            ) : null}
          </div>
        ) : null}
      </CardContent>
    </Card>
  );
}
