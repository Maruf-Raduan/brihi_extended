"use client";

import { useState } from "react";
import Link from "next/link";
import { useParams, usePathname, useRouter, useSearchParams } from "next/navigation";
import { ArrowLeft, CalendarDays, Satellite, Droplets, FlaskConical, History, Info, Wallet, Leaf, Loader2, MessageCircle, Pencil, Sprout, Trash2, Wheat } from "lucide-react";
import { toast } from "sonner";

import { AezBadge } from "@/components/app/aez-badge";
import { ErrorState } from "@/components/app/states";
import { AdviceHistoryTab } from "@/components/land/advice-history";
import { CalendarTab } from "@/components/land/calendar-tab";
import { SatelliteTab } from "@/components/land/satellite-tab";
import { DiseaseTab } from "@/components/land/disease-tab";
import { FarmTab } from "@/components/land/farm-tab";
import { CropsTab } from "@/components/land/crops-tab";
import { FertilizerTab } from "@/components/land/fertilizer-tab";
import { IrrigationTab } from "@/components/land/irrigation-tab";
import { LandFormDialog } from "@/components/land/land-form-dialog";
import { OverviewTab } from "@/components/land/overview-tab";
import { VarietyTab } from "@/components/land/variety-tab";
import { ApiError } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Skeleton } from "@/components/ui/skeleton";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import * as api from "@/lib/endpoints";
import { errorText } from "@/lib/helpers";
import { useI18n } from "@/lib/i18n";
import { useResource } from "@/lib/use-resource";

const TABS = ["overview", "calendar", "satellite", "disease", "farm", "crops", "irrigation", "fertilizer", "variety", "history"] as const;
type Tab = (typeof TABS)[number];

