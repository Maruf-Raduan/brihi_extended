"use client";

import { CheckCircle2, Satellite, TriangleAlert } from "lucide-react";
import { useState } from "react";

import { EmptyState, ErrorState } from "@/components/app/states";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import * as api from "@/lib/endpoints";
import { useI18n } from "@/lib/i18n";
import type { FieldState, Land, SatellitePoint } from "@/lib/types";
import { useResource } from "@/lib/use-resource";
import { cn } from "@/lib/utils";

const W = 600;
const H = 220;
const PAD = 28;
const STATE_COLOR: Record<FieldState, string> = { water: "#2b7bbb", bare: "#b08968", some: "#c9a227", growing: "#7cb342", dense: "#1b5e20", falling: "#e07b24" };

function Dot({ state }: { state: FieldState }) {
  return <span aria-hidden className="size-3.5 shrink-0 rounded-full" style={{ background: STATE_COLOR[state] }} />;
}

const RISKS = ["flood", "waterlogging", "decline"] as const;

const LINES = [
  { key: "ndvi", color: "var(--color-primary)" },
  { key: "ndwi", color: "#2b7bbb" },
] as const;

/** Both indexes lie between -1 and 1; x is by date, so cloudy gaps stay visible as gaps in the dots. */
function Chart({ points, selected, onSelect }: { points: SatellitePoint[]; selected: number; onSelect: (i: number) => void }) {
  const { t, n, d } = useI18n();
  const times = points.map((p) => Date.parse(p.date));
  const first = times[0];
  const span = times[times.length - 1] - first || 1;
  const values = points.flatMap((p) => [p.ndvi, p.ndwi]);
  const low = Math.min(0, ...values);
  const high = Math.max(0.8, ...values);
  const x = (i: number) => PAD + ((times[i] - first) / span) * (W - PAD - 8);
  const y = (v: number) => 8 + ((high - v) / (high - low)) * (H - 32);

  return (
    <figure className="grid gap-2">
      <svg viewBox={`0 0 ${W} ${H}`} className="w-full" role="img" aria-label={t("sat.chart")}>
        {[low, 0, high].map((v, i) => (
          <g key={i}>
            <line x1={PAD} x2={W - 8} y1={y(v)} y2={y(v)} stroke="currentColor" opacity={0.15} />
            <text x={0} y={y(v) + 4} fontSize={11} fill="currentColor" opacity={0.7}>
              {n(v, 1)}
            </text>
          </g>
        ))}
        {LINES.map(({ key, color }) => (
          <g key={key} fill={color} stroke={color}>
            <polyline fill="none" strokeWidth={2} points={points.map((p, i) => `${x(i)},${y(p[key])}`).join(" ")} />
            {points.map((p, i) => (
              <circle key={p.date} cx={x(i)} cy={y(p[key])} r={i === selected ? 6 : 3.5} className="cursor-pointer" onClick={() => onSelect(i)}>
                <title>{`${d(p.date)}: ${n(p[key], 2)}`}</title>
              </circle>
            ))}
          </g>
        ))}
        <text x={PAD} y={H - 4} fontSize={11} fill="currentColor">
          {d(points[0].date)}
        </text>
        <text x={W - 8} y={H - 4} fontSize={11} fill="currentColor" textAnchor="end">
          {d(points[points.length - 1].date)}
        </text>
      </svg>
      <figcaption className="flex flex-wrap gap-4 text-xs">
        {LINES.map(({ key, color }) => (
          <span key={key} className="flex items-center gap-1.5">
            <span className="size-2.5 rounded-full" style={{ background: color }} /> {t(`sat.${key}`)}
          </span>
        ))}
      </figcaption>
    </figure>
  );
}

/** The picture is centred on the land, so the outline sits in the middle. */
function Picture({ src, caption, size }: { src: string; caption: string; size: number }) {
  return (
    <figure className="grid gap-1.5">
      <div className="relative aspect-square overflow-hidden rounded-xl border bg-muted">
        {/* eslint-disable-next-line @next/next/no-img-element -- rendered by the satellite service, nothing to optimise */}
        <img src={src} alt={caption} className="size-full object-cover" />
        <span className="absolute top-1/2 left-1/2 -translate-1/2 rounded-sm border-2 border-white shadow-[0_0_0_1px_black]" style={{ width: `${size}%`, height: `${size}%` }} />
      </div>
      <figcaption className="text-xs text-muted-foreground">{caption}</figcaption>
    </figure>
  );
}

