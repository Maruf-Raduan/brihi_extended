"use client";

import { useState } from "react";
import Link from "next/link";
import { Droplets, FlaskConical, Leaf, MessageCircle, Plus, Satellite, Sprout, Wallet, Wheat } from "lucide-react";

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
  const [picked, setPicked] = useState<string | null>(null);

  const lands = useResource(() => loadLandsWithCrops(), "lands");
  const varieties = useResource(() => api.listVarieties(), "varieties");
  const recent = useResource(async () => {
    const items = lands.data ?? [];
    const all = await Promise.all(items.map(async ({ land }) => (await api.adviceHistory(land.id, undefined, 5).catch(() => [])).map((r) => ({ ...r, landName: land.name, landId: land.id }))));
    return all.flat().sort((a, b) => b.created_at.localeCompare(a.created_at)).slice(0, 6) as Recent[];
  }, lands.data ? `recent:${lands.data.map((x) => x.land.id).join(",")}` : null);

  const vmap = new Map((varieties.data ?? []).map((v) => [v.variety_id, v]));
  const items = lands.data ?? [];
  const totalArea = items.reduce((s, x) => s + Number(x.land.area_decimal), 0);
  const activeCount = items.filter((x) => x.active).length;
  const chosen = items.find((x) => x.land.id === picked) ?? items.find((x) => x.active) ?? items[0];

  return (
    <>
      <PageHeader
        title={t("dash.greeting", { name: user?.full_name ?? "" })}
        sub={t("dash.sub")}
        actions={
          <Button onClick={() => setFormOpen(true)}>
            <Plus /> {t("lands.new")}
          </Button>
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
        <div className="grid gap-8">
          <WeatherCard lands={items.map((x) => x.land)} />

          {chosen ? (
            <section aria-labelledby="quick" className="grid gap-3">
              <h2 id="quick" className="text-xl font-extrabold">
                {t("dash.quick")}
              </h2>
              {items.length > 1 ? (
                <div className="flex flex-wrap gap-2" role="group" aria-label={t("dash.chooseLand")}>
                  {items.map(({ land }) => (
                    <Button key={land.id} variant={land.id === chosen.land.id ? "default" : "outline"} aria-pressed={land.id === chosen.land.id} className="h-11 rounded-full" onClick={() => setPicked(land.id)}>
                      {land.name}
                    </Button>
                  ))}
                </div>
              ) : null}
              <div className="grid grid-cols-2 gap-3 sm:grid-cols-3">
                <QuickLink href={`/lands/${chosen.land.id}?tab=disease`} icon={<Leaf />} label={t("lands.detail.disease")} tone="bg-primary text-primary-foreground" />
                <QuickLink href={`/chat?land=${chosen.land.id}`} icon={<MessageCircle />} label={t("dash.askAi")} tone="bg-lime text-leaf-deep" />
                <QuickLink href={`/lands/${chosen.land.id}?tab=irrigation`} icon={<Droplets />} label={t("dash.irrigationToday")} tone="bg-card text-foreground border" />
                <QuickLink href={`/lands/${chosen.land.id}?tab=fertilizer`} icon={<FlaskConical />} label={t("dash.fertilizer")} tone="bg-card text-foreground border" />
                <QuickLink href={`/lands/${chosen.land.id}?tab=farm`} icon={<Wallet />} label={t("lands.detail.farm")} tone="bg-gold text-[#2b2108]" />
                <QuickLink href={`/lands/${chosen.land.id}?tab=satellite`} icon={<Satellite />} label={t("lands.detail.satellite")} tone="bg-card text-foreground border" />
              </div>
            </section>
          ) : null}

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

          <dl className="grid grid-cols-3 gap-2 sm:gap-4">
            <Stat icon={<Sprout />} label={t("dash.lands")} value={n(items.length, 0)} />
            <Stat icon={<Wheat />} label={t("dash.activeCrops")} value={n(activeCount, 0)} />
            <Stat icon={<Droplets />} label={t("dash.area")} value={`${n(totalArea, 2)} ${t("unit.decimal")}`} />
          </dl>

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

      <LandFormDialog open={formOpen} onOpenChange={setFormOpen} onSaved={() => void lands.reload()} />
    </>
  );
}

function Stat({ icon, label, value }: { icon: React.ReactNode; label: string; value: string }) {
  return (
    <div className="flex flex-col items-center gap-1 rounded-2xl border bg-card px-2 py-3 text-center">
      <span className="text-primary [&_svg]:size-5" aria-hidden>
        {icon}
      </span>
      <dt className="text-xs font-semibold text-muted-foreground">{label}</dt>
      <dd className="text-xl font-extrabold text-primary">{value}</dd>
    </div>
  );
}

function QuickLink({ href, icon, label, tone }: { href: string; icon: React.ReactNode; label: string; tone: string }) {
  return (
    <Link href={href} className={`flex min-h-28 flex-col items-center justify-center gap-2 rounded-2xl px-3 py-4 text-center text-base leading-tight font-bold shadow-sm outline-none transition-transform focus-visible:ring-[3px] focus-visible:ring-ring motion-safe:hover:-translate-y-0.5 [&_svg]:size-9 ${tone}`}>
      {icon}
      {label}
    </Link>
  );
}
