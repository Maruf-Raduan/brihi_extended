"use client";

import { useI18n } from "@/lib/i18n";
import type { ShapEffect } from "@/lib/types";

/** SHAP effects as bars from a middle line: right pushes the estimate up, left pulls it down. */
export function Why({ effects }: { effects: ShapEffect[] }) {
  const { t, n } = useI18n();
  const widest = Math.max(...effects.map((e) => Math.abs(e.pct)), 1);
  return (
    <ul className="grid gap-1 text-xs">
      {effects.map((e) => (
        <li key={e.factor} className="grid grid-cols-[11rem_1fr_4rem] items-center gap-2">
          <span>{t(`why.${e.factor}`)}</span>
          <span aria-hidden className="relative h-3 border-l border-r border-transparent">
            <span className="absolute inset-y-0 left-1/2 w-px bg-border" />
            <span
              className={`absolute inset-y-0 rounded ${e.pct >= 0 ? "bg-[#eb6834] dark:bg-[#d95926]" : "bg-[#2a78d6] dark:bg-[#3987e5]"}`}
              style={{ width: `${(Math.abs(e.pct) / widest) * 50}%`, left: e.pct >= 0 ? "50%" : undefined, right: e.pct >= 0 ? undefined : "50%" }}
            />
          </span>
          <span className="text-right font-bold">{`${e.pct > 0 ? "+" : ""}${n(e.pct, 1)}%`}</span>
        </li>
      ))}
    </ul>
  );
}
