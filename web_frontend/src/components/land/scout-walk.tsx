"use client";

import { useState, type ChangeEvent, type ReactNode } from "react";
import { Camera, Check, ChevronLeft, Loader2, Volume2, X } from "lucide-react";
import { toast } from "sonner";

import { Alert, AlertDescription } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { ApiError } from "@/lib/api";
import * as api from "@/lib/endpoints";
import { errorText, parseNum, todayISO } from "@/lib/helpers";
import { useI18n } from "@/lib/i18n";
import type { LeafSign, SpotLevel } from "@/lib/types";
import { cn } from "@/lib/utils";

const MAX_SIDE = 1280;
const MAX_TUBE_CM = 60; // anything beyond is a typing slip
const AWD_TRIGGER_MM = -150; // the irrigation advice's AWD rule
const PLACES = [[14, 16], [86, 16], [50, 50], [14, 84], [86, 84]]; // corners and middle, in percent
const COLOR: Record<SpotLevel, string> = { g: "#16a34a", y: "#f59e0b", r: "#dc2626" };
const STEPS = ["map", "tube", "sign", "photo"] as const;
const LEVELS: SpotLevel[] = ["g", "y", "r"];
const LEAF = "M5 60Q50 5 115 20Q75 70 5 60Z";
const SIGNS: Record<LeafSign, ReactNode> = {
  spot: (
    <>
      <ellipse cx="45" cy="42" rx="12" ry="5" fill="#8b5a2b" />
      <ellipse cx="45" cy="42" rx="6" ry="2.5" fill="#ddd" />
      <ellipse cx="75" cy="30" rx="9" ry="4" fill="#8b5a2b" />
    </>
  ),
  burn: <path d="M70 17Q95 14 115 20Q100 37 85 45Z" fill="#d9b56a" />,
  yellow: <path d={LEAF} fill="#e8b830" />,
  bug: (
    <>
      <circle cx="60" cy="38" r="8" fill="#3b2a1a" />
      <path d="M50 30l20 16M70 30l-20 16" stroke="#3b2a1a" strokeWidth="2" />
      <circle cx="85" cy="24" r="5" fill="#fff" />
    </>
  ),
};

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

/** The field seen from above with the five places to stop at. */
export function FieldMap({ spots, onPick, picked, small }: { spots: (SpotLevel | null)[]; onPick?: (i: number) => void; picked?: number | null; small?: boolean }) {
  const { t, n } = useI18n();
  const next = spots.indexOf(null);
  return (
    <div
      className={cn("relative w-full overflow-hidden rounded-2xl ring-1 ring-black/10", small ? "aspect-[4/3] max-w-40" : "aspect-[4/3]")}
      style={{
        background:
          "repeating-linear-gradient(90deg, rgba(255,255,255,.10) 0 2px, transparent 2px 14px), linear-gradient(160deg, #4d8a3c 0%, #3f7a33 55%, #346a2b 100%)",
      }}
    >
      {/* the bund around the field */}
      <span aria-hidden className={cn("absolute rounded-xl border-dashed border-white/40", small ? "inset-1.5 border" : "inset-3 border-2")} />
      {PLACES.map(([x, y], i) => {
        const level = spots[i];
        const isNext = onPick && i === next && picked == null;
        const isPicked = picked === i;
        return (
          <button
            key={i}
            type="button"
            disabled={!onPick}
            onClick={() => onPick?.(i)}
            aria-label={`${t("leaf.spot")} ${n(i + 1)}${level ? `: ${t(`leaf.level.${level}`)}` : ""}`}
            aria-pressed={onPick ? isPicked : undefined}
            className={cn(
              "absolute grid -translate-x-1/2 -translate-y-1/2 place-items-center rounded-full font-bold shadow-lg transition-transform outline-none focus-visible:ring-4 focus-visible:ring-white/70",
              small ? "size-5 text-[10px]" : "size-11 text-base",
              level ? "text-white" : "bg-white/95 text-slate-800",
              onPick && "cursor-pointer motion-safe:hover:scale-110",
              isPicked && "scale-110 ring-4 ring-white",
            )}
            style={{ left: `${x}%`, top: `${y}%`, background: level ? COLOR[level] : undefined }}
          >
            {isNext ? <span aria-hidden className="absolute inset-0 rounded-full bg-white/80 motion-safe:animate-ping" /> : null}
            <span className="relative">{level && !small ? <Check className="size-5" strokeWidth={3} /> : n(i + 1)}</span>
          </button>
        );
      })}
    </div>
  );
}

