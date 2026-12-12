"use client";

import { useEffect, useRef, useState, type FormEvent, type KeyboardEvent } from "react";
import { useSearchParams } from "next/navigation";
import { Bot, Loader2, MessageSquarePlus, Mic, Phone, Send, Sparkles, Square, Volume2, Wrench } from "lucide-react";

import { PageHeader } from "@/components/app/page-header";
import { CallView } from "@/components/chat/call-view";
import { RichText } from "@/components/app/rich-text";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Textarea } from "@/components/ui/textarea";
import { ApiError } from "@/lib/api";
import * as api from "@/lib/endpoints";
import { errorText } from "@/lib/helpers";
import { useI18n } from "@/lib/i18n";
import type { ChatMessage } from "@/lib/types";
import { useResource } from "@/lib/use-resource";
import { cn } from "@/lib/utils";
import { useDictation, useReadAloud } from "@/lib/voice";

interface Bubble {
  id: string;
  role: "user" | "assistant";
  content: string;
  tools?: string[];
}

const ANY = "__any__";

/** Turn stored messages (incl. tool rows) into chat bubbles; tool names attach to the answer that used them. */
function toBubbles(msgs: ChatMessage[]): Bubble[] {
  const out: Bubble[] = [];
  let pending: string[] = [];
  for (const m of msgs) {
    if (m.role === "user") {
      out.push({ id: `m${m.id}`, role: "user", content: m.content });
      pending = [];
    } else if (m.role === "assistant" && m.tool_calls && m.tool_calls.length > 0) {
      pending.push(...m.tool_calls.map((c) => c.name));
    } else if (m.role === "assistant") {
      out.push({ id: `m${m.id}`, role: "assistant", content: m.content, tools: pending.length ? [...new Set(pending)] : undefined });
      pending = [];
    }
  }
  return out;
}

