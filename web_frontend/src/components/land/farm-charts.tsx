"use client";

import { CartesianGrid, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { useI18n } from "@/lib/i18n";
import type { FarmCategory, FarmForecast, FarmSeason } from "@/lib/types";
import { cn } from "@/lib/utils";

const SHOWN = 6; // seasons on the chart; older ones stay in the table
// two series, checked for colour-blind separation on both surfaces
const COST = "bg-[#2a78d6] dark:bg-[#3987e5]";

function Keys({ items }: { items: [string, string][] }) {
  return (
    <div className="flex flex-wrap gap-4 text-xs">
      {items.map(([color, label]) => (
        <span key={label} className="flex items-center gap-1.5">
          <span aria-hidden className={cn("size-2.5 rounded-sm", color)} /> {label}
        </span>
      ))}
    </div>
  );
}

export function FarmCharts({ seasons, categories }: { seasons: FarmSeason[]; categories: FarmCategory[] }) {
  const { t, n } = useI18n();
  const money = (v: number) => `৳${n(v, 0)}`;
  const year = (y: number) => n(y, 0).replace(/,/g, "");
  const name = (s: FarmSeason) => `${t(`farm.season.${s.season}`)} ${year(s.year)}`;

  const spent = seasons.filter((s) => s.cost !== null || s.revenue !== null).slice(0, SHOWN).reverse(); // oldest first
  if (spent.length === 0) return null;

  const latest = seasons.find((s) => s.cost !== null);
  const prior = latest ? seasons.find((s) => s.season === latest.season && s.year === latest.year - 1 && s.cost !== null) : undefined;
  const compared = [prior, latest].filter((s): s is FarmSeason => Boolean(s));
  const used = latest
    ? categories.filter((c) => compared.some((s) => s.by_category[c])).sort((a, b) => (latest.by_category[b] ?? 0) - (latest.by_category[a] ?? 0))
    : [];
  const widest = Math.max(...compared.flatMap((s) => used.map((c) => s.by_category[c] ?? 0)), 1);

  return (
    <div className="grid gap-4 lg:grid-cols-2">
      <Card>
        <CardHeader>
          <CardTitle>{t("farm.chart.money")}</CardTitle>
        </CardHeader>
        <CardContent className="grid gap-3">
          <div className="h-64 w-full text-xs [--cost:#2a78d6] [--sales:#eb6834] dark:[--cost:#3987e5] dark:[--sales:#d95926]">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={spent.map((s) => ({ name: name(s), cost: s.cost, sales: s.revenue }))} margin={{ top: 8, right: 16, left: 0, bottom: 0 }}>
                <CartesianGrid vertical={false} stroke="currentColor" strokeOpacity={0.12} />
                <XAxis dataKey="name" tickLine={false} tick={{ fill: "currentColor" }} padding={{ left: 24, right: 24 }} />
                <YAxis width={44} tickLine={false} axisLine={false} tick={{ fill: "currentColor" }} tickFormatter={(v: number) => `${n(v / 1000, 0)}k`} />
                <Tooltip formatter={(v) => money(Number(v))} contentStyle={{ background: "var(--color-card)", borderColor: "var(--color-border)", borderRadius: 12 }} />
                <Legend formatter={(label: string) => <span className="text-foreground">{label}</span>} />
                {(
                  [
                    ["cost", t("farm.cost")],
                    ["sales", t("farm.revenue")],
                  ] as const
                ).map(([key, label]) => (
                  <Line key={key} type="monotone" dataKey={key} name={label} stroke={`var(--${key})`} strokeWidth={2} dot={{ r: 4, fill: `var(--${key})` }} activeDot={{ r: 6 }} animationDuration={1200} />
                ))}
              </LineChart>
            </ResponsiveContainer>
          </div>
        </CardContent>
      </Card>

      {latest && used.length > 0 ? (
        <Card>
          <CardHeader>
            <CardTitle>
              {t("farm.chart.where")}: {name(latest)}
            </CardTitle>
          </CardHeader>
          <CardContent className="grid gap-2">
            {prior ? <Keys items={[[COST, name(latest)], ["bg-muted-foreground/40", name(prior)]]} /> : null}
            {used.map((c) => (
              <div key={c} className="grid grid-cols-[6.5rem_1fr] items-center gap-2 text-xs">
                <span>{t(`farm.cat.${c}`)}</span>
                <span className="grid gap-0.5">
                  {[latest, prior].map((s) =>
                    s ? (
                      <span key={s.year} className="flex items-center gap-2" title={`${name(s)}: ${money(s.by_category[c] ?? 0)}`}>
                        <span className={cn("h-3 rounded-r", s === latest ? COST : "bg-muted-foreground/40")} style={{ width: `${((s.by_category[c] ?? 0) / widest) * 70}%` }} />
                        {money(s.by_category[c] ?? 0)}
                      </span>
                    ) : null,
                  )}
                </span>
              </div>
            ))}
            {prior ? <p className="text-xs text-muted-foreground">{t("farm.prices")}</p> : null}
          </CardContent>
        </Card>
      ) : null}
    </div>
  );
}

/** Low to high as a band, with the expected value and the farmer's own average marked on it. */
export function RangeBar({ estimate }: { estimate: FarmForecast }) {
  const { t, n } = useI18n();
  const { low, expected, high } = estimate.total;
  const own = estimate.own_average;
  const max = Math.max(high, own ?? 0) * 1.1;
  const at = (v: number) => `${(v / max) * 100}%`;
  return (
    <div className="grid gap-2" role="img" aria-label={`${t("farm.low")} ৳${n(low, 0)}, ${t("farm.expected")} ৳${n(expected, 0)}, ${t("farm.high")} ৳${n(high, 0)}`}>
      <div className="relative h-6 rounded bg-muted">
        <span className={cn("absolute inset-y-1 rounded opacity-40", COST)} style={{ left: at(low), width: at(high - low) }} />
        <span className={cn("absolute inset-y-0 w-1 rounded", COST)} style={{ left: at(expected) }} />
        {own !== null ? <span className="absolute inset-y-0 w-1 rounded bg-foreground" style={{ left: at(own) }} /> : null}
      </div>
      <Keys items={own !== null ? [[COST, t("farm.expected")], ["bg-foreground", t("farm.ownAverage")]] : [[COST, t("farm.expected")]]} />
    </div>
  );
}
