"use client";

import { useEffect, useState, type FormEvent } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { Loader2 } from "lucide-react";

import { Field } from "@/components/app/field";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { ApiError } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { errorText } from "@/lib/helpers";
import { useI18n } from "@/lib/i18n";

/** Dev convenience only: set NEXT_PUBLIC_SHOW_DEMO_LOGIN=1 to show the demo-farmer button (matches `agri-db seed --demo`). */
const SHOW_DEMO = process.env.NEXT_PUBLIC_SHOW_DEMO_LOGIN === "1";


export default function LoginPage() {
 
 
  const { t } = useI18n();
  const { login, status } = useAuth();
  const router = useRouter();
  const [phone, setPhone] = useState("");
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (status === "authed") router.replace("/dashboard");
  }, [status, router]);

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await login(toLatinDigits(phone.trim()), password);
      router.replace("/dashboard");
    } catch (err) {
      setError(err instanceof ApiError && err.status === 401 ? t("auth.wrongLogin") : errorText(err, t("common.networkError"), t("common.somethingWrong")));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="flex flex-col gap-6">
      <div>
        <h1 className="text-3xl font-extrabold text-primary">{t("auth.loginTitle")}</h1>
        <p className="mt-1 text-sm text-muted-foreground">{t("auth.loginSub")}</p>
      </div>
      <form onSubmit={onSubmit} className="flex flex-col gap-4" noValidate>
        <Field id="phone" label={t("auth.phone")} hint={t("auth.phone.hint")}>
          <Input id="phone" name="phone" type="tel" inputMode="tel" autoComplete="username" required value={phone} onChange={(e) => setPhone(e.target.value)} />
        </Field>
        <Field id="password" label={t("auth.password")}>
          <Input id="password" name="password" type="password" autoComplete="current-password" required value={password} onChange={(e) => setPassword(e.target.value)} />
        </Field>
        {error ? (
          <Alert variant="destructive">
            <AlertDescription>{error}</AlertDescription>
          </Alert>
        ) : null}
        <Button type="submit" size="lg" disabled={busy || !phone || !password}>
          {busy ? <Loader2 className="animate-spin" /> : null} {t("auth.login")}
        </Button>
        {SHOW_DEMO ? (
        <Button
          type="button"
          variant="ghost"
          onClick={() => {
            setPhone("+8801700000000");
            setPassword("demo-pass-123");
          }}
          title={t("auth.demoHint")}
        >
          {t("auth.demo")}
        </Button>
        ) : null}
      </form>
      <p className="text-sm text-muted-foreground">
        {t("auth.noAccount")}{" "}
        <Link href="/register" className="font-bold text-primary underline-offset-4 hover:underline">
          {t("auth.register")}
        </Link>
      </p>
    </div>
  );
}

/** Accept Bangla digits typed on a Bangla keyboard; the API wants Latin digits. */
function toLatinDigits(s: string): string {
  return s.replace(/[০-৯]/g, (c) => String("০১২৩৪৫৬৭৮৯".indexOf(c)));
}
