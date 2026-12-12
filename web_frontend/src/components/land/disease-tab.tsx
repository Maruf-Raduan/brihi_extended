"use client";

import { useState } from "react";
import { Footprints } from "lucide-react";

import { ErrorState } from "@/components/app/states";
import { FieldMap, ScoutWalk } from "@/components/land/scout-walk";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import * as api from "@/lib/endpoints";
import { todayISO } from "@/lib/helpers";
import { useI18n } from "@/lib/i18n";
import type { DiseaseReport, Land } from "@/lib/types";
import { useResource } from "@/lib/use-resource";

export function DiseaseTab({ land }: { land: Land }) {
  const { lang, t, d } = useI18n();
  const history = useResource(() => api.diseaseReports(land.id), land.id);
  const field = useResource(() => api.satellite(land.id), land.id); // only a nudge: the walk works without it
  const [walk, setWalk] = useState<{ parent: string | null } | null>(null);

  if (history.error) return <ErrorState error={history.error} onRetry={() => void history.reload()} />;
  if (!history.data) return <Skeleton className="h-64 w-full" />;
  const answered = new Set(history.data.map((r) => r.parent_id));

  return (
    <div className="grid gap-4">
      {field.data?.inspect ? (
        <Alert variant="destructive">
          <AlertDescription>{t("leaf.satellite")}</AlertDescription>
        </Alert>
      ) : null}

      {walk ? (
        <ScoutWalk
          key={walk.parent ?? "new"}
          landId={land.id}
          parentId={walk.parent}
          onDone={async () => {
            await history.reload();
            setWalk(null);
          }}
          onCancel={() => setWalk(null)}
        />
      ) : (
        <div className="grid gap-2">
          <p className="text-sm text-muted-foreground">{t("leaf.intro")}</p>
          <Button className="w-fit" onClick={() => setWalk({ parent: null })}>
            <Footprints /> {t("leaf.walk.start")}
          </Button>
        </div>
      )}

      {history.data.map((r: DiseaseReport) => {
        const waiting = r.follow_up_on !== null && !answered.has(r.id);
        return (
          <Card key={r.id}>
            <CardContent className="flex flex-col gap-4 sm:flex-row">
              <div className="grid content-start gap-2 sm:w-44">
                {r.image ? (
                  // eslint-disable-next-line @next/next/no-img-element -- a data URL from our own API
                  <img src={r.image} alt={t("leaf.photo")} className="h-44 w-full rounded-xl object-cover" />
                ) : null}
                {r.spots ? <FieldMap spots={r.spots} small /> : null}
              </div>
              <div className="grid min-w-0 flex-1 content-start gap-2">
                <div className="flex flex-wrap items-center gap-2">
                  <h2 className="text-lg font-extrabold">{t(`leaf.disease.${r.disease}`)}</h2>
                  {r.image ? <Badge variant={r.confidence === "high" ? "secondary" : "warning"}>{t(`leaf.confidence.${r.confidence}`)}</Badge> : null}
                  <span className="text-xs text-muted-foreground">{d(r.created_at, true)}</span>
                </div>
                {r.change ? <p className="text-sm font-bold">{t(`leaf.change.${r.change}`)}</p> : null}
                {r.spread ? <p className="text-sm">{t(`leaf.spread.${r.spread}`)}</p> : null}
                {r.seen ? <p className="text-sm">{r.seen}</p> : null}
                {r.disease === "unsure" && r.sign === "bug" ? <p className="text-sm font-semibold">{t("leaf.pest")}</p> : null}
                {r.advice ? (
                  <div className="grid gap-1 text-sm">
                    <h3 className="font-bold">{t("leaf.advice")}</h3>
                    <ul className="list-disc space-y-1 pl-5">
                      {r.advice[lang].map((step) => (
                        <li key={step}>{step}</li>
                      ))}
                    </ul>
                    <a href={r.advice.url} target="_blank" rel="noreferrer" className="w-fit text-xs text-muted-foreground underline">
                      {t("leaf.source")} {r.advice.page}
                    </a>
                  </div>
                ) : null}
                <p className="text-sm font-semibold">{t(`leaf.action.${r.action}`)}</p>
                {waiting && r.follow_up_on ? (
                  <>
                    <p className={`text-sm ${r.follow_up_on <= todayISO() ? "font-bold text-destructive" : "text-muted-foreground"}`}>
                      {t("leaf.followOn")} {d(r.follow_up_on)}
                    </p>
                    <Button variant="outline" size="sm" className="w-fit" onClick={() => setWalk({ parent: r.id })}>
                      <Footprints /> {t("leaf.follow")}
                    </Button>
                  </>
                ) : null}
              </div>
            </CardContent>
          </Card>
        );
      })}

      <p className="text-xs text-muted-foreground">{t("leaf.note")}</p>
    </div>
  );
}
