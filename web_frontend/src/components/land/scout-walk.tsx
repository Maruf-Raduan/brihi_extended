"use client";

import { useState, type ChangeEvent, type ReactNode } from "react";
import { Camera, Loader2, Volume2 } from "lucide-react";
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
const COLOR: Record<SpotLevel, string> = { g: "#2e8b3d", y: "#e0a100", r: "#c8372d" };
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
export function FieldMap({ spots, onPick, small }: { spots: (SpotLevel | null)[]; onPick?: (i: number) => void; small?: boolean }) {
  const { t, n } = useI18n();
  const next = spots.indexOf(null);
  return (
    <div
      className={cn("relative w-full max-w-sm rounded-2xl border-4 border-[#8a6d3b]", small ? "h-28 max-w-44" : "h-64")}
      style={{ background: "repeating-linear-gradient(90deg,#cfe8b5 0 10px,#bfdf9f 10px 20px)" }}
    >
      {PLACES.map(([x, y], i) => (
        <button
          key={i}
          type="button"
          disabled={!onPick}
          onClick={() => onPick?.(i)}
          aria-label={`${t("leaf.spot")} ${n(i + 1)}${spots[i] ? `: ${t(`leaf.level.${spots[i]}`)}` : ""}`}
          className={cn(
            "absolute -translate-x-1/2 -translate-y-1/2 rounded-full border-2 border-white font-bold text-white shadow",
            small ? "size-6 text-xs" : "size-14 text-lg",
            onPick && i === next && "animate-pulse ring-4 ring-primary",
          )}
          style={{ left: `${x}%`, top: `${y}%`, background: spots[i] ? COLOR[spots[i]!] : "#8a9385" }}
        >
          {n(i + 1)}
        </button>
      ))}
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
    <div className="grid gap-2">
      <h2 className="text-lg font-extrabold">{title}</h2>
      <p className="text-sm">{text}</p>
      <Button type="button" variant="ghost" size="sm" className="w-fit" onClick={() => say(`${title}। ${text}`)}>
        <Volume2 /> {t("leaf.listen")}
      </Button>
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

  return (
    <Card>
      <CardContent className="grid justify-items-start gap-4">
        {step === "map" && at === null ? (
          <>
            {guide(t("leaf.walk.title"), t("leaf.walk.text"))}
            <FieldMap spots={spots} onPick={setAt} />
            <Button disabled={spots.includes(null)} onClick={() => setStep("tube")}>
              {t("leaf.walk.done")}
            </Button>
          </>
        ) : null}

        {step === "map" && at !== null ? (
          <>
            {guide(`${t("leaf.spot")} ${n(at + 1)}`, t("leaf.walk.look"))}
            <div className="grid w-full max-w-sm gap-2">
              {LEVELS.map((level) => (
                <Button
                  key={level}
                  variant="outline"
                  className="h-auto justify-start gap-3 py-4"
                  onClick={() => {
                    setSpots(spots.map((s, i) => (i === at ? level : s)));
                    setAt(null);
                  }}
                >
                  <span aria-hidden className="size-7 rounded-full" style={{ background: COLOR[level] }} />
                  {t(`leaf.level.${level}`)}
                </Button>
              ))}
            </div>
          </>
        ) : null}

        {step === "tube" ? (
          <>
            {guide(t("leaf.tube.title"), t("leaf.tube.text"))}
            <div className="grid w-full max-w-sm grid-cols-2 gap-2">
              {[false, true].map((isBelow) => (
                <Button key={String(isBelow)} type="button" variant={below === isBelow ? "default" : "outline"} aria-pressed={below === isBelow} onClick={() => setBelow(isBelow)}>
                  {t(isBelow ? "leaf.tube.below" : "leaf.tube.above")}
                </Button>
              ))}
            </div>
            <label className="grid w-full max-w-sm gap-1 text-sm font-bold">
              {t("leaf.tube.cm")}
              <Input inputMode="decimal" value={depth} onChange={(e) => setDepth(e.target.value)} />
            </label>
            <div className="flex flex-wrap gap-2">
              <Button disabled={busy || !depthOk} onClick={() => afterTube((below ? -1 : 1) * Math.round(cm! * 10))}>
                {busy ? <Loader2 className="animate-spin" /> : null} {t("leaf.walk.next")}
              </Button>
              <Button type="button" variant="outline" disabled={busy} onClick={() => afterTube(null)}>
                {t("leaf.tube.skip")}
              </Button>
            </div>
          </>
        ) : null}

        {step === "sign" ? (
          <>
            {guide(t("leaf.sign.title"), t("leaf.sign.text"))}
            <div className="grid w-full max-w-sm grid-cols-2 gap-2">
              {(Object.keys(SIGNS) as LeafSign[]).map((key) => (
                <button
                  key={key}
                  type="button"
                  aria-pressed={sign === key}
                  onClick={() => setSign(key)}
                  className={cn("grid gap-1 rounded-xl border p-2 text-sm font-bold", sign === key && "bg-muted ring-2 ring-primary")}
                >
                  <svg viewBox="0 0 120 80" aria-hidden>
                    <path d={LEAF} fill="#6aa84f" />
                    {SIGNS[key]}
                  </svg>
                  {t(`leaf.sign.${key}`)}
                </button>
              ))}
            </div>
            <Button disabled={!sign} onClick={() => setStep("photo")}>
              {t("leaf.walk.next")}
            </Button>
          </>
        ) : null}

        {step === "photo" ? (
          <>
            {guide(t("leaf.shot.title"), `${t("leaf.spot")} ${n(worst + 1)}: ${t("leaf.shot.text")}`)}
            <FieldMap spots={spots} small />
            <Button asChild>
              <label aria-busy={busy} className={busy ? "pointer-events-none opacity-60" : "cursor-pointer"}>
                {busy ? <Loader2 className="animate-spin" /> : <Camera />} {t("leaf.take")}
                <input type="file" accept="image/*" className="sr-only" disabled={busy} onChange={(e) => void takePhoto(e)} />
              </label>
            </Button>
          </>
        ) : null}

        {busy ? (
          <p className="text-sm text-muted-foreground" role="status">
            {t("leaf.looking")}
          </p>
        ) : null}
        {problem ? (
          <Alert variant="destructive">
            <AlertDescription>{problem}</AlertDescription>
          </Alert>
        ) : null}
        <Button type="button" variant="link" size="sm" className="px-0" disabled={busy} onClick={onCancel}>
          {t("leaf.walk.cancel")}
        </Button>
      </CardContent>
    </Card>
  );
}
