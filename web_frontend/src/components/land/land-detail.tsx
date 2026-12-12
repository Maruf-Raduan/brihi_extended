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
import { cn } from "@/lib/utils";

/** The land's pages in a few groups, so nothing hides behind sideways scrolling. */
const GROUPS = [
  { key: "land.group.field", icon: Sprout, tabs: [["overview", Info], ["disease", Leaf], ["satellite", Satellite]] },
  { key: "land.group.water", icon: Droplets, tabs: [["irrigation", Droplets], ["fertilizer", FlaskConical]] },
  { key: "land.group.crop", icon: Wheat, tabs: [["crops", Wheat], ["calendar", CalendarDays], ["variety", Sprout]] },
  { key: "land.group.money", icon: Wallet, tabs: [["farm", Wallet]] },
  { key: "land.group.history", icon: History, tabs: [["history", History]] },
] as const;
type Tab = (typeof GROUPS)[number]["tabs"][number][0];
const TABS: readonly string[] = GROUPS.flatMap((g) => g.tabs.map(([v]) => v));

export function LandDetail() {
  const { t, n } = useI18n();
  const { id } = useParams<{ id: string }>();
  const router = useRouter();
  const pathname = usePathname();
  const search = useSearchParams();
  const tabParam = search.get("tab");
  const tab: Tab = TABS.includes(tabParam ?? "") ? (tabParam as Tab) : "overview";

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
  const group = GROUPS.find((g) => g.tabs.some(([v]) => v === tab)) ?? GROUPS[0];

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
            <h1 className="text-xl font-bold text-foreground sm:text-2xl">{l.name}</h1>
            <div className="mt-2 flex flex-wrap items-center gap-2 text-sm text-muted-foreground">
              <AezBadge aezNo={l.aez_no} status={l.aez_status} />
              <span>
                {n(l.area_decimal, 2)} {t("unit.decimal")}
              </span>
              {l.land_type ? <span>· {t(`landType.${l.land_type}`)}</span> : null}
            </div>
          </div>
          <div className="flex w-full gap-2 sm:w-auto">
            <Button asChild className="flex-1 sm:flex-none">
              <Link href={`/chat?land=${l.id}`}>
                <MessageCircle /> {t("dash.askAi")}
              </Link>
            </Button>
            <Button variant="outline" size="icon" onClick={() => setEditOpen(true)} aria-label={t("common.edit")} title={t("common.edit")}>
              <Pencil />
            </Button>
            <Button variant="outline" size="icon" className="text-destructive" onClick={() => setDeleteOpen(true)} aria-label={t("common.delete")} title={t("common.delete")}>
              <Trash2 />
            </Button>
          </div>
        </div>
      </div>

      <nav className="grid grid-cols-5 gap-1 rounded-xl bg-muted p-1 sm:w-fit" aria-label={l.name}>
        {GROUPS.map((g) => (
          <button
            key={g.key}
            type="button"
            aria-pressed={g === group}
            onClick={() => (g === group ? undefined : setTab(g.tabs[0][0]))}
            className={cn(
              "flex min-h-11 cursor-pointer flex-col items-center justify-center gap-0.5 rounded-lg px-1 text-center text-xs leading-tight font-semibold transition-colors outline-none focus-visible:ring-[3px] focus-visible:ring-ring/50 sm:min-h-9 sm:flex-row sm:gap-2 sm:px-4 sm:text-sm",
              g === group ? "bg-card text-primary shadow-sm" : "text-muted-foreground hover:text-foreground",
            )}
          >
            <g.icon className="size-4" aria-hidden />
            {t(g.key)}
          </button>
        ))}
      </nav>

      <Tabs value={tab} onValueChange={setTab}>
        <TabsList aria-label={t(group.key)} className={group.tabs.length === 1 ? "sr-only" : "gap-5 rounded-none border-b bg-transparent p-0"}>
          {group.tabs.map(([value, Icon]) => (
            <TabsTrigger key={value} value={value} className="h-10 rounded-none border-b-2 border-transparent px-1 data-[state=active]:border-primary data-[state=active]:bg-transparent data-[state=active]:shadow-none">
              <Icon aria-hidden /> {t(`lands.detail.${value}`)}
            </TabsTrigger>
          ))}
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
