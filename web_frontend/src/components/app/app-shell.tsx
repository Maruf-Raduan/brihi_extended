"use client";

import { useEffect, type ReactNode } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { LayoutDashboard, LogOut, MessageCircle, Settings, Sprout } from "lucide-react";

import { Brand } from "@/components/app/brand";
import { LangToggle } from "@/components/app/lang-toggle";
import { Skeleton } from "@/components/ui/skeleton";
import { useAuth } from "@/lib/auth";
import { useI18n } from "@/lib/i18n";
import type { TKey } from "@/lib/i18n-en";
import { cn } from "@/lib/utils";

const NAV: Array<{ href: string; key: TKey; icon: typeof Sprout }> = [
  { href: "/dashboard", key: "nav.dashboard", icon: LayoutDashboard },
  { href: "/lands", key: "nav.lands", icon: Sprout },
  { href: "/chat", key: "nav.chat", icon: MessageCircle },
  { href: "/settings", key: "nav.settings", icon: Settings },
];

export function AppShell({ children }: { children: ReactNode }) {
  const { user, status, logout } = useAuth();
  const { t } = useI18n();
  const router = useRouter();
  const pathname = usePathname();

  useEffect(() => {
    if (status === "anon") router.replace("/login");
  }, [status, router]);

  if (status !== "authed" || !user) {
    return (
      <div className="mx-auto flex min-h-dvh max-w-md flex-col justify-center gap-3 p-6" aria-busy="true">
        <Skeleton className="h-10 w-40" />
        <Skeleton className="h-32 w-full" />
        <Skeleton className="h-32 w-full" />
        <span className="sr-only">{t("common.loading")}</span>
      </div>
    );
  }

  const isActive = (href: string) => pathname === href || pathname.startsWith(`${href}/`);

  return (
    <div className="min-h-dvh lg:grid lg:grid-cols-[16rem_1fr]">
      <a href="#main" className="sr-only focus:not-sr-only focus:fixed focus:top-2 focus:left-2 focus:z-50 focus:rounded-md focus:bg-card focus:px-3 focus:py-2">
        {t("nav.skip")}
      </a>

      {/* desktop sidebar */}
      <aside className="sticky top-0 hidden h-dvh flex-col gap-6 border-r bg-sidebar p-4 text-sidebar-foreground lg:flex">
        <Brand href="/dashboard" className="px-2" />
        <nav className="flex flex-1 flex-col gap-1" aria-label="Main">
          {NAV.map(({ href, key, icon: Icon }) => (
            <Link
              key={href}
              href={href}
              aria-current={isActive(href) ? "page" : undefined}
              className={cn(
                "flex min-h-11 items-center gap-3 rounded-lg px-3 py-2.5 text-sm transition-colors",
                isActive(href) ? "bg-leaf-deep font-bold text-white dark:bg-accent" : "font-medium text-sidebar-foreground hover:bg-accent",
              )}
            >
              <Icon className="size-[18px]" />
              {t(key)}
              {isActive(href) ? <span className="ml-auto size-2 rounded-full bg-lime" aria-hidden /> : null}
              {key === "nav.chat" && !isActive(href) ? <span className="ml-auto rounded-full bg-accent px-2 text-xs font-bold text-primary">{t("nav.new")}</span> : null}
            </Link>
          ))}
        </nav>
        <div className="flex flex-col gap-3 border-t pt-4">
          <LangToggle className="w-fit" />
          <div className="flex items-center gap-3">
            <span className="grid size-9 shrink-0 place-items-center rounded-full bg-secondary text-sm font-bold text-secondary-foreground" aria-hidden>
              {user.full_name.trim().charAt(0).toUpperCase()}
            </span>
            <div className="min-w-0 flex-1">
              <p className="truncate text-sm font-bold">{user.full_name}</p>
              <p className="truncate text-xs text-muted-foreground">{user.phone}</p>
            </div>
            <button type="button" onClick={logout} className="cursor-pointer rounded-lg p-2 text-muted-foreground hover:bg-muted" aria-label={t("nav.logout")} title={t("nav.logout")}>
              <LogOut className="size-4" />
            </button>
          </div>
        </div>
      </aside>

      <div className="flex min-w-0 flex-col">
        {/* mobile top bar */}
        <header className="sticky top-0 z-30 flex items-center justify-between gap-3 border-b bg-card/95 px-4 py-2.5 backdrop-blur lg:hidden">
          <Brand href="/dashboard" />
          <div className="flex items-center gap-2">
            <LangToggle />
            <button type="button" onClick={logout} className="rounded-lg p-2 text-muted-foreground hover:bg-accent" aria-label={t("nav.logout")}>
              <LogOut className="size-4" />
            </button>
          </div>
        </header>

        <main id="main" className="mx-auto w-full max-w-7xl flex-1 px-4 pt-5 pb-28 sm:px-6 lg:px-10 lg:pt-9 lg:pb-12">
          {children}
        </main>

        {/* mobile bottom nav */}
        <nav className="fixed inset-x-0 bottom-0 z-30 border-t bg-card/95 pb-[env(safe-area-inset-bottom)] backdrop-blur lg:hidden" aria-label="Main">
          <ul className="mx-auto grid max-w-lg grid-cols-4">
            {NAV.map(({ href, key, icon: Icon }) => (
              <li key={href}>
                <Link
                  href={href}
                  aria-current={isActive(href) ? "page" : undefined}
                  className={cn("flex flex-col items-center gap-0.5 px-1 py-2 text-xs leading-tight font-semibold", isActive(href) ? "text-foreground" : "text-muted-foreground")}
                >
                  <span className={cn("rounded-full px-4 py-1 transition-colors", isActive(href) && "bg-secondary")}>
                    <Icon className="size-5" />
                  </span>
                  <span className="max-w-full truncate">{t(key)}</span>
                </Link>
              </li>
            ))}
          </ul>
        </nav>
      </div>
    </div>
  );
}
