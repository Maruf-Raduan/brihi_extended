"use client";

import { Check } from "lucide-react";

import { useI18n } from "@/lib/i18n";
import type { TKey } from "@/lib/i18n-en";
import { cn } from "@/lib/utils";

/** Step indicator for multi-step dialogs: numbered circles with labels, a tick on completed steps, and a jump back to
 * any step that can be reached. Only the current step's label shows on small screens. */
export function Stepper({ steps, step, valid, busy, onGo }: {
  steps: readonly { key: TKey }[];
  step: number;
  /** completion of each step; a step can be entered only when every step before it is valid */
  valid: boolean[];
  busy?: boolean;
  onGo: (i: number) => void;
}) {
  const { t, n } = useI18n();
  const last = steps.length - 1;
  const canReach = (i: number) => valid.slice(0, i).every(Boolean);
  const label = t("lands.step.of", { n: n(step + 1, 0), total: n(steps.length, 0) });

  return (
    <nav aria-label={label}>
      <ol className="flex items-center gap-2">
        {steps.map((s, i) => {
          const done = i < step && valid[i];
          const current = i === step;
          return (
            <li key={s.key} className={cn("flex items-center gap-2", i < last && "flex-1")}>
              <button
                type="button"
                onClick={() => onGo(i)}
                disabled={!canReach(i) || busy}
                aria-current={current ? "step" : undefined}
                className="flex items-center gap-2 rounded-full text-sm outline-none focus-visible:ring-2 focus-visible:ring-ring disabled:cursor-not-allowed"
              >
                <span
                  className={cn(
                    "flex size-7 shrink-0 items-center justify-center rounded-full border text-xs font-bold transition-colors",
                    current && "border-primary bg-primary text-primary-foreground",
                    done && "border-primary bg-primary/10 text-primary",
                    !current && !done && "border-border text-muted-foreground",
                  )}
                >
                  {done ? <Check className="size-4" aria-hidden /> : n(i + 1, 0)}
                </span>
                <span className={cn("whitespace-nowrap", current ? "font-semibold" : "hidden text-muted-foreground sm:inline")}>{t(s.key)}</span>
              </button>
              {i < last ? <span aria-hidden className={cn("h-px flex-1", i < step ? "bg-primary" : "bg-border")} /> : null}
            </li>
          );
        })}
      </ol>
      <p className="mt-2 text-xs text-muted-foreground sm:hidden">{label}</p>
    </nav>
  );
}
