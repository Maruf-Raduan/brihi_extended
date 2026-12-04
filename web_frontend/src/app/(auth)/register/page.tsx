"use client";

import { useEffect, useState, type FormEvent } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { Loader2 } from "lucide-react";

import { Field } from "@/components/app/field";
import { LangToggle } from "@/components/app/lang-toggle";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { ApiError } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { errorText } from "@/lib/helpers";
import { useI18n } from "@/lib/i18n";

export default function RegisterPage() {
  const { t, lang } = useI18n();
  const { register, status } = useAuth();
  const router = useRouter();
  const [fullName, setFullName] = useState("");
  const [phone, setPhone] = useState("");
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [fieldErrors, setFieldErrors] = useState<{ phone?: string; password?: string }>({});

  useEffect(() => {
    if (status === "authed") router.replace("/dashboard");
  }, [status, router]);

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    const latinPhone = phone.trim().replace(/[০-৯]/g, (c) => String("০১২৩৪৫৬৭৮৯".indexOf(c)));
    const fe: typeof fieldErrors = {};
    if (!/^\+?[0-9]{7,15}$/.test(latinPhone)) fe.phone = t("auth.phone.hint");
    if (password.length < 8) fe.password = t("auth.password.hint");
    setFieldErrors(fe);
    if (fe.phone || fe.password) return;

    setBusy(true);
    setError(null);
    try {
      await register({ phone: latinPhone, full_name: fullName.trim(), password, language: lang });
      router.replace("/dashboard");
    } catch (err) {
      setError(err instanceof ApiError && err.status === 409 ? t("auth.phoneTaken") : errorText(err, t("common.networkError"), t("common.somethingWrong")));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="flex flex-col gap-6">
      <div>
        <h1 className="text-3xl font-extrabold text-primary">{t("auth.registerTitle")}</h1>
        <p className="mt-1 text-sm text-muted-foreground">{t("auth.registerSub")}</p>
      </div>
      <form onSubmit={onSubmit} className="flex flex-col gap-4" noValidate>
        <Field id="full_name" label={t("auth.fullName")}>
          <Input id="full_name" name="name" autoComplete="name" required value={fullName} onChange={(e) => setFullName(e.target.value)} />
        </Field>
        <Field id="phone" label={t("auth.phone")} hint={t("auth.phone.hint")} error={fieldErrors.phone}>
          <Input id="phone" name="phone" type="tel" inputMode="tel" autoComplete="username" required aria-invalid={!!fieldErrors.phone} value={phone} onChange={(e) => setPhone(e.target.value)} />
        </Field>
        <Field id="password" label={t("auth.password")} hint={t("auth.password.hint")} error={fieldErrors.password}>
          <Input id="password" name="password" type="password" autoComplete="new-password" required aria-invalid={!!fieldErrors.password} value={password} onChange={(e) => setPassword(e.target.value)} />
        </Field>
        <div className="flex items-center justify-between gap-3 rounded-xl border bg-card p-3">
          <span className="text-sm font-semibold">{t("auth.language")}</span>
          <LangToggle />
        </div>
        {error ? (
          <Alert variant="destructive">
            <AlertDescription>{error}</AlertDescription>
          </Alert>
        ) : null}
        <Button type="submit" size="lg" disabled={busy || !fullName || !phone || !password}>
          {busy ? <Loader2 className="animate-spin" /> : null} {t("auth.register")}
        </Button>
      </form>
      <p className="text-sm text-muted-foreground">
        {t("auth.haveAccount")}{" "}
        <Link href="/login" className="font-bold text-primary underline-offset-4 hover:underline">
          {t("auth.login")}
        </Link>
      </p>
    </div>
  );
}
