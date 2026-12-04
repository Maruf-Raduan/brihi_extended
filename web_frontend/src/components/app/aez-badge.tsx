"use client";

import { MapPin } from "lucide-react";

import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { useI18n } from "@/lib/i18n";
import type { TKey } from "@/lib/i18n-en";
import type { AezLookup } from "@/lib/types";

const KNOWN = ["ok", "near_boundary", "non_agricultural", "outside_map", "check_lat_lon", "near_map_edge"] as const;

export function AezBadge({ aezNo, status }: { aezNo: number | null; status: string | null }) {
  const { t, n } = useI18n();
  if (aezNo === null) {
    return (
      <Badge variant="warning">
        <MapPin /> {t("lands.zone.unknown")}
      </Badge>
    );
  }
  return (
    <Badge variant={status === "ok" ? "lime" : "warning"}>
      <MapPin /> {t("lands.aez", { no: n(aezNo, 0) })}
    </Badge>
  );
}

/** Explains the result of a zone lookup (used in the land form and on the land page). */
export function AezNotice({ lookup }: { lookup: Pick<AezLookup, "status" | "neighbor" | "nearest_aez" | "nearest_aez_name" | "nearest_aez_km" | "message"> & { aez_no: number | null; aez_name?: string | null } }) {
  const { t, n } = useI18n();
  const status = (KNOWN as readonly string[]).includes(lookup.status) ? lookup.status : null;
  const variant = lookup.status === "ok" ? "success" : lookup.status === "check_lat_lon" ? "destructive" : "warning";
  const title = status ? t(`lands.aez.${status}` as TKey) : lookup.status;
  return (
    <Alert variant={variant}>
      <MapPin />
      <AlertTitle>
        {lookup.aez_no !== null ? `${t("lands.aez", { no: n(lookup.aez_no, 0) })}${lookup.aez_name ? ` · ${lookup.aez_name}` : ""} — ` : ""}
        {title}
      </AlertTitle>
      <AlertDescription>
        {lookup.status === "near_boundary" && lookup.neighbor ? <p>{t("lands.aez.near_boundary.body", { neighbor: lookup.neighbor })}</p> : null}
        {lookup.nearest_aez !== undefined && lookup.nearest_aez_km !== undefined ? (
          <p>{t("lands.aez.nearest", { no: n(lookup.nearest_aez, 0), name: lookup.nearest_aez_name ?? "", km: n(lookup.nearest_aez_km, 1) })}</p>
        ) : null}
        {lookup.status === "check_lat_lon" && lookup.message ? <p>{lookup.message}</p> : null}
      </AlertDescription>
    </Alert>
  );
}