export function LandDetail() {
  const { t, n } = useI18n();
  const { id } = useParams<{ id: string }>();
  const router = useRouter();
  const pathname = usePathname();
  const search = useSearchParams();
  const tabParam = search.get("tab");
  const tab: Tab = (TABS as readonly string[]).includes(tabParam ?? "") ? (tabParam as Tab) : "overview";

  const land = useResource(() => api.getLand(id), id);
  const cycles = useResource(() => api.listCycles(id), id);
  const [editOpen, setEditOpen] = useState(false);
  const [deleteOpen, setDeleteOpen] = useState(false);
  const [deleting, setDeleting] = useState(false);

  function setTab(next: string) {
    router.replace(`${pathname}?tab=${next}`, { scroll: false });
  }

  async function onDelete() {
    setDeleting(true);
    try {
      await api.deleteLand(id);
      toast.success(t("common.deleted"));
      router.replace("/lands");
    } catch (e) {
      toast.error(errorText(e, t("common.networkError"), t("common.somethingWrong")));
      setDeleting(false);
    }
  }

  if (land.loading && !land.data) {
    return (
      <div className="grid gap-4">
        <Skeleton className="h-10 w-1/2" />
        <Skeleton className="h-64 w-full" />
      </div>
    );
  }
  if (land.error) {
    const notFound = land.error instanceof ApiError && land.error.status === 404;
    return (
      <div className="grid gap-4">
        <Button asChild variant="ghost" className="w-fit">
          <Link href="/lands">
            <ArrowLeft /> {t("nav.lands")}
          </Link>
        </Button>
        {notFound ? <p className="text-center text-muted-foreground">{t("lands.detail.notFound")}</p> : <ErrorState error={land.error} onRetry={() => void land.reload()} />}
      </div>
    );
  }
  const l = land.data;
  if (!l) return null;
  const active = (cycles.data ?? []).find((c) => c.status === "active") ?? null;

  return (
    <div className="grid grid-cols-1 gap-5">
      <div className="flex flex-col gap-3">
        <Button asChild variant="ghost" size="sm" className="-ml-2 w-fit">
          <Link href="/lands">
            <ArrowLeft /> {t("nav.lands")}
          </Link>
        </Button>
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div className="min-w-0">
            <h1 className="text-2xl font-extrabold tracking-tight text-primary sm:text-3xl">{l.name}</h1>
            <div className="mt-2 flex flex-wrap items-center gap-2 text-sm text-muted-foreground">
              <AezBadge aezNo={l.aez_no} status={l.aez_status} />
              <span>
                {n(l.area_decimal, 2)} {t("unit.decimal")}
              </span>
              {l.land_type ? <span>· {t(`landType.${l.land_type}`)}</span> : null}
            </div>
          </div>
          <div className="flex flex-wrap gap-2">
            <Button asChild variant="outline" size="sm">
              <Link href={`/chat?land=${l.id}`}>
                <MessageCircle /> {t("nav.chat")}
              </Link>
            </Button>
            <Button variant="outline" size="sm" onClick={() => setEditOpen(true)}>
              <Pencil /> {t("common.edit")}
            </Button>
            <Button variant="outline" size="sm" className="text-destructive" onClick={() => setDeleteOpen(true)}>
              <Trash2 /> {t("common.delete")}
            </Button>
          </div>
        </div>
      </div>

      <Tabs value={tab} onValueChange={setTab}>
        <TabsList aria-label={l.name}>
          <TabsTrigger value="overview">
            <Info /> {t("lands.detail.overview")}
          </TabsTrigger>
          <TabsTrigger value="calendar">
            <CalendarDays /> {t("lands.detail.calendar")}
          </TabsTrigger>
          <TabsTrigger value="satellite">
            <Satellite /> {t("lands.detail.satellite")}
          </TabsTrigger>
          <TabsTrigger value="disease">
            <Leaf /> {t("lands.detail.disease")}
          </TabsTrigger>
          <TabsTrigger value="farm">
            <Wallet /> {t("lands.detail.farm")}
          </TabsTrigger>
          <TabsTrigger value="crops">
            <Wheat /> {t("lands.detail.crops")}
          </TabsTrigger>
          <TabsTrigger value="irrigation">
            <Droplets /> {t("lands.detail.irrigation")}
          </TabsTrigger>
          <TabsTrigger value="fertilizer">
            <FlaskConical /> {t("lands.detail.fertilizer")}
          </TabsTrigger>
          <TabsTrigger value="variety">
            <Sprout /> {t("lands.detail.variety")}
          </TabsTrigger>
          <TabsTrigger value="history">
            <History /> {t("lands.detail.history")}
          </TabsTrigger>
        </TabsList>

        <TabsContent value="overview">
          <OverviewTab land={l} active={active} onEdit={() => setEditOpen(true)} />
        </TabsContent>
        <TabsContent value="calendar">
          <CalendarTab land={l} goToCrops={() => setTab("crops")} goToIrrigation={() => setTab("irrigation")} goToFertilizer={() => setTab("fertilizer")} />
        </TabsContent>
        <TabsContent value="satellite">
          <SatelliteTab land={l} />
        </TabsContent>
        <TabsContent value="disease">
          <DiseaseTab land={l} />
        </TabsContent>
        <TabsContent value="farm">
          <FarmTab land={l} />
        </TabsContent>
        <TabsContent value="crops">
          <CropsTab land={l} cycles={cycles.data ?? []} loading={cycles.loading && !cycles.data} error={cycles.error} reload={cycles.reload} />
        </TabsContent>
        <TabsContent value="irrigation">
          <IrrigationTab land={l} active={active} onEditLand={() => setEditOpen(true)} goToCrops={() => setTab("crops")} />
        </TabsContent>
        <TabsContent value="fertilizer">
          <FertilizerTab land={l} active={active} />
        </TabsContent>
        <TabsContent value="variety">
          <VarietyTab land={l} />
        </TabsContent>
        <TabsContent value="history">
          <AdviceHistoryTab landId={l.id} />
        </TabsContent>
      </Tabs>

      <LandFormDialog open={editOpen} onOpenChange={setEditOpen} land={l} onSaved={() => void land.reload()} />

      <Dialog open={deleteOpen} onOpenChange={setDeleteOpen}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>{t("lands.deleteTitle")}</DialogTitle>
            <DialogDescription>{t("lands.deleteBody")}</DialogDescription>
          </DialogHeader>
          <DialogFooter>
            <Button variant="ghost" onClick={() => setDeleteOpen(false)}>
              {t("common.cancel")}
            </Button>
            <Button variant="destructive" onClick={onDelete} disabled={deleting}>
              {deleting ? <Loader2 className="animate-spin" /> : <Trash2 />} {t("common.delete")}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}