export function ChatView() {
  const { t, d, tx, lang } = useI18n();
  const search = useSearchParams();
  const sessions = useResource(() => api.listChatSessions(), "sessions");
  const lands = useResource(() => api.listLands(), "lands");

  const [landId, setLandId] = useState<string>(search.get("land") ?? ANY);
  const [sessionId, setSessionId] = useState<string | null>(null);
  const [bubbles, setBubbles] = useState<Bubble[]>([]);
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [unavailable, setUnavailable] = useState(false);
  const [calling, setCalling] = useState(false);
  const logRef = useRef<HTMLDivElement>(null);
  const dictation = useDictation(lang, setInput, () => setError(t("chat.voiceFailed")));
  const readAloud = useReadAloud(() => setError(t("chat.listenFailed")));

  // scroll only the message list to the newest message (scrollIntoView would also scroll the whole page)
  useEffect(() => {
    const el = logRef.current;
    if (el) el.scrollTo({ top: el.scrollHeight, behavior: "smooth" });
  }, [bubbles, busy]);

  async function openSession(id: string, land: string | null) {
    setError(null);
    setSessionId(id);
    setLandId(land ?? ANY);
    try {
      setBubbles(toBubbles(await api.listChatMessages(id)));
    } catch (e) {
      setError(errorText(e, t("common.networkError"), t("common.somethingWrong")));
    }
  }

  function newChat() {
    setSessionId(null);
    setBubbles([]);
    setError(null);
  }

  /** What was said on the call is ordinary chat history: show it. */
  async function endCall() {
    setCalling(false);
    if (sessionId) await openSession(sessionId, landId === ANY ? null : landId);
    void sessions.reload();
  }

  async function send(text: string) {
    const message = text.trim();
    if (!message || busy || dictation.listening) return;
    setError(null);
    setBusy(true);
    setInput("");
    setBubbles((b) => [...b, { id: `u${Date.now()}`, role: "user", content: message }]);
    try {
      const res = await api.chatSend({ message, session_id: sessionId, land_id: sessionId ? null : landId === ANY ? null : landId });
      setSessionId(res.session_id);
      setBubbles((b) => [...b, { id: `a${Date.now()}`, role: "assistant", content: res.reply, tools: [...new Set(res.tools_used.map((x) => x.tool))] }]);
      void sessions.reload();
    } catch (e) {
      if (e instanceof ApiError && e.status === 503) setUnavailable(true);
      else setError(errorText(e, t("common.networkError"), t("common.somethingWrong")));
    } finally {
      setBusy(false);
    }
  }

  function onSubmit(e: FormEvent) {
    e.preventDefault();
    void send(input);
  }
  function onKey(e: KeyboardEvent<HTMLTextAreaElement>) {
    if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) {
      e.preventDefault();
      void send(input);
    }
  }

  const suggestions = [t("chat.s1"), t("chat.s2"), t("chat.s3")];

  return (
    <>
      <PageHeader
        title={t("chat.title")}
        sub={t("chat.sub")}
        actions={
          <div className="flex flex-wrap gap-2">
            <Button onClick={() => setCalling(true)} disabled={busy}>
              <Phone /> {t("call.start")}
            </Button>
            <Button variant="outline" onClick={newChat}>
              <MessageSquarePlus /> {t("chat.new")}
            </Button>
          </div>
        }
      />

      {calling ? <CallView landId={landId === ANY ? null : landId} sessionId={sessionId} onSession={setSessionId} onEnd={() => void endCall()} /> : null}

      <div className="grid gap-4 lg:grid-cols-[16rem_1fr]">
        <aside className="order-2 grid content-start gap-2 lg:order-1">
          <h2 className="text-sm font-extrabold text-muted-foreground">{t("chat.history")}</h2>
          {(sessions.data ?? []).length === 0 ? (
            <p className="text-sm text-muted-foreground">{t("chat.noSessions")}</p>
          ) : (
            <ul className="grid max-h-72 gap-1 overflow-y-auto lg:max-h-[28rem]">
              {(sessions.data ?? []).map((s) => (
                <li key={s.id}>
                  <button
                    type="button"
                    onClick={() => void openSession(s.id, s.land_id)}
                    aria-current={s.id === sessionId}
                    className={cn("w-full rounded-xl border px-3 py-2 text-left text-sm transition-colors hover:bg-accent", s.id === sessionId ? "border-primary bg-accent" : "bg-card")}
                  >
                    <span className="line-clamp-2 font-semibold">{s.title || "…"}</span>
                    <span className="text-xs text-muted-foreground">{d(s.created_at, true)}</span>
                  </button>
                </li>
              ))}
            </ul>
          )}
        </aside>

        {/* fixed height that fits the screen: the messages scroll inside the card, the page itself does not grow */}
        <section
          className="order-1 flex h-[calc(100dvh-18rem)] min-h-[22rem] flex-col overflow-hidden rounded-2xl border bg-card shadow-sm lg:order-2 lg:h-[calc(100dvh-12.5rem)]"
          aria-label={t("chat.title")}
        >
          <div className="flex flex-wrap items-center gap-2 border-b px-4 py-3">
            <span className="text-sm font-semibold text-muted-foreground">{t("chat.land")}</span>
            <Select value={landId} onValueChange={setLandId} disabled={!!sessionId}>
              <SelectTrigger className="h-9 w-auto min-w-44" aria-label={t("chat.land")}>
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value={ANY}>{t("chat.landAny")}</SelectItem>
                {(lands.data ?? []).map((l) => (
                  <SelectItem key={l.id} value={l.id}>
                    {l.name}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>

          <div ref={logRef} className="min-h-0 flex-1 space-y-4 overflow-y-auto overscroll-contain px-4 py-4" role="log" aria-live="polite" aria-relevant="additions">
            {bubbles.length === 0 && !busy ? (
              <div className="flex flex-col items-center gap-4 py-10 text-center">
                <span className="grid size-14 place-items-center rounded-2xl bg-accent text-primary">
                  <Sparkles className="size-7" />
                </span>
                <p className="font-bold">{t("chat.empty")}</p>
                <div className="flex flex-wrap justify-center gap-2">
                  {suggestions.map((s) => (
                    <button key={s} type="button" onClick={() => void send(s)} className="rounded-full border bg-background px-4 py-2 text-sm font-semibold hover:bg-accent">
                      {s}
                    </button>
                  ))}
                </div>
              </div>
            ) : null}

            {bubbles.map((b) => (
              <div key={b.id} className={cn("flex gap-2.5", b.role === "user" && "justify-end")}>
                {b.role === "assistant" ? (
                  <span className="mt-1 grid size-8 shrink-0 place-items-center rounded-full bg-primary text-primary-foreground">
                    <Bot className="size-4" />
                  </span>
                ) : null}
                <div className={cn("max-w-[85%] rounded-2xl px-4 py-2.5 text-[15px]", b.role === "user" ? "rounded-br-md bg-primary text-primary-foreground" : "rounded-bl-md bg-muted")}>
                  {b.role === "assistant" ? <RichText text={b.content} /> : <p className="whitespace-pre-wrap">{b.content}</p>}
                  {b.role === "assistant" ? (
                    <Button type="button" variant="ghost" size="sm" className="mt-1 -ml-2" onClick={() => void readAloud.toggle(b.id, b.content)}>
                      {readAloud.speakingId === b.id ? <Square /> : <Volume2 />} {t(readAloud.speakingId === b.id ? "chat.stopListen" : "chat.listen")}
                    </Button>
                  ) : null}
                  {b.tools && b.tools.length > 0 ? (
                    <p className="mt-2 flex flex-wrap items-center gap-1.5 border-t border-border/60 pt-2 text-xs text-muted-foreground">
                      <Wrench className="size-3" /> {t("chat.tools")}:
                      {b.tools.map((x) => (
                        <Badge key={x} variant="outline" className="font-normal">
                          {tx(`chat.tool.${x}`, x)}
                        </Badge>
                      ))}
                    </p>
                  ) : null}
                </div>
              </div>
            ))}

            {busy ? (
              <div className="flex items-center gap-2 text-sm text-muted-foreground">
                <Loader2 className="size-4 animate-spin" /> {t("chat.thinking")}
              </div>
            ) : null}
          </div>

          {unavailable ? (
            <div className="px-4 pb-2">
              <Alert variant="warning">
                <AlertDescription>{t("chat.unavailable")}</AlertDescription>
              </Alert>
            </div>
          ) : null}
          {error ? (
            <div className="px-4 pb-2">
              <Alert variant="destructive">
                <AlertDescription>{error}</AlertDescription>
              </Alert>
            </div>
          ) : null}

          <form onSubmit={onSubmit} className="flex items-end gap-2 border-t p-3">
            <Textarea value={input} onChange={(e) => setInput(e.target.value)} onKeyDown={onKey} placeholder={t("chat.placeholder")} rows={1} className="max-h-40 min-h-11 resize-none" aria-label={t("chat.placeholder")} maxLength={4000} />
            {dictation.supported ? (
              <Button type="button" variant={dictation.listening ? "destructive" : "outline"} size="icon" className="size-11 shrink-0" onClick={dictation.toggle} disabled={busy} aria-pressed={dictation.listening} aria-label={t(dictation.listening ? "chat.stopMic" : "chat.mic")}>
                {dictation.listening ? <Square /> : <Mic />}
              </Button>
            ) : null}
            <Button type="submit" size="icon" className="size-11 shrink-0" disabled={busy || dictation.listening || !input.trim()} aria-label={t("chat.send")}>
              {busy ? <Loader2 className="animate-spin" /> : <Send />}
            </Button>
          </form>
        </section>
      </div>
    </>
  );
}
