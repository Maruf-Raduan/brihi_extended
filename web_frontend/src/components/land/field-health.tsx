"use client";

import Link from "next/link";
import { CheckCircle2, HelpCircle, TriangleAlert } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Card, CardContent } from "@/components/ui/card";
import * as api from "@/lib/endpoints";
import { useI18n } from "@/lib/i18n";
import type { Land, SatelliteObservation } from "@/lib/types";
import { useResource } from "@/lib/use-resource";

type Row = { land: Land; seen: SatelliteObservation | null };

const reasons = (s: SatelliteObservation) => [...s.risks, ...(s.behind ? (["behind"] as const) : [])];
/** Fields to visit first, then those that cannot be judged. */
const rank = (r: Row) => (r.seen?.inspect ? 0 : r.seen?.inspect === false ? 2 : 1);

export function FieldHealth({ lands }: { lands: Land[] }) {
  const { t, n } = useI18n();
  const health = useResource(
    async () => {
      const rows = await Promise.all(lands.map(async (land) => ({ land, seen: await api.satellite(land.id).catch(() => null) })));
      return rows.sort((a, b) => rank(a) - rank(b));
    },
    `health:${lands.map((l) => l.id).join(",")}`,
  );
  const rows = health.data;

  return (
    <section aria-labelledby="health" className="grid gap-3">
      <h2 id="health" className="text-lg font-extrabold">
        {t("health.title")}
        {rows ? (
          <span className="text-sm font-semibold text-muted-foreground">
            {" "}
            · {t("health.summary")}: {n(rows.filter((r) => r.seen?.inspect).length, 0)}
          </span>
        ) : null}
      </h2>
      {!rows ? (
        <p className="text-sm text-muted-foreground" role="status">
          {t("health.loading")}
        </p>
      ) : (
        <Card className="gap-0 py-2">
          <CardContent className="divide-y px-2">
            {rows.map(({ land, seen }) => (
              <Link key={land.id} href={`/lands/${land.id}?tab=satellite`} className="flex flex-wrap items-center gap-x-3 gap-y-1 rounded-lg px-3 py-3 hover:bg-muted/60">
                {seen?.inspect ? <TriangleAlert className="size-5 text-destructive" /> : seen?.inspect === false ? <CheckCircle2 className="size-5 text-primary" /> : <HelpCircle className="size-5 text-muted-foreground" />}
                <span className="font-semibold">{land.name}</span>
                <span className="min-w-0 flex-1 text-sm text-muted-foreground">
                  {t(!seen ? "health.failed" : seen.inspect === null ? "health.unknown" : seen.inspect ? "health.inspect" : "health.fine")}
                </span>
                {seen
                  ? reasons(seen).map((r) => (
                      <Badge key={r} variant="warning">
                        {t(`health.${r}`)}
                      </Badge>
                    ))
                  : null}
              </Link>
            ))}
          </CardContent>
        </Card>
      )}
      <p className="text-xs text-muted-foreground">{t("health.note")}</p>
    </section>
  );
}
