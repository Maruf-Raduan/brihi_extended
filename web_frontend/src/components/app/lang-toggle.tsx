"use client";

import { useI18n } from "@/lib/i18n";
import { cn } from "@/lib/utils";

/** বাং | EN switch */
export function LangToggle({ className, onDark = false }: { className?: string; onDark?: boolean }) {
  const { lang, setLang } = useI18n();
  const item = (code: "bn" | "en", label: string) => (
    <button
      type="button"
      onClick={() => setLang(code)}
      aria-pressed={lang === code}
      className={cn(
        "rounded-full px-3 py-1 text-xs font-bold transition-colors",
        lang === code ? (onDark ? "bg-lime text-leaf-deep" : "bg-primary text-primary-foreground") : onDark ? "text-sidebar-foreground/80 hover:text-white" : "text-muted-foreground hover:text-foreground",
      )}
    >
      {label}
    </button>
  );
  return (
    <div role="group" aria-label="Language" className={cn("inline-flex items-center rounded-full border p-0.5", onDark ? "border-white/20" : "bg-card", className)}>
      {item("bn", "বাংলা")}
      {item("en", "EN")}
    </div>
  );
}
