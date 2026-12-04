"use client";

import { AlertTriangle } from "lucide-react";

import { AezNotice } from "@/components/app/aez-badge";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import * as api from "@/lib/endpoints";
import { num } from "@/lib/helpers";
import { useI18n } from "@/lib/i18n";
import { useResource } from "@/lib/use-resource";
import type { CropCycle, Land } from "@/lib/types";

export function OverviewTab({ land, active, onEdit }: { land: Land; active: CropCycle | null; onEdit: () => void }) {
  const { t, n, d, tx } = useI18n();
  const aez = useResource(() => api.lookupAez(Number(land.latitude), Number(land.longitude)), `${land.id}:${land.latitude}:${land.longitude}`);
  const soils = useResource(() => api.listSoilTypes(), "soils");
  const soilName = land.soil_type_id
    ? tx(`soil.${land.soil_type_id}`, soils.data?.find((s) => s.soil_type_id === land.soil_type_id)?.display_name)
    : undefined;
  const missing = !land.soil_type_id || land.bund_height_mm == null;

  const rows: Array<[string, string]> = [
    [t("lands.field.location"), `${n(land.latitude, 5)}, ${n(land.longitude, 5)}`],
    [t("lands.form.area"), `${n(land.area_decimal, 2)} ${t("unit.decimal")}`],
    [t("lands.form.landType"), land.land_type ? t(`landType.${land.land_type}`) : t("lands.field.notSet")],
    [t("lands.field.soil"), land.soil_type_id ? (soilName ?? land.soil_type_id) : t("lands.field.notSet")],
    [t("lands.field.bund"), num(land.bund_height_mm) !== null ? `${n(land.bund_height_mm, 0)} ${t("unit.mm")}` : t("lands.field.notSet")],
    [t("lands.field.perc"), num(land.percolation_mm_day) !== null ? `${n(land.percolation_mm_day, 1)} ${t("unit.mmDay")}` : t("lands.field.notSet")],
    [t("lands.field.elevation"), num(land.elevation_m) !== null ? `${n(land.elevation_m, 0)} ${t("unit.m")}` : t("lands.field.notSet")],
  ];

  return (
    <div className="grid gap-4">
      {missing ? (
        <Alert variant="warning">
          <AlertTriangle />
          <AlertDescription>
            <p>{t("lands.missingForIrrigation")}</p>
            <Button size="sm" variant="outline" onClick={onEdit}>
              {t("common.edit")}
            </Button>
          </AlertDescription>
        </Alert>
      ) : null}

      {aez.data ? <AezNotice lookup={aez.data} /> : null}

      <Card>
        <CardHeader>
          <CardTitle>{land.name}</CardTitle>
        </CardHeader>
        <CardContent>
          <dl className="grid gap-x-6 gap-y-3 sm:grid-cols-2">
            {rows.map(([k, v]) => (
              <div key={k} className="flex flex-col">
                <dt className="text-xs font-semibold text-muted-foreground">{k}</dt>
                <dd className="font-semibold">{v}</dd>
              </div>
            ))}
            {active ? (
              <div className="flex flex-col">
                <dt className="text-xs font-semibold text-muted-foreground">{t("dash.activeCrops")}</dt>
                <dd className="font-semibold">
                  {t(`season.${active.season}`)} · {d(active.transplanting_date ?? active.sowing_date)}
                </dd>
              </div>
            ) : null}
          </dl>
        </CardContent>
      </Card>
    </div>
  );
}
