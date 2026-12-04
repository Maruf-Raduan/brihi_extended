"use client";

import { CheckCircle2, XCircle } from "lucide-react";

import { LangToggle } from "@/components/app/lang-toggle";
import { PageHeader } from "@/components/app/page-header";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { API_BASE_URL } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import * as api from "@/lib/endpoints";
import { useI18n } from "@/lib/i18n";
import { useTheme, type Theme } from "@/lib/theme";
import { useResource } from "@/lib/use-resource";

export default function SettingsPage() {
  const { t } = useI18n();
  const { user, logout } = useAuth();
  const { theme, setTheme } = useTheme();
  const health = useResource(() => api.health(), "health");

  return (
    <>
      <PageHeader title={t("set.title")} />
      <div className="grid max-w-2xl gap-5">
        <Card>
          <CardHeader>
            <CardTitle>{t("set.profile")}</CardTitle>
          </CardHeader>
          <CardContent className="grid gap-1">
            <p className="text-lg font-extrabold">{user?.full_name}</p>
            <p className="text-muted-foreground">{user?.phone}</p>
            <div className="mt-3">
              <Button variant="outline" onClick={logout}>
                {t("nav.logout")}
              </Button>
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>{t("set.language")}</CardTitle>
          </CardHeader>
          <CardContent className="flex flex-wrap items-center gap-3">
            <LangToggle />
            <span className="text-sm text-muted-foreground">{t("set.languageHint")}</span>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>{t("set.theme")}</CardTitle>
          </CardHeader>
          <CardContent className="flex flex-wrap gap-2" role="group" aria-label={t("set.theme")}>
            {(["light", "dark", "system"] as Theme[]).map((x) => (
              <Button key={x} variant={theme === x ? "default" : "outline"} size="sm" aria-pressed={theme === x} onClick={() => setTheme(x)}>
                {t(`set.theme.${x}`)}
              </Button>
            ))}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>{t("set.api")}</CardTitle>
          </CardHeader>
          <CardContent className="grid gap-2 text-sm">
            <p className="font-mono text-xs break-all text-muted-foreground">{API_BASE_URL}</p>
            {health.loading ? (
              <p>{t("common.loading")}</p>
            ) : health.data ? (
              <p className="flex items-center gap-2 font-semibold text-success">
                <CheckCircle2 className="size-4" /> {t("set.apiOk", { version: health.data.version })}
              </p>
            ) : (
              <p className="flex items-center gap-2 font-semibold text-destructive">
                <XCircle className="size-4" /> {t("set.apiFail", { url: API_BASE_URL })}
              </p>
            )}
          </CardContent>
        </Card>
      </div>
    </>
  );
}
