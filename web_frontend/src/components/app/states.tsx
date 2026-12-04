"use client";

import type { ReactNode } from "react";
import { AlertTriangle, Inbox } from "lucide-react";

import { Button } from "@/components/ui/button";
import { ApiError } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import { errorText } from "@/lib/helpers";

export function EmptyState({ title, body, action, icon }: { title: string; body?: string; action?: ReactNode; icon?: ReactNode }) {
  return (
    <div className="flex flex-col items-center gap-3 rounded-2xl border border-dashed bg-card/60 px-6 py-10 text-center">
      <div className="grid size-12 place-items-center rounded-full bg-accent text-accent-foreground">{icon ?? <Inbox className="size-6" />}</div>
      <h3 className="text-base font-bold">{title}</h3>
      {body ? <p className="max-w-md text-sm text-muted-foreground">{body}</p> : null}
      {action}
    </div>
  );
}

export function ErrorState({ error, onRetry }: { error: unknown; onRetry?: () => void }) {
  const { t } = useI18n();
  const status = error instanceof ApiError ? error.status : undefined;
  return (
    <div role="alert" className="flex flex-col items-center gap-3 rounded-2xl border border-destructive/30 bg-destructive/5 px-6 py-8 text-center">
      <AlertTriangle className="size-7 text-destructive" />
      <p className="max-w-md text-sm font-semibold text-destructive">{errorText(error, t("common.networkError"), t("common.somethingWrong"))}</p>
      {status ? <p className="text-xs text-muted-foreground">HTTP {status}</p> : null}
      {onRetry ? (
        <Button variant="outline" size="sm" onClick={onRetry}>
          {t("common.retry")}
        </Button>
      ) : null}
    </div>
  );
}
