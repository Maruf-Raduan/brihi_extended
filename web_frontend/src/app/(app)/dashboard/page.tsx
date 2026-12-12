"use client";

import { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { Droplets, FlaskConical, Leaf, MessageCircle, Plus, Sprout, Store } from "lucide-react";

import { EmptyState, ErrorState } from "@/components/app/states";
import { PageHeader } from "@/components/app/page-header";
import { AdviceSummary } from "@/components/land/advice-history";
import { DiseaseDue } from "@/components/land/disease-due";
import { FieldHealth } from "@/components/land/field-health";
import { LandCard } from "@/components/land/land-card";
import { LandFormDialog } from "@/components/land/land-form-dialog";
import { WeatherCard } from "@/components/land/weather-card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Dialog, DialogContent, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Skeleton } from "@/components/ui/skeleton";
import { API_BASE_URL } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import * as api from "@/lib/endpoints";
import { useI18n } from "@/lib/i18n";
import { loadLandsWithCrops, varietyLabel } from "@/lib/land-data";
import { useResource } from "@/lib/use-resource";
import type { AdviceRecord } from "@/lib/types";

type Recent = AdviceRecord & { landName: string; landId: string };

export default function DashboardPage() {
  const { t, n, d, lang } = useI18n();
  const { user } = useAuth();
  const [formOpen, setFormOpen] = useState(false);
  const [service, setService] = useState<{ title: string; to: (landId: string) => string } | null>(null);
  const router = useRouter();

  const lands = useResource(() => loadLandsWithCrops(), "lands");
  const prices = useResource(() => api.ricePrices(), "rice");
  const varieties = useResource(() => api.listVarieties(), "varieties");
  const recent = useResource(async () => {
    const items = lands.data ?? [];
    const all = await Promise.all(items.map(async ({ land }) => (await api.adviceHistory(land.id, undefined, 5).catch(() => [])).map((r) => ({ ...r, landName: land.name, landId: land.id }))));
    return all.flat().sort((a, b) => b.created_at.localeCompare(a.created_at)).slice(0, 6) as Recent[];
  }, lands.data ? `recent:${lands.data.map((x) => x.land.id).join(",")}` : null);

  const vmap = new Map((varieties.data ?? []).map((v) => [v.variety_id, v]));
  const items = lands.data ?? [];
  const [before, last] = prices.data?.history.slice(-2) ?? [];
  const change = before && last ? ((last.taka_per_kg - before.taka_per_kg) / before.taka_per_kg) * 100 : 0;
  const marketSub = last ? t("dash.svc.marketPrice", { price: n(last.taka_per_kg, 1), change: `${change > 0 ? "+" : ""}${n(change, 1)}` }) : t("dash.svc.marketSub");
  // a service is about one field: ask which only when there is more than one
  const openService = (title: string, to: (landId: string) => string) => (items.length === 1 ? router.push(to(items[0].land.id)) : setService({ title, to }));

  return (
    <>
      <PageHeader
        title={t("dash.greeting", { name: user?.full_name ?? "" })}
        actions={
          <>
            <Button onClick={() => setFormOpen(true)}>
              <Plus /> {t("lands.new")}
            </Button>
          </>
        }
      />

      {lands.loading && !lands.data ? (
        <div className="grid gap-4 sm:grid-cols-3">
          {[0, 1, 2].map((i) => (
            <Skeleton key={i} className="h-28" />
          ))}
        </div>
      ) : lands.error ? (
        <div className="grid gap-3">
          <ErrorState error={lands.error} onRetry={() => void lands.reload()} />
          <p className="text-center text-xs text-muted-foreground">{t("dash.apiDown", { url: API_BASE_URL })}</p>
        </div>
      ) : items.length === 0 ? (
        <EmptyState
          icon={<Sprout className="size-6" />}
          title={t("dash.noLands")}
          body={t("dash.noLandsSub")}
          action={
            <Button onClick={() => setFormOpen(true)}>
              <Plus /> {t("dash.addLand")}
            </Button>
          }
        />
      ) : (
        <div className="grid grid-cols-1 gap-8">
          <WeatherCard land={items[0].land} />

          <section aria-labelledby="quick" className="grid gap-3">
            <h2 id="quick" className="text-lg font-extrabold">
              {t("dash.services")}
            </h2>
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">
              <Service onClick={() => openService(t("dash.fertilizer"), (id) => `/lands/${id}?tab=fertilizer`)} icon={<FlaskConical />} title={t("dash.fertilizer")} sub={t("dash.svc.fertSub")} frame="border-green-500/60" tone="bg-green-100 text-green-700 dark:bg-green-950 dark:text-green-300" />
              <Service onClick={() => openService(t("lands.detail.disease"), (id) => `/lands/${id}?tab=disease`)} icon={<Leaf />} title={t("lands.detail.disease")} sub={t("dash.svc.diseaseSub")} frame="border-sky-500/60" tone="bg-sky-100 text-sky-700 dark:bg-sky-950 dark:text-sky-300" />
              <Service onClick={() => openService(t("dash.svc.market"), (id) => `/lands/${id}?tab=farm`)} icon={<Store />} title={t("dash.svc.market")} sub={marketSub} frame="border-amber-500/60" tone="bg-amber-100 text-amber-700 dark:bg-amber-950 dark:text-amber-300" />
              <Service onClick={() => openService(t("dash.askAi"), (id) => `/chat?land=${id}`)} icon={<MessageCircle />} title={t("dash.askAi")} sub={t("dash.svc.askSub")} frame="border-violet-500/60" tone="bg-violet-100 text-violet-700 dark:bg-violet-950 dark:text-violet-300" />
              <Service onClick={() => openService(t("dash.irrigationToday"), (id) => `/lands/${id}?tab=irrigation`)} icon={<Droplets />} title={t("dash.irrigationToday")} sub={t("dash.svc.waterSub")} frame="border-blue-500/60" tone="bg-blue-100 text-blue-700 dark:bg-blue-950 dark:text-blue-300" />
            </div>
          </section>

          <DiseaseDue />

          <FieldHealth lands={items.map((x) => x.land)} />

          <section aria-labelledby="yl" className="grid gap-3">
            <h2 id="yl" className="text-lg font-extrabold">
              {t("dash.yourLands")}
            </h2>
            <div className="grid gap-4 sm:grid-cols-2">
              {items.map((it) => (
                <LandCard key={it.land.id} item={it} varietyName={it.active?.variety_id ? varietyLabel(vmap.get(it.active.variety_id), lang) : undefined} />
              ))}
            </div>
          </section>

          <section aria-labelledby="rc" className="grid gap-3">
            <h2 id="rc" className="text-lg font-extrabold">
              {t("dash.recent")}
            </h2>
            {recent.data && recent.data.length > 0 ? (
              <Card className="gap-0 py-2">
                <CardContent className="divide-y px-2">
                  {recent.data.map((r) => (
                    <Link key={r.id} href={`/lands/${r.landId}?tab=history`} className="flex flex-wrap items-center gap-x-3 gap-y-1 rounded-lg px-3 py-3 hover:bg-muted/60">
                      <Badge variant={r.kind === "irrigation" ? "lime" : r.kind === "fertilizer" ? "warning" : "secondary"}>{t(`hist.kind.${r.kind}`)}</Badge>
                      <span className="text-sm font-semibold">{r.landName}</span>
                      <span className="min-w-0 flex-1 text-sm text-muted-foreground">
                        <AdviceSummary record={r} />
                      </span>
                      <span className="text-xs text-muted-foreground">{d(r.created_at, true)}</span>
                    </Link>
                  ))}
                </CardContent>
              </Card>
            ) : (
              <p className="text-sm text-muted-foreground">{recent.loading ? t("common.loading") : t("dash.noRecent")}</p>
            )}
          </section>
        </div>
      )}

      <Dialog open={service !== null} onOpenChange={(open) => (open ? null : setService(null))}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>
              {service?.title} · {t("dash.chooseLand")}
            </DialogTitle>
          </DialogHeader>
          <div className="grid gap-2">
            {items.map(({ land }) => (
              <Button key={land.id} asChild variant="outline" size="lg" className="justify-between">
                <Link href={service?.to(land.id) ?? "#"}>
                  {land.name}
                  <span className="text-sm font-normal text-muted-foreground">
                    {n(land.area_decimal, 2)} {t("unit.decimal")}
                  </span>
                </Link>
              </Button>
            ))}
          </div>
        </DialogContent>
      </Dialog>

      <LandFormDialog open={formOpen} onOpenChange={setFormOpen} onSaved={() => void lands.reload()} />
    </>
  );
}

function Service({ onClick, icon, title, sub, frame, tone }: { onClick: () => void; icon: React.ReactNode; title: string; sub: string; frame: string; tone: string }) {
  return (
    <button type="button" onClick={onClick} className={`flex cursor-pointer items-center gap-3 rounded-xl border bg-card p-3 text-left outline-none transition-shadow hover:shadow-md focus-visible:ring-[3px] focus-visible:ring-ring/50 ${frame}`}>
      <span className={`grid size-9 shrink-0 place-items-center rounded-lg [&_svg]:size-4 ${tone}`} aria-hidden>
        {icon}
      </span>
      <span className="min-w-0">
        <span className="block text-sm leading-tight font-bold">{title}</span>
        <span className="block text-xs text-muted-foreground">{sub}</span>
      </span>
    </button>
  );
}
