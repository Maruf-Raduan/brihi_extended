"use client";

import { useState, type ChangeEvent } from "react";
import { FileUp, Loader2, Plus, Trash2 } from "lucide-react";
import { toast } from "sonner";

import { ErrorState } from "@/components/app/states";
import { FarmCharts, RangeBar } from "@/components/land/farm-charts";
import { SellCard } from "@/components/land/sell-card";
import { Why } from "@/components/land/why";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Skeleton } from "@/components/ui/skeleton";
import { Textarea } from "@/components/ui/textarea";
import * as api from "@/lib/endpoints";
import { errorText, parseNum, todayISO } from "@/lib/helpers";
import { useI18n } from "@/lib/i18n";
import type { FarmCategory, FarmEntry, FarmKind, FarmRow, FarmSeason, Land, Season } from "@/lib/types";
import { useResource } from "@/lib/use-resource";
import { cn } from "@/lib/utils";

const SEASONS: Season[] = ["Aus", "Aman", "Boro"];
const KINDS: FarmKind[] = ["expense", "income", "harvest"];
const CATEGORIES: FarmCategory[] = ["seed", "fertilizer", "pesticide", "irrigation", "labor", "land_prep", "transport", "other"];
const MAX_FILE = 8 * 1024 * 1024;
const SELECT = "h-10 rounded-xl border border-input bg-background px-2 text-sm";

/** One row being checked by the farmer: numbers stay as typed text until saving. */
interface Draft {
  key: number;
  kind: FarmKind;
  category: FarmCategory;
  item: string;
  entry_date: string;
  qty_kg: string;
  amount_bdt: string;
  uncertain: boolean;
}

let nextKey = 0;
const blank = (): Draft => ({ key: ++nextKey, kind: "expense", category: "fertilizer", item: "", entry_date: "", qty_kg: "", amount_bdt: "", uncertain: false });
const number = (v: string) => {
  const x = parseNum(v);
  return x === null || Number.isNaN(x) || x < 0 ? null : x;
};
const complete = (d: Draft) => (d.kind === "harvest" ? number(d.qty_kg) !== null : number(d.amount_bdt) !== null);

async function base64(file: File): Promise<string> {
  const bytes = new Uint8Array(await file.arrayBuffer());
  let out = "";
  for (let i = 0; i < bytes.length; i += 0x8000) out += String.fromCharCode(...bytes.subarray(i, i + 0x8000));
  return btoa(out);
}

export function FarmTab({ land }: { land: Land }) {
  const { t } = useI18n();
  const records = useResource(() => api.farmRecords(land.id), land.id);
  const [season, setSeason] = useState<Season>("Boro");
  const [year, setYear] = useState(Number(todayISO().slice(0, 4)));
  const [version, setVersion] = useState(0); // bumps the estimate after a change

  const changed = async () => {
    await records.reload();
    setVersion((v) => v + 1);
  };

  if (records.error) return <ErrorState error={records.error} onRetry={() => void records.reload()} />;
  if (!records.data) return <Skeleton className="h-64 w-full" />;

  return (
    <div className="grid gap-4">
      <div className="flex flex-wrap items-center gap-3">
        <label className="flex items-center gap-2 text-sm font-bold">
          {t("farm.season")}
          <select className={SELECT} value={season} onChange={(e) => setSeason(e.target.value as Season)}>
            {SEASONS.map((s) => (
              <option key={s} value={s}>
                {t(`farm.season.${s}`)}
              </option>
            ))}
          </select>
        </label>
        <label className="flex items-center gap-2 text-sm font-bold">
          {t("farm.year")}
          <Input type="number" className="w-28" value={year} min={2000} max={2100} onChange={(e) => setYear(Number(e.target.value))} />
        </label>
      </div>

      <Entry land={land} season={season} year={year} onSaved={changed} />
      <FarmCharts seasons={records.data.seasons} categories={CATEGORIES} />
      <Compare seasons={records.data.seasons} />
      {year >= 2000 && year <= 2100 ? <Estimate key={`${season}-${year}-${version}`} land={land} season={season} year={year} /> : null}
      <SellCard land={land} />
      <Records land={land} entries={records.data.entries} onDeleted={changed} />
    </div>
  );
}

