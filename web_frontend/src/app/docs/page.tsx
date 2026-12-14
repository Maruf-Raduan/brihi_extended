"use client";

import { useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { BookOpen, Check, ChevronDown, Copy, Droplets, ExternalLink, FlaskConical, Lock, Plug, Search, Server, Wheat } from "lucide-react";

import { Brand } from "@/components/app/brand";
import { LangToggle } from "@/components/app/lang-toggle";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { API_BASE_URL, public_api_call } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import { useResource } from "@/lib/use-resource";
import { cn } from "@/lib/utils";

/**
 * Live documentation. Server status and the API reference are read from the running API (its health check and
 * OpenAPI document), so this page cannot drift from what is deployed. Copy is kept here in both languages because it
 * is for this page only.
 */

const REPO = "https://github.com/Maruf-Raduan/brihi_extended";
const STATUS_EVERY_MS = 30_000;

const COPY = {
  en: {
    title: "Documentation",
    lead: "How brihi works, its API as the running server describes it, and how to use it from an AI assistant.",
    live: "Live",
    status: "Server",
    up: "up",
    down: "not answering",
    checking: "checking",
    version: "version",
    endpoints: "endpoints",
    ms: "ms",
    navStart: "Start",
    navHow: "How advice works",
    navApi: "API reference",
    navMcp: "MCP server",
    startTitle: "Try it",
    startBody: "Open the app and sign in with the demo account. It has a demo field with an active crop cycle.",
    openApp: "Open the app",
    demo: "Demo login",
    howTitle: "How advice works",
    howBody: "The numbers come from fixed rules with a source. The chat assistant explains them; it never calculates.",
    engines: [
      { icon: "irr", name: "Irrigation", body: "A daily FAO-56 water balance of the field (rain, ET₀ × Kc, percolation) and the AWD rule: irrigate when water falls 150 mm below the surface, keep it ponded around flowering." },
      { icon: "fert", name: "Fertilizer", body: "Doses for the field's agro-ecological zone from the BARC Fertilizer Recommendation Guide 2024, or from a soil test, split into applications, with the guide's page for each number." },
      { icon: "var", name: "Variety", body: "BRRI varieties filtered by season, zone, stress tolerance and duration, ranked by BRRI's printed average yield. Not a yield forecast." },
    ],
    apiTitle: "API reference",
    apiBody: "Read just now from the server's OpenAPI document. Paths are relative to",
    filter: "Filter by path or name",
    auth: "sign-in",
    noMatch: "No endpoint matches.",
    apiFailed: "The API reference could not be loaded from the server.",
    body: "Body",
    params: "Parameters",
    required: "required",
    tryTitle: "Try a live call",
    tryBody: "Agro-ecological zone of a point, from the public endpoint",
    lat: "Latitude",
    lon: "Longitude",
    run: "Run",
    mcpTitle: "MCP server",
    mcpBody: "brihi's advice as tools for Claude or any MCP client. The tools call this API, so an assistant gets the same cited numbers the app shows.",
    mcpTools: "Tools",
    mcpSetup: "Add it to Claude Code (from the repository root)",
    mcpMore: "Setup for Claude Desktop and other clients",
    copy: "Copy",
    copied: "Copied",
    account: "needs an account",
    more: "More",
    functional: "Functional documentation: every screen and its rules",
    readme: "README: setup, architecture, deployment",
  },
  bn: {
    title: "ডকুমেন্টেশন",
    lead: "ব্রীহি কীভাবে কাজ করে, চালু সার্ভার নিজে যেভাবে তার API বর্ণনা করে, আর AI সহকারী থেকে কীভাবে ব্যবহার করবেন।",
    live: "লাইভ",
    status: "সার্ভার",
    up: "চালু",
    down: "সাড়া দিচ্ছে না",
    checking: "দেখা হচ্ছে",
    version: "ভার্সন",
    endpoints: "endpoint",
    ms: "ms",
    navStart: "শুরু",
    navHow: "পরামর্শ কীভাবে",
    navApi: "API রেফারেন্স",
    navMcp: "MCP সার্ভার",
    startTitle: "চালিয়ে দেখুন",
    startBody: "অ্যাপ খুলে ডেমো অ্যাকাউন্টে ঢুকুন। এতে একটা ডেমো জমি আর চলমান ফসল আছে।",
    openApp: "অ্যাপ খুলুন",
    demo: "ডেমো লগইন",
    howTitle: "পরামর্শ কীভাবে তৈরি হয়",
    howBody: "সংখ্যাগুলো আসে উৎসসহ নির্দিষ্ট নিয়ম থেকে। চ্যাট সহকারী সেগুলো বুঝিয়ে বলে, নিজে হিসাব করে না।",
    engines: [
      { icon: "irr", name: "সেচ", body: "জমির প্রতিদিনের FAO-56 পানির হিসাব (বৃষ্টি, ET₀ × Kc, চুইয়ে যাওয়া) আর AWD নিয়ম: পানি মাটির ১৫০ মিমি নিচে নামলে সেচ, ফুল আসার সময় পানি ধরে রাখা।" },
      { icon: "fert", name: "সার", body: "জমির কৃষি-পরিবেশ অঞ্চলের জন্য BARC সার সুপারিশ গাইড ২০২৪ থেকে, বা মাটি পরীক্ষা থেকে মাত্রা, কিস্তিতে ভাগ করা, প্রতিটি সংখ্যার সাথে বইয়ের পৃষ্ঠা।" },
      { icon: "var", name: "জাত", body: "মৌসুম, অঞ্চল, সহনশীলতা আর জীবনকাল দিয়ে বাছাই করা BRRI জাত, BRRI-র ছাপা গড় ফলন অনুযায়ী সাজানো। এটা ফলনের পূর্বাভাস নয়।" },
    ],
    apiTitle: "API রেফারেন্স",
    apiBody: "এইমাত্র সার্ভারের OpenAPI থেকে পড়া। path-গুলোর শুরু",
    filter: "path বা নাম দিয়ে খুঁজুন",
    auth: "লগইন",
    noMatch: "কোনো endpoint মেলেনি।",
    apiFailed: "সার্ভার থেকে API রেফারেন্স আনা যায়নি।",
    body: "Body",
    params: "প্যারামিটার",
    required: "আবশ্যক",
    tryTitle: "লাইভ কল চালিয়ে দেখুন",
    tryBody: "একটা জায়গার কৃষি-পরিবেশ অঞ্চল, খোলা endpoint থেকে",
    lat: "অক্ষাংশ",
    lon: "দ্রাঘিমাংশ",
    run: "চালান",
    mcpTitle: "MCP সার্ভার",
    mcpBody: "ব্রীহির পরামর্শ Claude বা যেকোনো MCP ক্লায়েন্টের টুল হিসেবে। টুলগুলো এই API ডাকে, তাই সহকারী অ্যাপের মতোই উৎসসহ সংখ্যা পায়।",
    mcpTools: "টুল",
    mcpSetup: "Claude Code-এ যোগ করুন (repository-র মূল ফোল্ডার থেকে)",
    mcpMore: "Claude Desktop আর অন্য ক্লায়েন্টের সেটআপ",
    copy: "কপি",
    copied: "কপি হয়েছে",
    account: "অ্যাকাউন্ট লাগে",
    more: "আরও",
    functional: "ফাংশনাল ডকুমেন্টেশন: প্রতিটি স্ক্রিন আর তার নিয়ম",
    readme: "README: সেটআপ, আর্কিটেকচার, ডেপ্লয়",
  },
} as const;

const MCP_TOOLS: { name: string; account: boolean; en: string; bn: string }[] = [
  { name: "lookup_zone", account: false, en: "Agro-ecological zone of a point", bn: "একটা জায়গার কৃষি-পরিবেশ অঞ্চল" },
  { name: "list_varieties", account: false, en: "BRRI varieties by season", bn: "মৌসুম অনুযায়ী BRRI জাত" },
  { name: "rice_prices", account: false, en: "Retail coarse-rice prices (WFP)", bn: "মোটা চালের খুচরা দাম (WFP)" },
  { name: "list_lands", account: true, en: "The farmer's lands and their ids", bn: "কৃষকের জমি আর তাদের id" },
  { name: "irrigation_advice", account: true, en: "Irrigate today or not, and how much", bn: "আজ সেচ লাগবে কি না, কতটা" },
  { name: "fertilizer_advice", account: true, en: "FRG-2024 doses with page numbers", bn: "পৃষ্ঠা নম্বরসহ FRG-২০২৪ সারের মাত্রা" },
  { name: "variety_advice", account: true, en: "Variety shortlist for the land", bn: "জমির জন্য জাতের তালিকা" },
  { name: "land_weather", account: true, en: "Seven-day weather with warnings", bn: "সতর্কতাসহ সাত দিনের আবহাওয়া" },
  { name: "crop_calendar", account: true, en: "Crop stages and upcoming tasks", bn: "ফসলের ধাপ আর সামনের কাজ" },
];

const MCP_COMMAND = `claude mcp add brihi \\
  -e BRIHI_PHONE=+8801700000000 -e BRIHI_PASSWORD=demo-pass-123 \\
  -- uv run --directory mcp_server brihi-mcp`;

// ---- OpenAPI, only the parts this page reads -----------------------------------------------------------------
interface Schema {
  $ref?: string;
  type?: string | string[];
  enum?: unknown[];
  items?: Schema;
  anyOf?: Schema[];
  properties?: Record<string, Schema>;
  required?: string[];
  description?: string;
  default?: unknown;
}
interface Param {
  name: string;
  in: string;
  required?: boolean;
  schema?: Schema;
  description?: string;
}
interface Operation {
  tags?: string[];
  summary?: string;
  description?: string;
  security?: unknown[];
  parameters?: Param[];
  requestBody?: { content?: Record<string, { schema?: Schema }> };
}
interface OpenApi {
  info: { title: string; version: string };
  paths: Record<string, Record<string, Operation>>;
  components?: { schemas?: Record<string, Schema> };
}
interface Endpoint {
  method: string;
  path: string;
  op: Operation;
}
interface Health {
  status: string;
  version: string;
  ms: number;
}

const METHODS = ["get", "post", "put", "patch", "delete"];
const METHOD_STYLE: Record<string, string> = {
  get: "bg-sky-100 text-sky-800 dark:bg-sky-950 dark:text-sky-200",
  post: "bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-200",
  patch: "bg-amber-100 text-amber-800 dark:bg-amber-950 dark:text-amber-200",
  put: "bg-amber-100 text-amber-800 dark:bg-amber-950 dark:text-amber-200",
  delete: "bg-rose-100 text-rose-800 dark:bg-rose-950 dark:text-rose-200",
};

function resolve(schema: Schema | undefined, spec: OpenApi): Schema | undefined {
  if (!schema?.$ref) return schema;
  return spec.components?.schemas?.[schema.$ref.split("/").pop() ?? ""];
}

function typeName(schema: Schema | undefined, spec: OpenApi): string {
  if (!schema) return "";
  if (schema.$ref) return schema.$ref.split("/").pop() ?? "";
  if (schema.enum) return schema.enum.map(String).join(" | ");
  if (schema.anyOf) return schema.anyOf.map((s) => typeName(s, spec)).filter((t) => t !== "null").join(" | ");
  if (schema.type === "array") return `${typeName(schema.items, spec)}[]`;
  return Array.isArray(schema.type) ? schema.type.join(" | ") : (schema.type ?? "");
}

export default function DocsPage() {
  const { lang } = useI18n();
  const c = COPY[lang];

  const health = useResource<Health>(async (signal) => {
    const start = performance.now();
    const res = await public_api_call<{ status: string; version: string }>("/health", { signal });
    return { ...res, ms: Math.round(performance.now() - start) };
  }, "health");
  const spec = useResource<OpenApi>((signal) => public_api_call<OpenApi>("/openapi.json", { signal }), "openapi");

  const { reload: reloadHealth } = health;
  useEffect(() => {
    const id = window.setInterval(() => void reloadHealth(), STATUS_EVERY_MS);
    return () => window.clearInterval(id);
  }, [reloadHealth]);

  const endpoints = useMemo<Endpoint[]>(() => {
    if (!spec.data) return [];
    return Object.entries(spec.data.paths).flatMap(([path, ops]) =>
      METHODS.filter((m) => ops[m]).map((m) => ({ method: m, path, op: ops[m] })),
    );
  }, [spec.data]);

  const nav = [
    { href: "#start", label: c.navStart },
    { href: "#how", label: c.navHow },
    { href: "#api", label: c.navApi },
    { href: "#mcp", label: c.navMcp },
  ];

  return (
    <div className="flex min-h-dvh flex-col">
      <header className="sticky top-0 z-20 border-b bg-background/85 backdrop-blur">
        <div className="mx-auto flex w-full max-w-6xl items-center justify-between gap-3 px-4 py-3 sm:px-6">
          <div className="flex items-center gap-3">
            <Brand />
            <span className="hidden rounded-full bg-accent px-2.5 py-1 text-xs font-bold text-accent-foreground sm:inline">docs</span>
          </div>
          <nav className="hidden items-center gap-1 md:flex">
            {nav.map((n) => (
              <a key={n.href} href={n.href} className="rounded-full px-3 py-1.5 text-sm font-semibold text-muted-foreground hover:bg-accent hover:text-foreground">
                {n.label}
              </a>
            ))}
          </nav>
          <LangToggle />
        </div>
      </header>

      <main className="mx-auto flex w-full max-w-6xl flex-col gap-14 px-4 py-10 sm:px-6 sm:py-14">
        {/* hero + live status */}
        <section className="flex flex-col gap-6">
          <span className="grid size-12 place-items-center rounded-2xl bg-accent text-primary">
            <BookOpen className="size-6" />
          </span>
          <div className="flex flex-col gap-3">
            <h1 className="text-4xl leading-tight font-extrabold tracking-tight text-primary sm:text-5xl">{c.title}</h1>
            <p className="max-w-2xl text-lg text-muted-foreground">{c.lead}</p>
          </div>
          <StatusBar c={c} health={health.data} failed={!!health.error} loading={health.loading && !health.data} count={endpoints.length} />
        </section>

        {/* start */}
        <section id="start" className="scroll-mt-24 grid gap-5 rounded-3xl border bg-card p-6 sm:grid-cols-[1fr_auto] sm:items-center sm:p-8">
          <div className="flex flex-col gap-2">
            <h2 className="text-xl font-extrabold">{c.startTitle}</h2>
            <p className="text-muted-foreground">{c.startBody}</p>
            <p className="text-sm">
              <span className="font-semibold">{c.demo}:</span> <code className="rounded bg-muted px-1.5 py-0.5">+8801700000000</code> /{" "}
              <code className="rounded bg-muted px-1.5 py-0.5">demo-pass-123</code>
            </p>
          </div>
          <Button asChild size="lg">
            <Link href="/login">{c.openApp}</Link>
          </Button>
        </section>

        {/* how */}
        <section id="how" className="scroll-mt-24 flex flex-col gap-5">
          <SectionHead title={c.howTitle} body={c.howBody} />
          <div className="grid gap-4 md:grid-cols-3">
            {c.engines.map((e) => {
              const Icon = e.icon === "irr" ? Droplets : e.icon === "fert" ? FlaskConical : Wheat;
              return (
                <article key={e.name} className="flex flex-col gap-3 rounded-2xl border bg-background p-5">
                  <span className="grid size-11 place-items-center rounded-xl bg-accent text-primary">
                    <Icon className="size-5" />
                  </span>
                  <h3 className="text-lg font-extrabold">{e.name}</h3>
                  <p className="text-sm leading-relaxed text-muted-foreground">{e.body}</p>
                </article>
              );
            })}
          </div>
        </section>

        {/* api */}
        <section id="api" className="scroll-mt-24 flex flex-col gap-5">
          <SectionHead
            title={c.apiTitle}
            body={
              <>
                {c.apiBody}{" "}
                <code suppressHydrationWarning className="rounded bg-muted px-1.5 py-0.5 text-foreground">
                  {apiOrigin()}
                </code>
              </>
            }
            live={c.live}
          />
          <TryZone c={c} />
          {spec.error ? (
            <p className="rounded-2xl border border-destructive/30 bg-destructive/5 p-4 text-sm font-semibold text-destructive">{c.apiFailed}</p>
          ) : spec.data ? (
            <ApiList c={c} spec={spec.data} endpoints={endpoints} />
          ) : (
            <div className="flex flex-col gap-2">
              {[0, 1, 2, 3].map((i) => (
                <div key={i} className="h-12 animate-pulse rounded-xl bg-muted" />
              ))}
            </div>
          )}
        </section>

        {/* mcp */}
        <section id="mcp" className="scroll-mt-24 flex flex-col gap-5">
          <SectionHead title={c.mcpTitle} body={c.mcpBody} />
          <div className="grid gap-5 lg:grid-cols-[1fr_1.1fr]">
            <div className="rounded-2xl border bg-background">
              <p className="border-b px-5 py-3 text-sm font-bold">{c.mcpTools}</p>
              <ul className="divide-y">
                {MCP_TOOLS.map((tool) => (
                  <li key={tool.name} className="flex items-center justify-between gap-3 px-5 py-2.5">
                    <div className="min-w-0">
                      <code className="text-sm font-semibold text-primary">{tool.name}</code>
                      <p className="text-xs text-muted-foreground">{tool[lang]}</p>
                    </div>
                    {tool.account ? (
                      <span className="inline-flex shrink-0 items-center gap-1 text-xs text-muted-foreground" title={c.account}>
                        <Lock className="size-3" /> {c.auth}
                      </span>
                    ) : null}
                  </li>
                ))}
              </ul>
            </div>
            <div className="flex flex-col gap-4">
              <div className="flex flex-col gap-2">
                <p className="flex items-center gap-2 text-sm font-bold">
                  <Plug className="size-4 text-primary" /> {c.mcpSetup}
                </p>
                <CodeBlock code={MCP_COMMAND} c={c} />
              </div>
              <a
                href={`${REPO}/tree/main/mcp_server#readme`}
                target="_blank"
                rel="noreferrer"
                className="inline-flex items-center gap-1.5 text-sm font-semibold text-primary hover:underline"
              >
                {c.mcpMore} <ExternalLink className="size-3.5" />
              </a>
            </div>
          </div>
        </section>

        {/* more */}
        <section className="flex flex-col gap-3 border-t pt-8">
          <h2 className="text-sm font-bold tracking-wide text-muted-foreground uppercase">{c.more}</h2>
          <div className="flex flex-col gap-2 sm:flex-row sm:gap-6">
            <a href={`${REPO}/blob/main/docs/FUNCTIONAL.md`} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1.5 font-semibold text-primary hover:underline">
              {c.functional} <ExternalLink className="size-3.5" />
            </a>
            <a href={`${REPO}#readme`} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1.5 font-semibold text-primary hover:underline">
              {c.readme} <ExternalLink className="size-3.5" />
            </a>
          </div>
        </section>
      </main>
    </div>
  );
}

type Copy = (typeof COPY)[keyof typeof COPY];

function apiOrigin(): string {
  if (/^https?:\/\//.test(API_BASE_URL)) return API_BASE_URL;
  return typeof window === "undefined" ? API_BASE_URL : `${window.location.origin}${API_BASE_URL}`;
}

function SectionHead({ title, body, live }: { title: string; body: React.ReactNode; live?: string }) {
  return (
    <div className="flex flex-col gap-1.5">
      <h2 className="flex items-center gap-2.5 text-2xl font-extrabold tracking-tight">
        {title}
        {live ? (
          <span className="inline-flex items-center gap-1.5 rounded-full bg-emerald-100 px-2 py-0.5 text-xs font-bold text-emerald-800 dark:bg-emerald-950 dark:text-emerald-200">
            <span className="size-1.5 animate-pulse rounded-full bg-emerald-500" /> {live}
          </span>
        ) : null}
      </h2>
      <p className="max-w-3xl text-muted-foreground">{body}</p>
    </div>
  );
}

function StatusBar({ c, health, failed, loading, count }: { c: Copy; health?: Health; failed: boolean; loading: boolean; count: number }) {
  const state = loading ? "checking" : failed || health?.status !== "ok" ? "down" : "up";
  const dot = state === "up" ? "bg-emerald-500" : state === "down" ? "bg-rose-500" : "bg-amber-400";
  const items = [
    { label: c.version, value: health?.version ?? "–" },
    { label: c.endpoints, value: count ? String(count) : "–" },
    { label: c.ms, value: health ? String(health.ms) : "–" },
  ];
  return (
    <div className="flex flex-wrap items-stretch gap-3">
      <div className="flex items-center gap-3 rounded-2xl border bg-card px-4 py-3">
        <Server className="size-5 text-primary" />
        <span className="relative flex size-2.5">
          {state === "up" ? <span className="absolute inline-flex size-full animate-ping rounded-full bg-emerald-400 opacity-60" /> : null}
          <span className={cn("relative inline-flex size-2.5 rounded-full", dot)} />
        </span>
        <span className="text-sm font-bold">
          {c.status}: {c[state]}
        </span>
      </div>
      {items.map((i) => (
        <div key={i.label} className="flex flex-col justify-center rounded-2xl border bg-card px-4 py-2">
          <span className="text-lg leading-tight font-extrabold tabular-nums">{i.value}</span>
          <span className="text-xs text-muted-foreground">{i.label}</span>
        </div>
      ))}
    </div>
  );
}

function ApiList({ c, spec, endpoints }: { c: Copy; spec: OpenApi; endpoints: Endpoint[] }) {
  const [query, setQuery] = useState("");
  const q = query.trim().toLowerCase();
  const shown = q ? endpoints.filter((e) => `${e.method} ${e.path} ${e.op.summary ?? ""}`.toLowerCase().includes(q)) : endpoints;
  const groups = new Map<string, Endpoint[]>();
  for (const e of shown) {
    const tag = e.op.tags?.[0] ?? "other";
    groups.set(tag, [...(groups.get(tag) ?? []), e]);
  }

  return (
    <div className="flex flex-col gap-5">
      <div className="relative max-w-md">
        <Search className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted-foreground" />
        <Input value={query} onChange={(e) => setQuery(e.target.value)} placeholder={c.filter} className="pl-9" aria-label={c.filter} />
      </div>
      {groups.size === 0 ? <p className="text-sm text-muted-foreground">{c.noMatch}</p> : null}
      {[...groups].map(([tag, list]) => (
        <div key={tag} className="flex flex-col gap-2">
          <h3 className="text-xs font-bold tracking-wider text-muted-foreground uppercase">{tag}</h3>
          <div className="flex flex-col divide-y overflow-hidden rounded-2xl border bg-background">
            {list.map((e) => (
              <EndpointRow key={`${e.method} ${e.path}`} c={c} spec={spec} e={e} />
            ))}
          </div>
        </div>
      ))}
    </div>
  );
}

function EndpointRow({ c, spec, e }: { c: Copy; spec: OpenApi; e: Endpoint }) {
  const [open, setOpen] = useState(false);
  const params = (e.op.parameters ?? []).filter((p) => p.in !== "header");
  const body = resolve(e.op.requestBody?.content?.["application/json"]?.schema, spec);
  const fields = Object.entries(body?.properties ?? {});
  const hasDetail = params.length > 0 || fields.length > 0;

  return (
    <div>
      <button
        type="button"
        onClick={() => hasDetail && setOpen((v) => !v)}
        aria-expanded={hasDetail ? open : undefined}
        className={cn("flex w-full items-center gap-3 px-4 py-3 text-left", hasDetail && "hover:bg-accent/50")}
      >
        <span className={cn("w-16 shrink-0 rounded-md px-2 py-0.5 text-center text-xs font-extrabold uppercase", METHOD_STYLE[e.method])}>{e.method}</span>
        <code className="min-w-0 flex-1 truncate text-sm font-semibold">{e.path}</code>
        <span className="hidden text-sm text-muted-foreground sm:inline">{e.op.summary}</span>
        {e.op.security?.length ? (
          <span className="inline-flex shrink-0 items-center gap-1 text-xs text-muted-foreground" title={c.auth}>
            <Lock className="size-3" />
          </span>
        ) : null}
        {hasDetail ? <ChevronDown className={cn("size-4 shrink-0 text-muted-foreground transition-transform", open && "rotate-180")} /> : <span className="size-4 shrink-0" />}
      </button>
      {open ? (
        <div className="grid gap-4 border-t bg-muted/30 px-4 py-4 text-sm md:grid-cols-2">
          {params.length ? (
            <FieldTable title={c.params} required={c.required} rows={params.map((p) => ({ name: p.name, where: p.in, type: typeName(p.schema, spec), required: !!p.required, note: p.description ?? p.schema?.description }))} />
          ) : null}
          {fields.length ? (
            <FieldTable
              title={c.body}
              required={c.required}
              rows={fields.map(([name, s]) => ({ name, where: "json", type: typeName(s, spec), required: !!body?.required?.includes(name), note: s.description }))}
            />
          ) : null}
        </div>
      ) : null}
    </div>
  );
}

function FieldTable({ title, required, rows }: { title: string; required: string; rows: { name: string; where: string; type: string; required: boolean; note?: string }[] }) {
  return (
    <div className="flex flex-col gap-2">
      <p className="text-xs font-bold tracking-wider text-muted-foreground uppercase">{title}</p>
      <ul className="flex flex-col gap-1.5">
        {rows.map((r) => (
          <li key={`${r.where}-${r.name}`} className="flex flex-col">
            <span className="flex flex-wrap items-baseline gap-x-2">
              <code className="font-semibold">{r.name}</code>
              <span className="text-xs text-muted-foreground">
                {r.where} · {r.type}
              </span>
              {r.required ? <span className="text-xs font-bold text-primary">{required}</span> : null}
            </span>
            {r.note ? <span className="text-xs text-muted-foreground">{r.note}</span> : null}
          </li>
        ))}
      </ul>
    </div>
  );
}

function TryZone({ c }: { c: Copy }) {
  const [lat, setLat] = useState("24.6");
  const [lon, setLon] = useState("90.4");
  const [out, setOut] = useState<string>("");
  const [busy, setBusy] = useState(false);

  async function run(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    try {
      const res = await public_api_call("/reference/aez", { query: { lat, lon } });
      setOut(JSON.stringify(res, null, 2));
    } catch (err) {
      setOut(err instanceof Error ? err.message : String(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <form onSubmit={run} className="flex flex-col gap-3 rounded-2xl border bg-card p-5">
      <div>
        <p className="font-bold">{c.tryTitle}</p>
        <p className="text-sm text-muted-foreground">
          {c.tryBody} <code className="rounded bg-muted px-1 py-0.5">GET /reference/aez</code>
        </p>
      </div>
      <div className="flex flex-wrap items-end gap-3">
        <label className="flex flex-col gap-1 text-xs font-semibold">
          {c.lat}
          <Input value={lat} onChange={(e) => setLat(e.target.value)} inputMode="decimal" className="w-32" />
        </label>
        <label className="flex flex-col gap-1 text-xs font-semibold">
          {c.lon}
          <Input value={lon} onChange={(e) => setLon(e.target.value)} inputMode="decimal" className="w-32" />
        </label>
        <Button type="submit" disabled={busy}>
          {c.run}
        </Button>
      </div>
      {out ? <pre className="max-h-64 overflow-auto rounded-xl bg-[#0f1f14] p-4 text-xs leading-relaxed text-[#d9f2c8]">{out}</pre> : null}
    </form>
  );
}

function CodeBlock({ code, c }: { code: string; c: Copy }) {
  const [copied, setCopied] = useState(false);
  async function copy() {
    try {
      await navigator.clipboard.writeText(code);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 1500);
    } catch {
      // no clipboard (plain http); the text can still be selected
    }
  }
  return (
    <div className="relative">
      <pre className="overflow-x-auto rounded-xl bg-[#0f1f14] p-4 pr-24 text-xs leading-relaxed text-[#d9f2c8]">{code}</pre>
      <Button type="button" size="sm" variant="secondary" onClick={copy} className="absolute top-2.5 right-2.5">
        {copied ? <Check /> : <Copy />} {copied ? c.copied : c.copy}
      </Button>
    </div>
  );
}