export function SatelliteTab({ land }: { land: Land }) {
  const { t, n, d } = useI18n();
  const sat = useResource(() => api.satellite(land.id), land.id);
  const [picked, setPicked] = useState<number | null>(null);

  if (sat.error) return <ErrorState error={sat.error} onRetry={() => void sat.reload()} />;
  if (!sat.data)
    return (
      <div className="grid gap-3">
        <p className="text-sm text-muted-foreground">{t("sat.loading")}</p>
        <Skeleton className="h-64 w-full" />
      </div>
    );
  const { points, periods, status, side_m, context_m, behind, inspect } = sat.data;
  if (points.length === 0) return <EmptyState title={t("sat.status.no_data")} icon={<Satellite className="size-6" />} />;
  const latest = points[points.length - 1];
  const index = picked ?? points.length - 1;
  const shown = points[index] ?? latest;

  return (
    <div className="grid gap-4">
      <Card>
        <CardContent className="grid gap-2">
          <p className="text-sm text-muted-foreground">
            {t("sat.latest")}: {d(latest.date)}
          </p>
          <h2 className="flex items-center gap-3 text-2xl font-extrabold">
            <Dot state={latest.state} /> {t(`sat.state.${latest.state}`)}
          </h2>
          <p className="text-sm">{t(`sat.meaning.${latest.state}`)}</p>
          {behind ? <p className="text-sm font-semibold text-destructive">{t("health.behind.advice")}</p> : null}
          {inspect === null ? null : (
            <p className={cn("flex items-center gap-2 font-bold", inspect ? "text-destructive" : "text-primary")}>
              {inspect ? <TriangleAlert className="size-5" /> : <CheckCircle2 className="size-5" />} {t(inspect ? "health.inspect" : "health.fine")}
            </p>
          )}
        </CardContent>
      </Card>
      {status === "old" ? (
        <Alert role="note">
          <AlertDescription>
            <p>{t("sat.status.old")}</p>
          </AlertDescription>
        </Alert>
      ) : null}
      <Card>
        <CardHeader>
          <CardTitle>
            <h2>
              {t("sat.riskTitle")}: {d(shown.date)}
            </h2>
          </CardTitle>
        </CardHeader>
        <CardContent>
          <ul className="grid gap-3" aria-live="polite">
            {RISKS.map((risk) => {
              const found = shown.risks.includes(risk);
              return (
                <li key={risk} className={cn("flex gap-3 rounded-xl border p-3", found ? "border-destructive bg-destructive/10" : "")}>
                  {found ? <TriangleAlert className="size-5 shrink-0 text-destructive" /> : <CheckCircle2 className="size-5 shrink-0 text-primary" />}
                  <div className="grid gap-0.5">
                    <p className="font-semibold">
                      {t(`sat.risk.${risk}`)}: {t(found ? "sat.risk.found" : "sat.risk.none")}
                    </p>
                    {found ? <p className="text-sm">{t(`sat.risk.${risk}.advice`)}</p> : null}
                  </div>
                </li>
              );
            })}
          </ul>
        </CardContent>
      </Card>
      <Card>
        <CardHeader>
          <CardTitle>
            <h2>{t("sat.story")}</h2>
          </CardTitle>
        </CardHeader>
        <CardContent>
          <ol className="grid gap-1">
            {periods.map((period) => {
              const first = points.findIndex((p) => p.date === period.from);
              const last = points.findIndex((p) => p.date === period.to);
              const middle = Math.round((first + last) / 2);
              return (
                <li key={period.from}>
                  <button type="button" onClick={() => setPicked(middle)} aria-pressed={index >= first && index <= last} className="flex w-full items-center gap-3 rounded-lg px-3 py-2 text-left hover:bg-accent aria-pressed:bg-accent">
                    <Dot state={period.state} />
                    <span className="font-semibold">{t(`sat.state.${period.state}`)}</span>
                    <span className="ml-auto text-right text-sm text-muted-foreground">{period.from === period.to ? d(period.from) : `${d(period.from)} – ${d(period.to)}`}</span>
                  </button>
                </li>
              );
            })}
          </ol>
          <p className="mt-2 text-xs text-muted-foreground">{t("sat.storyHint")}</p>
        </CardContent>
      </Card>
      <Card>
        <CardHeader>
          <CardTitle>
            <h2>{t("sat.pictures")}</h2>
          </CardTitle>
        </CardHeader>
        <CardContent className="grid gap-3">
          <label className="flex flex-wrap items-center gap-2 text-sm font-semibold">
            {t("sat.date")}
            <select value={index} onChange={(e) => setPicked(Number(e.target.value))} className="h-9 rounded-lg border bg-card px-2">
              {points.map((p, i) => (
                <option key={p.date} value={i}>
                  {d(p.date)}
                </option>
              ))}
            </select>
          </label>
          <p className="flex items-center gap-2 font-bold">
            <Dot state={shown.state} /> {t(`sat.state.${shown.state}`)}
          </p>
          <div className="grid max-w-3xl gap-3 sm:grid-cols-2">
            <Picture src={shown.image} caption={t("sat.trueColor")} size={(side_m / context_m) * 100} />
            <Picture src={shown.ndvi_image} caption={t("sat.ndviColor")} size={(side_m / context_m) * 100} />
          </div>
        </CardContent>
      </Card>
      <details className="rounded-2xl border bg-card p-4">
        <summary className="cursor-pointer text-sm font-semibold">{t("sat.numbers")}</summary>
        <div className="mt-3">
          <Chart points={points} selected={index} onSelect={setPicked} />
        </div>
      </details>
      <p className="text-xs text-muted-foreground">
        {t("sat.caveat")} ({n(side_m, 0)} × {n(side_m, 0)} {t("sat.metre")})
      </p>
    </div>
  );
}