/** Memo or typing: both end in the same editable rows, and nothing is saved before the farmer presses save. */
function Entry({ land, season, year, onSaved }: { land: Land; season: Season; year: number; onSaved: () => Promise<void> }) {
  const { t } = useI18n();
  const [note, setNote] = useState("");
  const [rows, setRows] = useState<Draft[]>([]);
  const [fromMemo, setFromMemo] = useState(false);
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState<string | null>(null);

  const fail = (e: unknown) => setProblem(errorText(e, t("common.networkError"), t("common.somethingWrong")));
  const change = (key: number, patch: Partial<Draft>) => setRows((all) => all.map((r) => (r.key === key ? { ...r, ...patch, uncertain: false } : r)));

  async function read(file: File | null) {
    if (file && file.size > MAX_FILE) return setProblem(t("farm.tooBig"));
    setBusy(true);
    setProblem(null);
    try {
      const res = await api.readMemo(land.id, { year, text: note, file: file ? await base64(file) : null, mime: file?.type || null });
      if (res.rows.length === 0) setProblem(t("farm.nothing"));
      setFromMemo(true);
      setRows((all) => [
        ...all,
        ...res.rows.map((r) => ({ ...blank(), ...r, category: r.category ?? "other", entry_date: r.entry_date ?? "", qty_kg: r.qty_kg?.toString() ?? "", amount_bdt: r.amount_bdt?.toString() ?? "" })),
      ]);
    } catch (e) {
      fail(e);
    } finally {
      setBusy(false);
    }
  }

  function pick(e: ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    e.target.value = "";
    if (file) void read(file);
  }

  async function save() {
    setBusy(true);
    setProblem(null);
    try {
      const entries: FarmRow[] = rows.map((r) => ({
        kind: r.kind,
        category: r.kind === "expense" ? r.category : null,
        item: r.item.trim(),
        entry_date: r.entry_date || null,
        qty_kg: number(r.qty_kg),
        amount_bdt: number(r.amount_bdt),
      }));
      await api.addFarmEntries(land.id, { season, year, source: fromMemo ? "memo" : "manual", entries });
      setRows([]);
      setNote("");
      setFromMemo(false);
      toast.success(t("farm.saved"));
      await onSaved();
    } catch (e) {
      fail(e);
    } finally {
      setBusy(false);
    }
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle>{t("farm.add")}</CardTitle>
        <CardDescription>{t("farm.addSub")}</CardDescription>
      </CardHeader>
      <CardContent className="grid gap-3">
        <Textarea value={note} onChange={(e) => setNote(e.target.value)} placeholder={t("farm.note")} maxLength={4000} aria-label={t("farm.note")} />
        <div className="flex flex-wrap gap-2">
          <Button disabled={busy || !note.trim()} onClick={() => void read(null)}>
            {busy ? <Loader2 className="animate-spin" /> : null} {t("farm.read")}
          </Button>
          <Button asChild variant="outline">
            <label className={busy ? "pointer-events-none opacity-60" : "cursor-pointer"}>
              <FileUp /> {t("farm.file")}
              <input type="file" accept="image/*,application/pdf,audio/*" className="sr-only" disabled={busy} onChange={pick} />
            </label>
          </Button>
          <Button variant="outline" disabled={busy} onClick={() => setRows((all) => [...all, blank()])}>
            <Plus /> {t("farm.manual")}
          </Button>
        </div>
        {problem ? (
          <Alert variant="destructive">
            <AlertDescription>{problem}</AlertDescription>
          </Alert>
        ) : null}

        {rows.length > 0 ? (
          <div className="grid gap-2">
            <p className="text-sm font-bold">{t("farm.check")}</p>
            {rows.map((r) => (
              <div key={r.key} className={cn("grid gap-2 rounded-xl border p-2 sm:grid-cols-3 lg:grid-cols-[repeat(6,1fr)_auto]", r.uncertain && "border-destructive bg-destructive/5")}>
                <select className={SELECT} aria-label={t("farm.kind")} value={r.kind} onChange={(e) => change(r.key, { kind: e.target.value as FarmKind })}>
                  {KINDS.map((k) => (
                    <option key={k} value={k}>
                      {t(`farm.kind.${k}`)}
                    </option>
                  ))}
                </select>
                <select className={SELECT} aria-label={t("farm.category")} disabled={r.kind !== "expense"} value={r.category} onChange={(e) => change(r.key, { category: e.target.value as FarmCategory })}>
                  {CATEGORIES.map((c) => (
                    <option key={c} value={c}>
                      {t(`farm.cat.${c}`)}
                    </option>
                  ))}
                </select>
                <Input aria-label={t("farm.item")} placeholder={t("farm.item")} value={r.item} maxLength={200} onChange={(e) => change(r.key, { item: e.target.value })} />
                <Input type="date" aria-label={t("common.date")} value={r.entry_date} onChange={(e) => change(r.key, { entry_date: e.target.value })} />
                <Input inputMode="decimal" aria-label={t("farm.amount")} placeholder={t("farm.amount")} value={r.amount_bdt} disabled={r.kind === "harvest"} onChange={(e) => change(r.key, { amount_bdt: e.target.value })} />
                <Input inputMode="decimal" aria-label={t("farm.kg")} placeholder={t("farm.kg")} value={r.qty_kg} disabled={r.kind === "expense"} onChange={(e) => change(r.key, { qty_kg: e.target.value })} />
                <Button variant="ghost" size="icon" aria-label={t("farm.remove")} onClick={() => setRows((all) => all.filter((x) => x.key !== r.key))}>
                  <Trash2 />
                </Button>
                {r.uncertain ? <p className="text-xs font-semibold text-destructive sm:col-span-full">{t("farm.uncertain")}</p> : null}
              </div>
            ))}
            <Button className="w-fit" disabled={busy || !rows.every(complete) || !(year >= 2000 && year <= 2100)} onClick={() => void save()}>
              {busy ? <Loader2 className="animate-spin" /> : null} {t("farm.confirm")}
            </Button>
          </div>
        ) : null}
      </CardContent>
    </Card>
  );
}

