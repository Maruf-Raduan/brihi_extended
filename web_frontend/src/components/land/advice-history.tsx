"use client";

import { useState } from "react";

import { ErrorState } from "@/components/app/states";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import * as api from "@/lib/endpoints";
import { useI18n } from "@/lib/i18n";
import { useResource } from "@/lib/use-resource";
import type { AdviceRecord } from "@/lib/types";

/** One-line human summary of a stored advice record. */
export function AdviceSummary({ record }: { record: AdviceRecord }) {
  const { t, n } = useI18n();
  const o = record.output as Record<string, unknown>;
  if (record.kind === "irrigation") {
    return <>{o.irrigate ? t("hist.summary.irrigate", { mm: n(Number(o.irrigation_mm), 0) }) : t("hist.summary.noIrrigate")}</>;
  }
  if (record.kind === "fertilizer") {
    const opts = Array.isArray(o.options) ? o.options.length : 0;
    return <>{t("hist.summary.fert", { n: n(opts, 0), method: t(`fert.method.${o.method === "soil_test" ? "soil_test" : "zone_pattern"}`) })}</>;
  }
  const rec = Array.isArray(o.recommended) ? o.recommended.length : 0;
  return <>{t("hist.summary.variety", { n: n(rec, 0), season: t(`season.${(o.season as "Aus" | "Aman" | "Boro") ?? "Boro"}`) })}</>;
}

const KINDS = ["all", "irrigation", "fertilizer", "variety"] as const;

export function AdviceHistoryTab({ landId }: { landId: string }) {
  const { t, d } = useI18n();
  const [kind, setKind] = useState<(typeof KINDS)[number]>("all");
  const records = useResource(() => api.adviceHistory(landId, kind === "all" ? undefined : kind, 30), `${landId}:${kind}`);

  return (
    <div className="grid gap-4">
      <div className="flex flex-wrap gap-2" role="group" aria-label={t("hist.title")}>
        {KINDS.map((k) => (
          <Button key={k} size="sm" variant={kind === k ? "default" : "outline"} onClick={() => setKind(k)} aria-pressed={kind === k}>
            {k === "all" ? t("hist.filter.all") : t(`hist.kind.${k}`)}
          </Button>
        ))}
      </div>
      {records.error ? (
        <ErrorState error={records.error} onRetry={() => void records.reload()} />
      ) : records.loading && !records.data ? (
        <p className="text-sm text-muted-foreground">{t("common.loading")}</p>
      ) : (records.data ?? []).length === 0 ? (
        <p className="text-sm text-muted-foreground">{t("hist.empty")}</p>
      ) : (
        <div className="grid gap-3">
          {(records.data ?? []).map((r) => (
            <Card key={r.id} className="gap-2 py-4">
              <CardContent>
                <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
                  <Badge variant={r.kind === "irrigation" ? "lime" : r.kind === "fertilizer" ? "warning" : "secondary"}>{t(`hist.kind.${r.kind}`)}</Badge>
                  <span className="font-semibold">
                    <AdviceSummary record={r} />
                  </span>
                  <span className="ml-auto text-xs text-muted-foreground">{d(r.created_at, true)}</span>
                </div>
                <details className="mt-2 text-xs">
                  <summary className="cursor-pointer font-bold text-muted-foreground">{t("common.showMore")}</summary>
                  <pre className="mt-2 max-h-64 overflow-auto rounded-lg bg-muted p-3 text-[11px] leading-snug">{JSON.stringify({ input: r.input, engine: r.engine_version }, null, 2)}</pre>
                </details>
              </CardContent>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
