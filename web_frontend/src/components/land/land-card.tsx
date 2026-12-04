"use client";

import Link from "next/link";
import { ArrowRight, Sprout } from "lucide-react";

import { AezBadge } from "@/components/app/aez-badge";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent } from "@/components/ui/card";
import { useI18n } from "@/lib/i18n";
import type { LandWithCrop } from "@/lib/land-data";

export function LandCard({ item, varietyName }: { item: LandWithCrop; varietyName?: string }) {
  const { t, n, d } = useI18n();
  const { land, active } = item;
  return (
    <Link href={`/lands/${land.id}`} className="group block rounded-2xl outline-none focus-visible:ring-[3px] focus-visible:ring-ring/50">
      <Card className="h-full gap-4 transition-all group-hover:-translate-y-0.5 group-hover:shadow-md">
        <CardContent className="flex flex-col gap-3">
          <div className="flex items-start justify-between gap-3">
            <div className="min-w-0">
              <h3 className="truncate text-lg font-extrabold">{land.name}</h3>
              <p className="text-sm text-muted-foreground">
                {n(land.area_decimal, 2)} {t("unit.decimal")}
                {land.land_type ? ` · ${t(`landType.${land.land_type}`)}` : ""}
              </p>
            </div>
            <span className="grid size-10 shrink-0 place-items-center rounded-xl bg-accent text-primary">
              <Sprout className="size-5" />
            </span>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <AezBadge aezNo={land.aez_no} status={land.aez_status} />
            {active ? (
              <Badge variant="success">
                {t(`season.${active.season}`)}
                {varietyName ? ` · ${varietyName}` : ""}
              </Badge>
            ) : (
              <Badge variant="outline">{t("dash.noActiveCrop")}</Badge>
            )}
          </div>
          {active ? (
            <p className="text-xs text-muted-foreground">
              {active.transplanting_date ? `${t("crops.transplanting")}: ${d(active.transplanting_date)}` : active.sowing_date ? `${t("crops.sowing")}: ${d(active.sowing_date)}` : ""}
            </p>
          ) : null}
          <span className="mt-auto inline-flex items-center gap-1 text-sm font-bold text-primary">
            {t("dash.openLand")} <ArrowRight className="size-4 transition-transform group-hover:translate-x-0.5" />
          </span>
        </CardContent>
      </Card>
    </Link>
  );
}
