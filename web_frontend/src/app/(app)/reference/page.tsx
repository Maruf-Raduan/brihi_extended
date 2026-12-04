"use client";

import { ExternalLink, ShieldCheck } from "lucide-react";

import { ErrorState } from "@/components/app/states";
import { PageHeader } from "@/components/app/page-header";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import * as api from "@/lib/endpoints";
import { useI18n } from "@/lib/i18n";
import { useResource } from "@/lib/use-resource";

export default function ReferencePage() {
  const { t, n, tx } = useI18n();
  const soils = useResource(() => api.listSoilTypes(), "soils");
  const evidence = useResource(() => api.listPercolationEvidence(), "evidence");

  const principles = [t("ref.p1"), t("ref.p2"), t("ref.p3"), t("ref.p4")];
  const val = (v: number | null) => (v === null ? "—" : n(v, 2));

  return (
    <>
      <PageHeader title={t("ref.title")} sub={t("ref.sub")} />
      <div className="grid gap-6">
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <ShieldCheck className="size-5 text-primary" /> {t("ref.principles")}
            </CardTitle>
          </CardHeader>
          <CardContent>
            <ul className="grid gap-2 text-sm">
              {principles.map((p) => (
                <li key={p} className="flex gap-2">
                  <span className="mt-2 size-1.5 shrink-0 rounded-full bg-lime" />
                  {p}
                </li>
              ))}
            </ul>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>{t("ref.soil")}</CardTitle>
          </CardHeader>
          <CardContent>
            {soils.error ? (
              <ErrorState error={soils.error} onRetry={() => void soils.reload()} />
            ) : (
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>{t("lands.field.soil")}</TableHead>
                    <TableHead>{t("ref.soil.porosity")}</TableHead>
                    <TableHead>
                      {t("ref.soil.perc")}: {t("ref.soil.low")} / {t("ref.soil.typical")} / {t("ref.soil.high")}
                    </TableHead>
                    <TableHead>{t("ref.soil.status")}</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {(soils.data ?? []).map((s) => (
                    <TableRow key={s.soil_type_id}>
                      <TableCell className="font-bold">{tx(`soil.${s.soil_type_id}`, s.display_name)}</TableCell>
                      <TableCell>{n(s.drainable_porosity, 2)}</TableCell>
                      <TableCell className="whitespace-nowrap">
                        {val(s.percolation_min_mm_day)} / {val(s.percolation_typical_mm_day)} / {val(s.percolation_max_mm_day)}
                      </TableCell>
                      <TableCell>{s.percolation_status ? <Badge variant={s.percolation_status === "no_data" ? "destructive" : "warning"}>{tx(`ref.status.${s.percolation_status}`, s.percolation_status)}</Badge> : "—"}</TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>{t("ref.evidence")}</CardTitle>
            <p className="text-sm text-muted-foreground">{t("ref.evidence.sub")}</p>
          </CardHeader>
          <CardContent className="grid gap-3">
            {evidence.error ? (
              <ErrorState error={evidence.error} onRetry={() => void evidence.reload()} />
            ) : (
              (evidence.data ?? []).map((e) => (
                <article key={e.evidence_id} className="rounded-xl border bg-background p-4 text-sm">
                  <div className="flex flex-wrap items-center gap-2">
                    <b>{tx(`soil.${e.soil_type_id}`, soils.data?.find((s) => s.soil_type_id === e.soil_type_id)?.display_name ?? e.soil_type_id)}</b>
                    <Badge variant={e.in_bangladesh ? "success" : "secondary"}>{e.in_bangladesh ? t("ref.evidence.bd") : t("ref.evidence.abroad")}</Badge>
                    {e.status ? <Badge variant="outline">{tx(`ref.status.${e.status}`, e.status)}</Badge> : null}
                    <span className="ml-auto font-bold">
                      {val(e.low_mm_day)} / {val(e.typical_mm_day)} / {val(e.high_mm_day)} {t("unit.mmDay")}
                    </span>
                  </div>
                  <p className="mt-2 text-muted-foreground">{e.citation}</p>
                  {e.method || e.location ? (
                    <p className="mt-1 text-xs text-muted-foreground">
                      {e.method ? `${t("ref.evidence.method")}: ${e.method}` : ""}
                      {e.method && e.location ? " · " : ""}
                      {e.location ? `${t("ref.evidence.where")}: ${e.location}` : ""}
                    </p>
                  ) : null}
                  {e.note ? <p className="mt-1 text-xs">{e.note}</p> : null}
                  {e.url ? (
                    <a href={e.url} target="_blank" rel="noreferrer noopener" className="mt-1 inline-flex items-center gap-1 text-xs font-bold text-primary hover:underline">
                      {t("common.source")} <ExternalLink className="size-3" />
                    </a>
                  ) : null}
                </article>
              ))
            )}
          </CardContent>
        </Card>
      </div>
    </>
  );
}