function Compare({ seasons }: { seasons: FarmSeason[] }) {
  const { t, n } = useI18n();
  if (seasons.length === 0) return null;
  const money = (v: number | null) => (v === null ? "—" : `৳${n(v, 0)}`);
  /** The same season one year earlier: the only fair thing to compare a season with. */
  const before = (s: FarmSeason) => seasons.find((o) => o.season === s.season && o.year === s.year - 1);
  return (
    <Card>
      <CardHeader>
        <CardTitle>{t("farm.compare")}</CardTitle>
        <CardDescription>{t("farm.compareSub")}</CardDescription>
      </CardHeader>
      <CardContent className="grid gap-4">
        <div className="overflow-x-auto">
          <table className="w-full min-w-[34rem] text-right text-sm">
            <thead>
              <tr className="text-muted-foreground">
                <th className="py-1 text-left">{t("farm.season")}</th>
                <th>{t("farm.cost")}</th>
                <th>{t("farm.harvest")}</th>
                <th>{t("farm.revenue")}</th>
                <th>{t("farm.profit")}</th>
                <th>{t("farm.perKg")}</th>
              </tr>
            </thead>
            <tbody>
              {seasons.map((s) => {
                const old = before(s)?.cost;
                const diff = s.cost && old ? ((s.cost - old) / old) * 100 : null;
                return (
                  <tr key={`${s.year}-${s.season}`} className="border-t">
                    <th className="py-2 text-left">
                      {t(`farm.season.${s.season}`)} {n(s.year, 0).replace(/,/g, "")}
                    </th>
                    <td>
                      {money(s.cost)}
                      {diff !== null ? <span className="block text-xs text-muted-foreground">{`${diff > 0 ? "+" : ""}${n(diff, 1)}%`}</span> : null}
                    </td>
                    <td>{s.harvest_kg === null ? "—" : `${n(s.harvest_kg, 0)} ${t("farm.kgUnit")}`}</td>
                    <td>{money(s.revenue)}</td>
                    <td className={cn("font-bold", s.profit !== null && s.profit < 0 && "text-destructive")}>{money(s.profit)}</td>
                    <td>{s.cost_per_kg === null ? "—" : `৳${n(s.cost_per_kg, 1)}`}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>

      </CardContent>
    </Card>
  );
}

function Estimate({ land, season, year }: { land: Land; season: Season; year: number }) {
  const { t, n } = useI18n();
  const estimate = useResource(() => api.farmForecast(land.id, season, year), `${land.id}-${season}-${year}`);
  const money = (v: number) => `৳${n(v, 0)}`;

  return (
    <Card>
      <CardHeader>
        <CardTitle>
          {t("farm.estimate")}: {t(`farm.season.${season}`)} {n(year, 0).replace(/,/g, "")}
        </CardTitle>
        <CardDescription>{t("farm.synthetic")}</CardDescription>
      </CardHeader>
      <CardContent className="grid gap-3">
        {estimate.error ? (
          <ErrorState error={estimate.error} onRetry={() => void estimate.reload()} />
        ) : !estimate.data ? (
          <Skeleton className="h-32 w-full" />
        ) : (
          <>
            <div className="grid grid-cols-3 gap-2 text-center">
              {(["low", "expected", "high"] as const).map((k) => (
                <div key={k} className={cn("rounded-xl bg-muted p-3", k === "expected" && "ring-2 ring-primary")}>
                  <p className="text-xs text-muted-foreground">{t(`farm.${k}`)}</p>
                  <p className="text-lg font-extrabold">{money(estimate.data!.total[k])}</p>
                </div>
              ))}
            </div>
            <RangeBar estimate={estimate.data} />
            <div className="flex flex-wrap items-center gap-2 text-sm">
              <Badge variant="warning">{t(`farm.confidence.${estimate.data.confidence}`)}</Badge>
              {estimate.data.own_average === null ? (
                <span>{t("farm.noHistory")}</span>
              ) : (
                <span>
                  {t("farm.ownAverage")} ({n(estimate.data.seasons_used, 0)}): <b>{money(estimate.data.own_average)}</b>
                </span>
              )}
            </div>
            <div className="grid gap-2 rounded-xl border p-3">
              <p className="text-sm font-bold">{t("why.title")}</p>
              <p className="text-xs text-muted-foreground">
                {t(estimate.data.why.start_is_own ? "why.startOwn" : "why.startTypical")}: <b>{money(estimate.data.why.start)}</b>
              </p>
              <Why effects={estimate.data.why.effects} />
              <p className="text-xs text-muted-foreground">{t("why.note")}</p>
            </div>
            <dl className="grid grid-cols-2 gap-x-6 gap-y-1 text-sm sm:grid-cols-4">
              {CATEGORIES.map((c) => (
                <div key={c} className="flex justify-between gap-2 border-b py-1">
                  <dt>{t(`farm.cat.${c}`)}</dt>
                  <dd className="font-bold">{money(estimate.data!.by_category[c])}</dd>
                </div>
              ))}
            </dl>
          </>
        )}
      </CardContent>
    </Card>
  );
}

function Records({ land, entries, onDeleted }: { land: Land; entries: FarmEntry[]; onDeleted: () => Promise<void> }) {
  const { t, n, d } = useI18n();
  if (entries.length === 0) return <p className="text-sm text-muted-foreground">{t("farm.empty")}</p>;

  async function remove(id: string) {
    try {
      await api.deleteFarmEntry(land.id, id);
      await onDeleted();
    } catch (e) {
      toast.error(errorText(e, t("common.networkError"), t("common.somethingWrong")));
    }
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle>{t("farm.records")}</CardTitle>
      </CardHeader>
      <CardContent className="grid max-h-96 gap-1 overflow-y-auto">
        {entries.map((e) => (
          <div key={e.id} className="flex items-center gap-2 border-b py-1 text-sm">
            <span className="min-w-0 flex-1">
              <b>{e.kind === "expense" ? t(`farm.cat.${e.category ?? "other"}`) : t(`farm.kind.${e.kind}`)}</b> {e.item}
              <span className="block text-xs text-muted-foreground">
                {t(`farm.season.${e.season}`)} {n(e.year, 0).replace(/,/g, "")}
                {e.entry_date ? ` · ${d(e.entry_date)}` : ""} · {t(`farm.source.${e.source}`)}
              </span>
            </span>
            <span className="text-right">
              {e.amount_bdt !== null ? <span className="block">৳{n(e.amount_bdt, 0)}</span> : null}
              {e.qty_kg !== null ? (
                <span className="block">
                  {n(e.qty_kg, 0)} {t("farm.kgUnit")}
                </span>
              ) : null}
            </span>
            <Button variant="ghost" size="icon" aria-label={t("farm.remove")} onClick={() => void remove(e.id)}>
              <Trash2 />
            </Button>
          </div>
        ))}
      </CardContent>
    </Card>
  );
}
