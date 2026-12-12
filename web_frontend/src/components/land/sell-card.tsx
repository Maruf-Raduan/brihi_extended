"use client";

import { useState, type FormEvent } from "react";
import { Loader2 } from "lucide-react";
import { CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

import { Why } from "@/components/land/why";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import * as api from "@/lib/endpoints";
import { errorText, parseNum } from "@/lib/helpers";
import { useI18n } from "@/lib/i18n";
import type { Land, SellAdvice } from "@/lib/types";
import { useResource } from "@/lib/use-resource";
import { cn } from "@/lib/utils";

const FIELDS = ["price", "months", "storage", "loss", "interest"] as const;
// 1% weight loss a month is our starting guess; the farmer can change it
const START: Record<(typeof FIELDS)[number], string> = { price: "", months: "2", storage: "0", loss: "1", interest: "0" };

export function SellCard({ land }: { land: Land }) {
  const { t, n, lang } = useI18n();
  const prices = useResource(() => api.ricePrices(), "rice");
  const [form, setForm] = useState(START);
  const [advice, setAdvice] = useState<SellAdvice | null>(null);
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState<string | null>(null);

  const values = Object.fromEntries(FIELDS.map((k) => [k, parseNum(form[k])])) as Record<(typeof FIELDS)[number], number | null>;
  const valid =
    FIELDS.every((k) => values[k] !== null && !Number.isNaN(values[k]) && values[k]! >= 0) &&
    values.price! > 0 && [1, 2, 3].includes(values.months!) && values.loss! <= 20 && values.interest! <= 20;
  const money = (v: number) => `৳${n(v, 0)}`;
  const month = (m: string) => new Intl.DateTimeFormat(lang === "bn" ? "bn-BD" : "en-GB", { month: "short", year: "2-digit" }).format(new Date(`${m}-15`));

  async function submit(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setProblem(null);
    try {
      setAdvice(await api.sellOrKeep(land.id, values as Record<(typeof FIELDS)[number], number>));
    } catch (err) {
      setAdvice(null);
      setProblem(errorText(err, t("common.networkError"), t("common.somethingWrong")));
    } finally {
      setBusy(false);
    }
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle>{t("sell.title")}</CardTitle>
      </CardHeader>
      <CardContent className="grid gap-4">
        <form onSubmit={submit} className="grid gap-3 sm:grid-cols-5" noValidate>
          {FIELDS.map((k) => (
            <label key={k} className="grid content-between gap-1 text-xs font-bold">
              {t(`sell.${k}`)}
              <Input
                inputMode="decimal"
                value={form[k]}
                onChange={(e) => {
                  setForm({ ...form, [k]: e.target.value });
                  setAdvice(null); // an answer to other numbers must not stay on screen
                }}
              />
            </label>
          ))}
          <Button type="submit" className="w-fit sm:col-span-5" disabled={busy || !valid}>
            {busy ? <Loader2 className="animate-spin" /> : null} {t("sell.check")}
          </Button>
        </form>
        {problem ? (
          <Alert variant="destructive">
            <AlertDescription>{problem}</AlertDescription>
          </Alert>
        ) : null}

        {advice ? (
          <div className="grid gap-2 rounded-xl bg-muted p-3 text-sm" role="status">
            <p className={cn("text-lg font-extrabold", advice.margin_now !== null && advice.margin_now < 0 && "text-destructive")}>
              {advice.cost_per_maund === null
                ? t("sell.noCost")
                : `${t(advice.margin_now! >= 0 ? "sell.gain" : "sell.lossNow")}: ${money(Math.abs(advice.margin_now!))} (${t("sell.cost")} ${money(advice.cost_per_maund)})`}
            </p>
            <p>
              {t("sell.needed")}: <b>{money(advice.needed)}</b>
            </p>
            {advice.later ? (
              <p>
                {t("sell.range")}: <b>{money(advice.later.low)} – {money(advice.later.high)}</b>
              </p>
            ) : null}
            <p className="font-bold">{t(`sell.verdict.${advice.verdict}`)}</p>
            {advice.why ? (
              <details className="border-t pt-2">
                <summary className="cursor-pointer text-sm font-bold">{t("why.ask")}</summary>
                <div className="mt-2">
                  <Why effects={advice.why} />
                </div>
              </details>
            ) : null}
          </div>
        ) : null}

        {prices.data ? (
          <figure className="grid gap-1">
            <figcaption className="text-sm font-bold">
              {t("sell.chart")} ({month(prices.data.until)})
            </figcaption>
            <div className="h-56 w-full text-xs [--price:#2a78d6] dark:[--price:#3987e5]">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={prices.data.history} margin={{ top: 8, right: 16, left: 0, bottom: 0 }}>
                  <CartesianGrid vertical={false} stroke="currentColor" strokeOpacity={0.12} />
                  <XAxis dataKey="month" tickLine={false} tick={{ fill: "currentColor" }} tickFormatter={month} minTickGap={32} />
                  <YAxis width={36} tickLine={false} axisLine={false} domain={["auto", "auto"]} tick={{ fill: "currentColor" }} tickFormatter={(v: number) => n(v, 0)} />
                  <Tooltip labelFormatter={(m) => month(String(m))} formatter={(v) => [`৳${n(Number(v), 1)}`, t("sell.perKg")]} contentStyle={{ background: "var(--color-card)", borderColor: "var(--color-border)", borderRadius: 12 }} />
                  <Line type="monotone" dataKey="taka_per_kg" stroke="var(--price)" strokeWidth={2} dot={false} activeDot={{ r: 5 }} animationDuration={1500} />
                </LineChart>
              </ResponsiveContainer>
            </div>
            <p className="text-xs text-muted-foreground">{t("sell.source")}</p>
          </figure>
        ) : null}
      </CardContent>
    </Card>
  );
}
