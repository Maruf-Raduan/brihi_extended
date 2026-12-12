"use client";

import { useState } from "react";
import { Cloud, CloudDrizzle, CloudFog, CloudLightning, CloudRain, CloudSun, Droplets, Sun, TriangleAlert, Wind } from "lucide-react";

import { ErrorState } from "@/components/app/states";
import { Alert, AlertDescription } from "@/components/ui/alert";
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

export function WeatherCard({ lands }: { lands: Land[] }) {
  const { t, n, lang } = useI18n();
  const [chosen, setChosen] = useState(lands[0].id);
  const land = lands.find((l) => l.id === chosen) ?? lands[0];
  const weather = useResource(() => api.landWeather(land.id), land.id);

  const weekday = (date: string, i: number) =>
    i === 0 ? t("weather.today") : new Intl.DateTimeFormat(lang === "bn" ? "bn-BD" : "en-GB", { weekday: "short", day: "numeric" }).format(new Date(`${date}T00:00`));
  const degrees = (v: number) => `${n(v, 0)}°`;

  // each kind of warning once, on the first day it happens
  const coming = new Map<WeatherWarning, number>();
  weather.data?.days.forEach((day, i) => day.warnings.forEach((w) => (coming.has(w) ? null : coming.set(w, i))));

  return (
    <Card>
      <CardHeader className="flex-row flex-wrap items-center justify-between gap-2">
        <CardTitle>{t("weather.title")}</CardTitle>
        {lands.length > 1 ? (
          <select aria-label={t("chat.land")} className="h-9 rounded-xl border border-input bg-background px-2 text-sm" value={land.id} onChange={(e) => setChosen(e.target.value)}>
            {lands.map((l) => (
              <option key={l.id} value={l.id}>
                {l.name}
              </option>
            ))}
          </select>
        ) : (
          <span className="text-sm text-muted-foreground">{land.name}</span>
        )}
      </CardHeader>
      <CardContent className="grid gap-4">
        {weather.error ? (
          <ErrorState error={weather.error} onRetry={() => void weather.reload()} />
        ) : !weather.data ? (
          <Skeleton className="h-48 w-full" />
        ) : (
          <>
            {(() => {
              const { now } = weather.data;
              const [Icon, name] = sky(now.code);
              return (
                <div className="flex flex-wrap items-center gap-x-6 gap-y-2">
                  <Icon aria-hidden className="size-14 text-primary" />
                  <div>
                    <p className="text-4xl font-extrabold">{degrees(now.temperature)}</p>
                    <p className="text-sm text-muted-foreground">{t(`weather.sky.${name}`)}</p>
                  </div>
                  <p className="flex items-center gap-1.5 text-sm">
                    <Droplets aria-hidden className="size-4" /> {t("weather.humidity")} {n(now.humidity, 0)}%
                  </p>
                  <p className="flex items-center gap-1.5 text-sm">
                    <Wind aria-hidden className="size-4" /> {t("weather.wind")} {n(now.wind_kmh, 0)} {t("weather.kmh")}
                  </p>
                </div>
              );
            })()}

            {[...coming].map(([warning, i]) => (
              <Alert key={warning} variant={warning === "storm" || warning === "heavy_rain" ? "destructive" : "warning"}>
                <TriangleAlert />
                <AlertDescription>
                  <b>
                    {weekday(weather.data!.days[i].date, i)}: {t(`weather.warn.${warning}`)}
                  </b>{" "}
                  {t(`weather.tip.${warning}`)}
                </AlertDescription>
              </Alert>
            ))}

            <ol className="flex gap-2 overflow-x-auto pb-1">
              {weather.data.days.map((day, i) => {
                const [Icon, name] = sky(day.code);
                return (
                  <li key={day.date} className="grid min-w-24 flex-1 justify-items-center gap-1 rounded-2xl bg-muted p-2 text-center text-xs">
                    <span className="font-bold">{weekday(day.date, i)}</span>
                    <Icon aria-label={t(`weather.sky.${name}`)} className="size-7 text-primary" />
                    <span className="text-sm font-extrabold">
                      {degrees(day.t_max)} <span className="font-normal text-muted-foreground">{degrees(day.t_min)}</span>
                    </span>
                    <span>
                      {t("weather.rain")} {n(day.rain_chance, 0)}%
                    </span>
                    <span className="text-muted-foreground">
                      {n(day.rain_mm, 1)} {t("weather.mm")}
                    </span>
                    <span className="text-muted-foreground">
                      {t("weather.gust")} {n(day.gust_kmh, 0)}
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
