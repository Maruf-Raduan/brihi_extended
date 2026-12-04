"use client";

import { useState } from "react";
import { Plus, Sprout } from "lucide-react";

import { EmptyState, ErrorState } from "@/components/app/states";
import { PageHeader } from "@/components/app/page-header";
import { LandCard } from "@/components/land/land-card";
import { LandFormDialog } from "@/components/land/land-form-dialog";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import * as api from "@/lib/endpoints";
import { useI18n } from "@/lib/i18n";
import { loadLandsWithCrops, varietyLabel } from "@/lib/land-data";
import { useResource } from "@/lib/use-resource";

export default function LandsPage() {
  const { t, lang } = useI18n();
  const [formOpen, setFormOpen] = useState(false);
  const lands = useResource(() => loadLandsWithCrops(), "lands");
  const varieties = useResource(() => api.listVarieties(), "varieties");
  const vmap = new Map((varieties.data ?? []).map((v) => [v.variety_id, v]));

  return (
    <>
      <PageHeader
        title={t("lands.title")}
        sub={t("lands.sub")}
        actions={
          <Button onClick={() => setFormOpen(true)}>
            <Plus /> {t("lands.new")}
          </Button>
        }
      />
      {lands.loading && !lands.data ? (
        <div className="grid gap-4 sm:grid-cols-2">
          {[0, 1].map((i) => (
            <Skeleton key={i} className="h-44" />
          ))}
        </div>
      ) : lands.error ? (
        <ErrorState error={lands.error} onRetry={() => void lands.reload()} />
      ) : (lands.data ?? []).length === 0 ? (
        <EmptyState
          icon={<Sprout className="size-6" />}
          title={t("lands.empty")}
          body={t("dash.noLandsSub")}
          action={
            <Button onClick={() => setFormOpen(true)}>
              <Plus /> {t("lands.new")}
            </Button>
          }
        />
      ) : (
        <div className="grid gap-4 sm:grid-cols-2">
          {(lands.data ?? []).map((it) => (
            <LandCard key={it.land.id} item={it} varietyName={it.active?.variety_id ? varietyLabel(vmap.get(it.active.variety_id), lang) : undefined} />
          ))}
        </div>
      )}
      <LandFormDialog open={formOpen} onOpenChange={setFormOpen} onSaved={() => void lands.reload()} />
    </>
  );
}