export function ScoutWalk({ landId, parentId, onDone, onCancel }: { landId: string; parentId: string | null; onDone: () => Promise<void>; onCancel: () => void }) {
  const { lang, t, tx, n } = useI18n();
  const [spots, setSpots] = useState<(SpotLevel | null)[]>([null, null, null, null, null]);
  const [step, setStep] = useState<"map" | "tube" | "sign" | "photo">("map");
  const [at, setAt] = useState<number | null>(null);
  const [sign, setSign] = useState<LeafSign | null>(null);
  const [depth, setDepth] = useState(""); // tube water level in cm, unsigned
  const [below, setBelow] = useState(true);
  const [tubeMm, setTubeMm] = useState<number | null>(null); // signed mm; null when there is no tube to read
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState<string | null>(null);

  const cm = parseNum(depth);
  const depthOk = cm !== null && !Number.isNaN(cm) && cm >= 0 && cm <= MAX_TUBE_CM;

  const worst = spots.includes("r") ? spots.indexOf("r") : spots.indexOf("y");

  function say(text: string) {
    speechSynthesis.cancel();
    const voice = new SpeechSynthesisUtterance(text);
    voice.lang = lang === "bn" ? "bn-BD" : "en-GB";
    speechSynthesis.speak(voice);
  }

  const guide = (title: string, text: string) => (
    <div className="grid gap-1">
      <div className="flex items-center gap-2">
        <h3 className="text-base font-bold">{title}</h3>
        <Button type="button" variant="ghost" size="icon" className="size-8 text-muted-foreground" onClick={() => say(`${title}। ${text}`)} aria-label={t("leaf.listen")} title={t("leaf.listen")}>
          <Volume2 />
        </Button>
      </div>
      <p className="text-sm text-muted-foreground">{text}</p>
    </div>
  );

  /** The reading also feeds the irrigation water balance. A failure here must not lose the walk. */
  async function saveTube(mm: number) {
    try {
      await api.addWaterObservation(landId, { observed_on: todayISO(), z_obs_mm: mm });
      toast.success(t("irr.obs.saved"));
      if (mm <= AWD_TRIGGER_MM) toast.warning(t("leaf.tube.low"), { duration: 10000 });
    } catch (err) {
      toast.error(`${t("leaf.tube.failed")} ${errorText(err, t("common.networkError"), t("common.somethingWrong"))}`);
    }
  }

  function afterTube(mm: number | null) {
    setTubeMm(mm);
    if (spots.every((s) => s === "g")) void send(null, mm);
    else setStep("sign");
  }

  async function send(image: string | null, mm: number | null) {
    setBusy(true);
    setProblem(null);
    try {
      await api.diagnose(landId, { spots: spots as SpotLevel[], sign, image, parent_id: parentId });
      if (mm !== null) await saveTube(mm);
      await onDone();
    } catch (err) {
      const code = err instanceof ApiError || err instanceof Error ? err.message : "";
      setProblem(tx(`leaf.err.${code}`, errorText(err, t("common.networkError"), t("common.somethingWrong"))));
      setBusy(false);
    }
  }

  async function takePhoto(e: ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    e.target.value = ""; // the same photo can be picked again after an error
    if (!file) return;
    const image = await toJpeg(file).catch(() => null);
    if (image) await send(image, tubeMm);
    else setProblem(t("leaf.err.bad_image"));
  }

  const stepNo = STEPS.indexOf(step);
  const checked = spots.filter(Boolean).length;

  return (
    <Card className="gap-0 overflow-hidden py-0">
      {/* header: steps and close */}
      <div className="flex items-center gap-3 border-b px-5 py-3">
        <ol className="flex flex-1 items-center gap-2" aria-label={t("leaf.walk.title")}>
          {STEPS.map((s, i) => (
            <li key={s} className="flex min-w-0 flex-1 flex-col gap-1.5" aria-current={i === stepNo ? "step" : undefined}>
              <span className={cn("h-1.5 rounded-full transition-colors", i <= stepNo ? "bg-primary" : "bg-muted")} />
              <span className={cn("hidden truncate text-xs sm:block", i === stepNo ? "font-bold text-foreground" : "text-muted-foreground")}>{t(`leaf.step.${s}`)}</span>
            </li>
          ))}
        </ol>
        <Button type="button" variant="ghost" size="icon" className="size-9 shrink-0" disabled={busy} onClick={onCancel} aria-label={t("leaf.walk.cancel")} title={t("leaf.walk.cancel")}>
          <X />
        </Button>
      </div>

      <CardContent className="grid gap-5 p-5">
        {step === "map" ? (
          <div className="grid items-start gap-5 md:grid-cols-[minmax(0,1fr)_17rem]">
            <FieldMap spots={spots} onPick={setAt} picked={at} />
            {at === null ? (
              <div className="grid gap-4">
                {guide(t("leaf.walk.title"), t("leaf.walk.text"))}
                <div className="grid gap-1.5">
                  <div className="flex justify-between text-xs font-semibold text-muted-foreground">
                    <span>{t("leaf.walk.progress")}</span>
                    <span>
                      {n(checked)}/{n(spots.length)}
                    </span>
                  </div>
                  <div className="h-2 overflow-hidden rounded-full bg-muted">
                    <div className="h-full rounded-full bg-primary transition-all" style={{ width: `${(checked / spots.length) * 100}%` }} />
                  </div>
                </div>
                <ul className="flex flex-wrap gap-1.5">
                  {spots.map((level, i) => (
                    <li key={i} className="flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-xs">
                      <span aria-hidden className="size-2.5 rounded-full" style={{ background: level ? COLOR[level] : "var(--muted-foreground)", opacity: level ? 1 : 0.35 }} />
                      {t("leaf.spot")} {n(i + 1)}
                    </li>
                  ))}
                </ul>
                <Button className="w-full" disabled={spots.includes(null)} onClick={() => setStep("tube")}>
                  {t("leaf.walk.done")}
                </Button>
              </div>
            ) : (
              <div className="grid gap-4">
                <button type="button" onClick={() => setAt(null)} className="flex w-fit cursor-pointer items-center gap-1 text-sm font-semibold text-muted-foreground hover:text-foreground">
                  <ChevronLeft className="size-4" /> {t("common.back")}
                </button>
                {guide(`${t("leaf.spot")} ${n(at + 1)}`, t("leaf.walk.look"))}
                <div className="grid gap-2">
                  {LEVELS.map((level) => (
                    <button
                      key={level}
                      type="button"
                      onClick={() => {
                        setSpots(spots.map((s, i) => (i === at ? level : s)));
                        setAt(null);
                      }}
                      className={cn(
                        "flex min-h-12 cursor-pointer items-center gap-3 rounded-xl border bg-card px-3 text-left text-sm font-semibold transition-colors hover:bg-muted",
                        spots[at] === level && "border-primary ring-1 ring-primary",
                      )}
                    >
                      <span aria-hidden className="size-4 shrink-0 rounded-full" style={{ background: COLOR[level] }} />
                      {t(`leaf.level.${level}`)}
                    </button>
                  ))}
                </div>
              </div>
            )}
          </div>
        ) : null}

        {step === "tube" ? (
          <div className="grid max-w-md gap-4">
            {guide(t("leaf.tube.title"), t("leaf.tube.text"))}
            <div className="grid grid-cols-2 gap-1 rounded-xl bg-muted p-1">
              {[false, true].map((isBelow) => (
                <button
                  key={String(isBelow)}
                  type="button"
                  aria-pressed={below === isBelow}
                  onClick={() => setBelow(isBelow)}
                  className={cn("h-9 cursor-pointer rounded-lg text-sm font-semibold transition-colors", below === isBelow ? "bg-card text-foreground shadow-sm" : "text-muted-foreground")}
                >
                  {t(isBelow ? "leaf.tube.below" : "leaf.tube.above")}
                </button>
              ))}
            </div>
            <label className="grid gap-1.5 text-sm font-semibold">
              {t("leaf.tube.cm")}
              <Input inputMode="decimal" value={depth} onChange={(e) => setDepth(e.target.value)} />
            </label>
            <div className="flex gap-2">
              <Button className="flex-1" disabled={busy || !depthOk} onClick={() => afterTube((below ? -1 : 1) * Math.round(cm! * 10))}>
                {busy ? <Loader2 className="animate-spin" /> : null} {t("leaf.walk.next")}
              </Button>
              <Button type="button" variant="outline" disabled={busy} onClick={() => afterTube(null)}>
                {t("leaf.tube.skip")}
              </Button>
            </div>
          </div>
        ) : null}

        {step === "sign" ? (
          <div className="grid gap-4">
            {guide(t("leaf.sign.title"), t("leaf.sign.text"))}
            <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
              {(Object.keys(SIGNS) as LeafSign[]).map((key) => (
                <button
                  key={key}
                  type="button"
                  aria-pressed={sign === key}
                  onClick={() => setSign(key)}
                  className={cn(
                    "relative grid cursor-pointer gap-2 rounded-xl border bg-card p-3 text-sm font-semibold transition-colors hover:bg-muted",
                    sign === key && "border-primary ring-1 ring-primary",
                  )}
                >
                  {sign === key ? (
                    <span className="absolute top-2 right-2 grid size-5 place-items-center rounded-full bg-primary text-primary-foreground">
                      <Check className="size-3" strokeWidth={3} />
                    </span>
                  ) : null}
                  <svg viewBox="0 0 120 80" aria-hidden className="rounded-lg bg-muted/60">
                    <path d={LEAF} fill="#6aa84f" />
                    {SIGNS[key]}
                  </svg>
                  {t(`leaf.sign.${key}`)}
                </button>
              ))}
            </div>
            <Button className="w-full sm:w-fit" disabled={!sign} onClick={() => setStep("photo")}>
              {t("leaf.walk.next")}
            </Button>
          </div>
        ) : null}

        {step === "photo" ? (
          <div className="grid items-center gap-5 sm:grid-cols-[10rem_minmax(0,1fr)]">
            <FieldMap spots={spots} small />
            <div className="grid gap-4">
              {guide(t("leaf.shot.title"), `${t("leaf.spot")} ${n(worst + 1)}: ${t("leaf.shot.text")}`)}
              <Button asChild className="w-full sm:w-fit">
                <label aria-busy={busy} className={busy ? "pointer-events-none opacity-60" : "cursor-pointer"}>
                  {busy ? <Loader2 className="animate-spin" /> : <Camera />} {t("leaf.take")}
                  <input type="file" accept="image/*" className="sr-only" disabled={busy} onChange={(e) => void takePhoto(e)} />
                </label>
              </Button>
            </div>
          </div>
        ) : null}

        {busy ? (
          <p className="flex items-center gap-2 text-sm text-muted-foreground" role="status">
            <Loader2 className="size-4 animate-spin" /> {t("leaf.looking")}
          </p>
        ) : null}
        {problem ? (
          <Alert variant="destructive">
            <AlertDescription>{problem}</AlertDescription>
          </Alert>
        ) : null}
      </CardContent>
    </Card>
  );
}
