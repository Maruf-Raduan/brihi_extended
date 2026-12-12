"use client";

import { CalendarDays } from "lucide-react";

import { EmptyState, ErrorState } from "@/components/app/states";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import * as api from "@/lib/endpoints";
import { todayISO } from "@/lib/helpers";
import { useI18n } from "@/lib/i18n";
import { varietyLabel } from "@/lib/land-data";
import type { CalendarEvent, Land } from "@/lib/types";
import { useResource } from "@/lib/use-resource";

const GROUPS = ["thisWeek", "later", "undated", "past"] as const;
type Group = (typeof GROUPS)[number];

/** ISO dates compare correctly as strings. "This week" is today and the next 6 days. */
function groupOf(e: CalendarEvent): Group {
  if (!e.date_from) return "undated";
  if ((e.date_to ?? e.date_from) < todayISO()) return "past";
  return e.date_from <= todayISO(6) ? "thisWeek" : "later";
}

export function CalendarTab({ land, goToCrops, goToIrrigation, goToFertilizer }: { land: Land; goToCrops: () => void; goToIrrigation: () => void; goToFertilizer: () => void }) {
  const { t, n, d, tx, lang } = useI18n();
  const cal = useResource(() => api.cropCalendar(land.id, todayISO()), land.id);

  if (cal.error) {
    const code = cal.error.message;
    const known = tx(`cal.err.${code}`, "");
    return known ? (
      <EmptyState title={known} action={<Button onClick={goToCrops}>{t("lands.detail.crops")}</Button>} />
    ) : (
      <ErrorState error={cal.error} onRetry={() => void cal.reload()} />
    );
  }
  if (!cal.data) return <Skeleton className="h-64 w-full" />;
  const { cycle, crop_day, events, notes } = cal.data;
  if (!cycle) return <EmptyState title={t("cal.noCycle")} icon={<CalendarDays className="size-6" />} action={<Button onClick={goToCrops}>{t("lands.detail.crops")}</Button>} />;

  const when = (e: CalendarEvent) => (!e.date_from ? t("cal.noDate") : e.date_to && e.date_to !== e.date_from ? `${d(e.date_from)} – ${d(e.date_to)}` : d(e.date_from));

  return (
    <div className="grid gap-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="text-sm font-semibold text-muted-foreground">
          {t(`season.${cycle.season}`)}
          {cycle.variety_name ? ` · ${varietyLabel({ variety_name: cycle.variety_name, variety_name_bn: cycle.variety_name_bn }, lang)}` : ""}
          {crop_day === null ? "" : ` · ${t("cal.cropDay")} ${n(crop_day, 0)}`}
        </p>
        <Button variant="outline" size="sm" onClick={goToIrrigation}>
          {t("cal.todayIrrigation")}
        </Button>
      </div>

      {notes.map((note) => (
        <Alert key={note} role="note">
          <AlertDescription>
            <p>{t(`cal.note.${note}`)}</p>
            <Button size="sm" variant="outline" onClick={goToFertilizer}>
              {t("lands.detail.fertilizer")}
            </Button>
          </AlertDescription>
        </Alert>
      ))}

      {GROUPS.map((group) => {
        const items = events.filter((e) => groupOf(e) === group);
        if (items.length === 0) return null;
        return (
          <Card key={group} className={group === "past" ? "opacity-70" : undefined}>
            <CardHeader>
              <CardTitle>
                <h2>{t(`cal.group.${group}`)}</h2>
              </CardTitle>
            </CardHeader>
            <CardContent>
              <ul className="grid gap-4">
                {items.map((e) => (
                  <li key={e.key} className="grid gap-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-bold">{t(`cal.event.${e.key}`)}</span>
                      {e.estimated ? <Badge variant="warning">{t("cal.estimated")}</Badge> : null}
                    </div>
                    <p className="text-sm font-semibold">{when(e)}</p>
                    {e.products.map((p) => (
                      <p key={p.product} className="text-sm">
                        {tx(`cal.product.${p.product}`, p.product)}: {p.kg_min === p.kg_max ? n(p.kg_max, 2) : `${n(p.kg_min, 2)}–${n(p.kg_max, 2)}`} {t("cal.kg")}
                      </p>
                    ))}
                    {e.notes.map((note) => (
                      <p key={note} className="text-xs text-muted-foreground">
                        {t(`cal.note.${note}`)}
                      </p>
                    ))}
                    {e.source_page ? <p className="text-xs text-muted-foreground">{t(`cal.source.${e.source_page === "72" ? "frg" : "awd"}`)}</p> : null}
                  </li>
                ))}
              </ul>
            </CardContent>
          </Card>
        );
      })}
    </div>
  );
}
