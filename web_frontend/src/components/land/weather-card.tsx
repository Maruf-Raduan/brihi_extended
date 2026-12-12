"use client";

import Link from "next/link";
import { ArrowRight, Cloud, CloudDrizzle, CloudFog, CloudLightning, CloudRain, CloudSun, Droplets, Sun, Thermometer, TriangleAlert, Umbrella, Wind } from "lucide-react";

import { ErrorState } from "@/components/app/states";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import * as api from "@/lib/endpoints";
import { useI18n } from "@/lib/i18n";
import type { Land, WeatherWarning } from "@/lib/types";
import { useResource } from "@/lib/use-resource";

/** WMO weather code to an icon and a name. */
function sky(code: number) {
  if (code >= 95) return [CloudLightning, "storm"] as const;
  if (code >= 80 || (code >= 61 && code <= 67)) return [CloudRain, "rain"] as const;
  if (code >= 51) return [CloudDrizzle, "drizzle"] as const;
  if (code >= 45) return [CloudFog, "fog"] as const;
  if (code === 3) return [Cloud, "cloudy"] as const;
  if (code >= 1) return [CloudSun, "partly"] as const;
  return [Sun, "clear"] as const;
}

const tint = (code: number) => (code === 0 || code === 1 || code === 2 ? "text-amber-500" : code >= 51 ? "text-sky-600" : "text-slate-400");

export function WeatherCard({ land }: { land: Land }) {
  const { t, n, lang } = useI18n();
  const weather = useResource(() => api.landWeather(land.id), land.id);

  const weekday = (date: string, i: number) =>
    i === 0 ? t("weather.today") : new Intl.DateTimeFormat(lang === "bn" ? "bn-BD" : "en-GB", { weekday: "short", day: "numeric" }).format(new Date(`${date}T00:00`));
  const degrees = (v: number) => `${n(v, 0)}°`;

  // each kind of warning once, on the first day it happens
  const coming = new Map<WeatherWarning, number>();
  weather.data?.days.forEach((day, i) => day.warnings.forEach((w) => (coming.has(w) ? null : coming.set(w, i))));
  const today = weather.data?.days[0];

  return (
    <Card className="gap-4">
      <CardHeader>
        <CardTitle className="text-lg">{t("weather.title")}</CardTitle>
        <p className="text-sm text-muted-foreground">{land.name}</p>
      </CardHeader>
      <CardContent className="grid min-w-0 gap-4">
        {weather.error ? (
          <ErrorState error={weather.error} onRetry={() => void weather.reload()} />
        ) : !weather.data || !today ? (
          <Skeleton className="h-64 w-full" />
        ) : (
          <>
            {(() => {
              const { now } = weather.data;
              const [Icon, name] = sky(now.code);
              const chips = [
                { icon: Droplets, text: `${t("weather.humidity")} ${n(now.humidity, 0)}%` },
                { icon: Wind, text: `${t("weather.wind")} ${n(now.wind_kmh, 0)} ${t("weather.kmh")}` },
                { icon: Umbrella, text: `${t("weather.rain")} ${n(today.rain_chance, 0)}%` },
                { icon: Thermometer, text: `${degrees(today.t_max)} / ${degrees(today.t_min)}` },
              ];
              return (
                <div className="grid gap-3 border-t pt-4">
                  <div className="flex items-center gap-4">
                    <Icon aria-hidden className={`size-16 ${tint(now.code)}`} />
                    <div>
                      <p className="text-5xl leading-none font-extrabold">{degrees(now.temperature)}</p>
                      <p className="mt-1 text-sm text-muted-foreground">{t(`weather.sky.${name}`)}</p>
                    </div>
                  </div>
                  <ul className="flex flex-wrap gap-2">
                    {chips.map(({ icon: Chip, text }) => (
                      <li key={text} className="flex items-center gap-1.5 rounded-full border bg-background px-3 py-1 text-xs font-medium">
                        <Chip aria-hidden className="size-3.5 text-sky-600" /> {text}
                      </li>
                    ))}
                  </ul>
                </div>
              );
            })()}

            {[...coming].map(([warning, i]) => {
              const bad = warning === "storm" || warning === "heavy_rain";
              return (
                <div key={warning} role="alert" className={`flex flex-wrap items-center gap-3 rounded-xl border px-4 py-3 ${bad ? "border-destructive/40 bg-destructive/10" : "border-gold/50 bg-gold-soft/60"}`}>
                  <TriangleAlert aria-hidden className={`size-6 shrink-0 ${bad ? "text-destructive" : "text-warning"}`} />
                  <p className="min-w-0 flex-1 text-sm">
                    <b className="block">
                      {weekday(weather.data!.days[i].date, i)}: {t(`weather.warn.${warning}`)}
                    </b>
                    {t(`weather.tip.${warning}`)}
                  </p>
                  <Link href="/chat" className="inline-flex min-h-10 items-center gap-1 text-sm font-bold text-warning hover:underline">
                    {t("dash.seeAdvice")} <ArrowRight aria-hidden className="size-4" />
                  </Link>
                </div>
              );
            })}

            <ol className="grid grid-flow-col auto-cols-[minmax(5.25rem,1fr)] gap-2 overflow-x-auto pb-1">
              {weather.data.days.map((day, i) => {
                const [Icon, name] = sky(day.code);
                return (
                  <li key={day.date} className="grid justify-items-center gap-1 rounded-xl border px-1 py-2.5 text-center text-xs">
                    <span className="font-bold">{weekday(day.date, i)}</span>
                    <Icon aria-hidden className={`size-7 ${tint(day.code)}`} />
                    <span className="text-sm font-extrabold">
                      {degrees(day.t_max)}/{degrees(day.t_min)}
                    </span>
                    <span className="text-muted-foreground">{t(`weather.sky.${name}`)}</span>
                    <span className="flex items-center gap-1 text-muted-foreground">
                      <Umbrella aria-hidden className="size-3" />
                      <span className="sr-only">{t("weather.rain")}</span>
                      {n(day.rain_chance, 0)}%
                    </span>
                  </li>
                );
              })}
            </ol>
            <p className="text-xs text-muted-foreground">{t("weather.source")}</p>
          </>
        )}
      </CardContent>
    </Card>
  );
}
