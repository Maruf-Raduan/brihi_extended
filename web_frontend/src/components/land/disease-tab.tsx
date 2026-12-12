"use client";

import { useState, type ChangeEvent } from "react";
import { Camera, Loader2 } from "lucide-react";

import { ErrorState } from "@/components/app/states";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { ApiError } from "@/lib/api";
import * as api from "@/lib/endpoints";
import { errorText, todayISO } from "@/lib/helpers";
import { useI18n } from "@/lib/i18n";
import type { DiseaseReport, Land } from "@/lib/types";
import { useResource } from "@/lib/use-resource";

const MAX_SIDE = 1280;

/** Phone photos are far larger than the model needs: shrink to a JPEG and return its base64. */
async function toJpeg(file: File): Promise<string> {
  const bitmap = await createImageBitmap(file);
  const scale = Math.min(1, MAX_SIDE / Math.max(bitmap.width, bitmap.height));
  const canvas = document.createElement("canvas");
  canvas.width = Math.round(bitmap.width * scale);
  canvas.height = Math.round(bitmap.height * scale);
  canvas.getContext("2d")?.drawImage(bitmap, 0, 0, canvas.width, canvas.height);
  bitmap.close();
  return canvas.toDataURL("image/jpeg", 0.85).split(",")[1];
}

export function DiseaseTab({ land }: { land: Land }) {
  const { lang, t, tx, d } = useI18n();
  const history = useResource(() => api.diseaseReports(land.id), land.id);
  const [busy, setBusy] = useState<string | null>(null); // "new" or the report being followed up
  const [problem, setProblem] = useState<string | null>(null);

  async function send(e: ChangeEvent<HTMLInputElement>, parentId: string | null) {
    const file = e.target.files?.[0];
    e.target.value = ""; // the same photo can be picked again after an error
    if (!file) return;
    setBusy(parentId ?? "new");
    setProblem(null);
    try {
      const image = await toJpeg(file).catch(() => {
        throw new Error("bad_image");
      });
      await api.diagnose(land.id, { image, parent_id: parentId });
      await history.reload();
    } catch (err) {
      const code = err instanceof ApiError || err instanceof Error ? err.message : "";
      setProblem(tx(`leaf.err.${code}`, errorText(err, t("common.networkError"), t("common.somethingWrong"))));
    } finally {
      setBusy(null);
    }
  }

  const picker = (label: string, parentId: string | null, variant: "default" | "outline") => (
    <Button asChild variant={variant} size="sm" className="w-fit">
      <label aria-busy={busy !== null} className={busy !== null ? "pointer-events-none opacity-60" : "cursor-pointer"}>
        {busy === (parentId ?? "new") ? <Loader2 className="animate-spin" /> : <Camera />} {label}
        <input type="file" accept="image/*" className="sr-only" disabled={busy !== null} onChange={(e) => void send(e, parentId)} />
      </label>
    </Button>
  );

  if (history.error) return <ErrorState error={history.error} onRetry={() => void history.reload()} />;
  if (!history.data) return <Skeleton className="h-64 w-full" />;
  const answered = new Set(history.data.map((r) => r.parent_id));

  return (
    <div className="grid gap-4">
      <div className="grid gap-2">
        <p className="text-sm text-muted-foreground">{t("leaf.intro")}</p>
        {picker(t("leaf.take"), null, "default")}
        {busy ? (
          <p className="text-sm text-muted-foreground" role="status">
            {t("leaf.looking")}
          </p>
        ) : null}
      </div>

      {problem ? (
        <Alert variant="destructive">
          <AlertDescription>{problem}</AlertDescription>
        </Alert>
      ) : null}

      {history.data.map((r: DiseaseReport) => {
        const waiting = r.follow_up_on !== null && !answered.has(r.id);
        return (
          <Card key={r.id}>
            <CardContent className="flex flex-col gap-4 sm:flex-row">
              {/* eslint-disable-next-line @next/next/no-img-element -- a data URL from our own API */}
              <img src={r.image} alt={t("leaf.photo")} className="h-44 w-full rounded-xl object-cover sm:w-44" />
              <div className="grid min-w-0 flex-1 content-start gap-2">
                <div className="flex flex-wrap items-center gap-2">
                  <h2 className="text-lg font-extrabold">{t(`leaf.disease.${r.disease}`)}</h2>
                  <Badge variant={r.confidence === "high" ? "secondary" : "warning"}>{t(`leaf.confidence.${r.confidence}`)}</Badge>
                  <span className="text-xs text-muted-foreground">{d(r.created_at, true)}</span>
                </div>
                {r.change ? <p className="text-sm font-bold">{t(`leaf.change.${r.change}`)}</p> : null}
                {r.seen ? <p className="text-sm">{r.seen}</p> : null}
                {r.advice ? (
                  <div className="grid gap-1 text-sm">
                    <h3 className="font-bold">{t("leaf.advice")}</h3>
                    <ul className="list-disc space-y-1 pl-5">
                      {r.advice[lang].map((step) => (
                        <li key={step}>{step}</li>
                      ))}
                    </ul>
                    <a href={r.advice.url} target="_blank" rel="noreferrer" className="w-fit text-xs text-muted-foreground underline">
                      {t("leaf.source")} {r.advice.page}
                    </a>
                  </div>
                ) : null}
                <p className="text-sm font-semibold">{t(`leaf.action.${r.action}`)}</p>
                {waiting && r.follow_up_on ? (
                  <>
                    <p className={`text-sm ${r.follow_up_on <= todayISO() ? "font-bold text-destructive" : "text-muted-foreground"}`}>
                      {t("leaf.followOn")} {d(r.follow_up_on)}
                    </p>
                    {picker(t("leaf.follow"), r.id, "outline")}
                  </>
                ) : null}
              </div>
            </CardContent>
          </Card>
        );
      })}

      <p className="text-xs text-muted-foreground">{t("leaf.note")}</p>
    </div>
  );
}
