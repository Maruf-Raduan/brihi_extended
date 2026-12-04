"use client";

import type { ReactNode } from "react";
import Image from "next/image";

import { Brand } from "@/components/app/brand";
import { LangToggle } from "@/components/app/lang-toggle";
import { useI18n } from "@/lib/i18n";

export default function AuthLayout({ children }: { children: ReactNode }) {
  const { t } = useI18n();
  return (
    <div className="grid min-h-dvh lg:grid-cols-[1fr_1.05fr]">
      <div className="relative hidden overflow-hidden lg:block">
        <Image src="/brand-hero.jpg" alt="" fill priority sizes="50vw" className="object-cover" />
        <div className="absolute inset-0 bg-gradient-to-t from-[#0f3a17]/70 via-transparent to-transparent" />
        <p className="absolute right-10 bottom-10 left-10 text-2xl leading-snug font-extrabold text-[#fff4cf] drop-shadow">{t("landing.heroTitle")}</p>
      </div>
      <div className="flex flex-col">
        <div className="flex items-center justify-between gap-3 p-4 sm:p-6">
          <Brand />
          <LangToggle />
        </div>
        <div className="mx-auto flex w-full max-w-md flex-1 flex-col justify-center px-4 pb-12 sm:px-6">{children}</div>
      </div>
    </div>
  );
}
