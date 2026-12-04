"use client";

import { useI18n } from "@/lib/i18n";
import type { ReplayDay } from "@/lib/types";

/** Small dependency-free SVG chart: water store per day, trigger level (dashed) and irrigation (bars). */
export function WaterChart({ days, triggerMm }: { days: ReplayDay[]; triggerMm: number }) {
  const { t, n, d } = useI18n();
  if (days.length < 2) return null;

  const W = 640;
  const H = 220;
  const pad = { l: 44, r: 12, t: 14, b: 28 };
  const vals = days.flatMap((x) => [x.s_end, x.s_provisional]).concat([triggerMm, 0]);
  const lo = Math.floor((Math.min(...vals) - 5) / 10) * 10;
  const hi = Math.ceil((Math.max(...vals) + 5) / 10) * 10;
  const x = (i: number) => pad.l + (i * (W - pad.l - pad.r)) / (days.length - 1);
  const y = (v: number) => pad.t + ((hi - v) * (H - pad.t - pad.b)) / (hi - lo || 1);

  const line = days.map((p, i) => `${i === 0 ? "M" : "L"}${x(i).toFixed(1)},${y(p.s_end).toFixed(1)}`).join(" ");
  const span = hi - lo || 1;
  const step = [10, 20, 25, 50, 100, 200, 500].find((st) => span / st <= 6) ?? 1000;
  const first = Math.ceil(lo / step) * step;
  const ticks = Array.from({ length: Math.floor((hi - first) / step) + 1 }, (_, i) => first + i * step);
  const bw = Math.max(4, (W - pad.l - pad.r) / days.length / 2.2);

  return (
    <figure className="w-full">
      <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label={t("irr.chart")} className="h-auto w-full">
        {ticks.map((v) => (
          <g key={v}>
            <line x1={pad.l} x2={W - pad.r} y1={y(v)} y2={y(v)} stroke="var(--border)" strokeWidth={v === 0 ? 1.5 : 1} />
            <text x={pad.l - 6} y={y(v) + 4} textAnchor="end" fontSize="11" fill="var(--muted-foreground)">
              {n(v, 0)}
            </text>
          </g>
        ))}
        {days.map((p, i) =>
          p.irrigation_mm > 0 ? (
            <rect key={`b${p.date}`} x={x(i) - bw / 2} y={y(Math.min(p.s_end, hi))} width={bw} height={Math.max(0, y(p.s_end - p.irrigation_mm) - y(p.s_end))} fill="var(--gold)" opacity="0.85" rx="2" />
          ) : null,
        )}
        <line x1={pad.l} x2={W - pad.r} y1={y(triggerMm)} y2={y(triggerMm)} stroke="var(--destructive)" strokeWidth="1.5" strokeDasharray="6 4" />
        <path d={line} fill="none" stroke="var(--primary)" strokeWidth="2.5" strokeLinejoin="round" strokeLinecap="round" />
        {days.map((p, i) => (
          <circle key={p.date} cx={x(i)} cy={y(p.s_end)} r="3.2" fill="var(--card)" stroke="var(--primary)" strokeWidth="2">
            <title>{`${d(p.date)}: ${n(p.s_end, 1)} ${t("unit.mm")}`}</title>
          </circle>
        ))}
        {[0, Math.floor((days.length - 1) / 2), days.length - 1].map((i) => (
          <text key={i} x={x(i)} y={H - 8} textAnchor={i === 0 ? "start" : i === days.length - 1 ? "end" : "middle"} fontSize="11" fill="var(--muted-foreground)">
            {d(days[i].date)}
          </text>
        ))}
      </svg>
      <figcaption className="mt-2 flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-muted-foreground">
        <span className="inline-flex items-center gap-1.5">
          <span className="h-0.5 w-5 rounded bg-primary" /> {t("irr.chart.store")}
        </span>
        <span className="inline-flex items-center gap-1.5">
          <span className="w-5 border-t-2 border-dashed border-destructive" /> {t("irr.chart.trigger")} ({n(triggerMm, 1)} {t("unit.mm")})
        </span>
        <span className="inline-flex items-center gap-1.5">
          <span className="size-2.5 rounded-sm bg-gold" /> {t("irr.chart.irrigated")}
        </span>
      </figcaption>
      <p className="sr-only">{t("irr.chartDesc")}</p>
    </figure>
  );
}
