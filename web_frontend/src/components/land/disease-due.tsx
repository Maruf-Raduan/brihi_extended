"use client";

import Link from "next/link";
import { Camera } from "lucide-react";

import { Card, CardContent } from "@/components/ui/card";
import * as api from "@/lib/endpoints";
import { useI18n } from "@/lib/i18n";
import { useResource } from "@/lib/use-resource";

/** Fields whose follow-up leaf photo is due. Renders nothing when there is none. */
export function DiseaseDue() {
  const { t, d } = useI18n();
  const due = useResource(() => api.diseaseFollowUps(), "disease-due");
  if (!due.data?.length) return null;
  return (
    <section aria-labelledby="leaf-due" className="grid gap-3">
      <h2 id="leaf-due" className="text-lg font-extrabold">
        {t("leaf.due")}
      </h2>
      <Card className="gap-0 py-2">
        <CardContent className="divide-y px-2">
          {due.data.map((item) => (
            <Link key={item.report_id} href={`/lands/${item.land_id}?tab=disease`} className="flex flex-wrap items-center gap-x-3 gap-y-1 rounded-lg px-3 py-3 hover:bg-muted/60">
              <Camera className="size-5 text-destructive" />
              <span className="font-semibold">{item.land_name}</span>
              <span className="min-w-0 flex-1 text-sm text-muted-foreground">{t(`leaf.disease.${item.disease}`)}</span>
              <span className="text-xs text-muted-foreground">{d(item.follow_up_on)}</span>
            </Link>
          ))}
        </CardContent>
      </Card>
    </section>
  );
}
