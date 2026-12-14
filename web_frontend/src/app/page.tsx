"use client";

import Image from "next/image";
import Link from "next/link";
import { ArrowRight, BookMarked, Droplets, FlaskConical, Wheat } from "lucide-react";

import { Brand } from "@/components/app/brand";
import { LangToggle } from "@/components/app/lang-toggle";
import { Button } from "@/components/ui/button";
import { useAuth } from "@/lib/auth";
import { useI18n } from "@/lib/i18n";

export default function LandingPage() {
  const { t } = useI18n();
  const { status } = useAuth();
  const authed = status === "authed";

  const features = [
    { icon: FlaskConical, title: t("landing.f1.title"), body: t("landing.f1.body") },
    { icon: Droplets, title: t("landing.f2.title"), body: t("landing.f2.body") },
    { icon: Wheat, title: t("landing.f3.title"), body: t("landing.f3.body") },
    { icon: BookMarked, title: t("landing.f4.title"), body: t("landing.f4.body") },
  ];

  return (
    <div className="flex min-h-dvh flex-col">
      <header className="mx-auto flex w-full max-w-6xl items-center justify-between gap-3 px-4 py-4 sm:px-6">
        <Brand />
        <div className="flex items-center gap-2">
          <Link href="/docs" className="rounded-full px-3 py-1.5 text-sm font-semibold text-muted-foreground hover:bg-accent hover:text-foreground">
            {t("nav.docs")}
          </Link>
          <LangToggle />
          <Button asChild variant="outline" className="hidden sm:inline-flex">
            <Link href={authed ? "/dashboard" : "/login"}>{authed ? t("nav.dashboard") : t("auth.login")}</Link>
          </Button>
        </div>
      </header>

      <section className="mx-auto grid w-full max-w-6xl items-center gap-8 px-4 pt-4 pb-12 sm:px-6 lg:grid-cols-[1.1fr_0.9fr] lg:gap-14 lg:pt-10 lg:pb-20">
        <div className="flex flex-col items-start gap-6">
          <span className="inline-flex items-center gap-2 rounded-full bg-accent px-3.5 py-1.5 text-xs font-bold text-accent-foreground">
            <span className="size-2 rounded-full bg-lime" /> {t("brand.tagline")}
          </span>
          <h1 className="text-4xl leading-[1.25] font-extrabold tracking-tight text-primary sm:text-5xl lg:text-6xl">{t("landing.heroTitle")}</h1>
          <p className="max-w-xl text-base text-muted-foreground sm:text-lg">{t("landing.heroSub")}</p>
          <div className="flex flex-wrap gap-3">
            <Button asChild size="lg">
              <Link href={authed ? "/dashboard" : "/register"}>
                {authed ? t("nav.dashboard") : t("landing.cta")} <ArrowRight />
              </Link>
            </Button>
            {!authed ? (
              <Button asChild size="lg" variant="outline">
                <Link href="/login">{t("auth.login")}</Link>
              </Button>
            ) : null}
          </div>
        </div>

        <div className="relative mx-auto w-full max-w-md lg:max-w-none">
          <div className="relative aspect-[4/5] overflow-hidden rounded-[2rem] shadow-xl ring-1 ring-black/5">
            <Image src="/brand-hero.jpg" alt="ব্রীহি brihi" fill priority sizes="(min-width: 1024px) 40vw, 90vw" className="object-cover" />
          </div>
          <div className="absolute -bottom-5 -left-3 flex items-center gap-3 rounded-2xl border bg-card px-4 py-3 shadow-lg sm:-left-8">
            <span className="grid size-10 place-items-center rounded-xl bg-primary text-primary-foreground">
              <Droplets className="size-5" />
            </span>
            <div className="text-sm leading-tight">
              <p className="font-extrabold">{t("irr.yes")}</p>
              <p className="text-xs text-muted-foreground">AWD · FAO-56</p>
            </div>
          </div>
        </div>
      </section>

      <section className="border-y bg-card/70">
        <div className="mx-auto grid w-full max-w-6xl gap-5 px-4 py-12 sm:grid-cols-2 sm:px-6 lg:grid-cols-4">
          {features.map(({ icon: Icon, title, body }) => (
            <article key={title} className="flex flex-col gap-3 rounded-2xl border bg-background p-5">
              <span className="grid size-11 place-items-center rounded-xl bg-accent text-primary">
                <Icon className="size-5" />
              </span>
              <h2 className="text-lg font-extrabold">{title}</h2>
              <p className="text-sm text-muted-foreground">{body}</p>
            </article>
          ))}
        </div>
      </section>

      <section className="mx-auto w-full max-w-3xl px-4 py-12 text-center sm:px-6">
        <p className="text-lg font-semibold text-primary">{t("landing.honest")}</p>
      </section>

      <footer className="mt-auto border-t py-6 text-center text-xs text-muted-foreground">
        ব্রীহি brihi · BARC FRG-2024 · BRRI · FAO-56
      </footer>
    </div>
  );
}
