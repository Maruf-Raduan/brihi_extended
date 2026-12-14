"use client";

import { useEffect, useRef, useState } from "react";
import { Bot, PhoneCall, PhoneOff } from "lucide-react";

import { Button } from "@/components/ui/button";
import { API_BASE_URL } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import { getToken } from "@/lib/token";
import { cn } from "@/lib/utils";

type Phase = "connecting" | "listening" | "thinking" | "speaking" | "ended";

const MIC_RATE = 16000; // what the Live API takes
const VOICE_RATE = 24000; // what it sends back

function liveUrl(): string {
  const base = /^https?:\/\//i.test(API_BASE_URL) ? API_BASE_URL : `${window.location.origin}${API_BASE_URL}`;
  return `${base.replace(/^http/i, "ws")}/chat/live`;
}

/** A live, two-way voice call: the farmer can talk at any time, also over Brihi. */
export function CallView({ landId, sessionId, onSession, onEnd }: { landId: string | null; sessionId: string | null; onSession: (id: string) => void; onEnd: () => void }) {
  const { t, tx, lang } = useI18n();
  const [phase, setPhase] = useState<Phase>("connecting");
  const [heard, setHeard] = useState("");
  const [said, setSaid] = useState("");
  const [problem, setProblem] = useState<string | null>(null);
  const [attempt, setAttempt] = useState(0); // "call again"
  const start = useRef({ landId, sessionId, lang }); // fixed for the call, so a new session id does not restart it
  const report = useRef(onSession);

  useEffect(() => {
    report.current = onSession;
    start.current.sessionId = sessionId;
  });

  useEffect(() => {
    let over = false;
    let socket: WebSocket | null = null;
    let stream: MediaStream | null = null;
    let mic: AudioContext | null = null;
    let speaker: AudioContext | null = null;
    let playAt = 0;
    const playing = new Set<AudioBufferSourceNode>();

    const hush = () => {
      playing.forEach((s) => s.stop());
      playing.clear();
      playAt = 0;
    };

    function hangUp() {
      over = true;
      hush();
      socket?.close();
      stream?.getTracks().forEach((track) => track.stop());
      void mic?.close();
      void speaker?.close();
    }

    function fail(code: string) {
      if (over) return;
      hangUp();
      setProblem(code);
      setPhase("ended");
    }

    function play(data: ArrayBuffer) {
      if (!speaker) return;
      const pcm = new Int16Array(data);
      const buffer = speaker.createBuffer(1, pcm.length, VOICE_RATE);
      buffer.getChannelData(0).set(Float32Array.from(pcm, (v) => v / 32768));
      const source = speaker.createBufferSource();
      source.buffer = buffer;
      source.connect(speaker.destination);
      playAt = Math.max(playAt, speaker.currentTime);
      source.start(playAt);
      playAt += buffer.duration;
      playing.add(source);
      source.onended = () => {
        playing.delete(source);
        if (!over && playing.size === 0) setPhase("listening");
      };
      setPhase("speaking");
    }

    async function connect() {
      setPhase("connecting");
      setProblem(null);
      try {
        stream = await navigator.mediaDevices.getUserMedia({
          // auto gain turned the volume up during silence, so background noise reached the model as speech
          audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: false, channelCount: 1 },
        });
      } catch {
        fail("mic");
        return;
      }
      if (over) return stream.getTracks().forEach((track) => track.stop());
      mic = new AudioContext({ sampleRate: MIC_RATE });
      speaker = new AudioContext({ sampleRate: VOICE_RATE });
      socket = new WebSocket(liveUrl());
      socket.binaryType = "arraybuffer";
      const { landId: land, sessionId: session, lang: language } = start.current;
      socket.onopen = () => socket?.send(JSON.stringify({ token: getToken(), land_id: land, session_id: session, lang: language }));
      socket.onmessage = (e) => {
        if (over) return;
        if (typeof e.data !== "string") return play(e.data as ArrayBuffer);
        const m = JSON.parse(e.data) as { type: string; text?: string; code?: string; session_id?: string };
        if (m.type === "ready") {
          const source = mic!.createMediaStreamSource(stream!);
          const tap = mic!.createScriptProcessor(2048, 1, 1);
          tap.onaudioprocess = (event) => {
            if (socket?.readyState !== WebSocket.OPEN) return;
            const input = event.inputBuffer.getChannelData(0);
            socket.send(Int16Array.from(input, (v) => Math.max(-1, Math.min(1, v)) * 32767).buffer);
          };
          source.connect(tap);
          tap.connect(mic!.destination); // the node only runs while connected; it outputs silence
          setPhase("listening");
        } else if (m.type === "heard") setHeard(m.text ?? "");
        else if (m.type === "said") setSaid(m.text ?? "");
        else if (m.type === "thinking") setPhase("thinking");
        else if (m.type === "interrupted") {
          hush();
          setPhase("listening");
        } else if (m.type === "turn" && m.session_id) report.current(m.session_id);
        else if (m.type === "error") fail(m.code ?? "failed");
      };
      socket.onclose = () => {
        if (over) return;
        hangUp();
        setPhase("ended");
      };
      socket.onerror = () => fail("failed");
    }

    // deferred so React's double mount in development does not open two calls
    const timer = window.setTimeout(() => void connect(), 0);
    return () => {
      window.clearTimeout(timer);
      hangUp();
    };
  }, [attempt]);

  const live = phase !== "ended";

  return (
    <div role="dialog" aria-modal="true" aria-label={t("call.title")} className="fixed inset-0 z-50 flex flex-col items-center justify-between gap-4 overflow-y-auto bg-background p-6 text-center">
      <h2 className="text-xl font-extrabold">{t("call.title")}</h2>

      <div className="grid w-full max-w-md justify-items-center gap-4">
        <span className={cn("grid size-32 place-items-center rounded-full bg-primary text-primary-foreground", phase === "speaking" && "animate-pulse", phase === "listening" && "ring-8 ring-primary/30")}>
          <Bot className="size-16" />
        </span>
        <p className="text-lg font-bold" role="status">
          {t(`call.${phase}`)}
        </p>
        {heard ? <p className="text-sm text-muted-foreground">“{heard}”</p> : null}
        {said ? <p className="max-h-48 w-full overflow-y-auto rounded-2xl bg-muted p-3 text-left text-sm">{said}</p> : null}
        {problem ? <p className="text-sm font-semibold text-destructive">{tx(`call.err.${problem}`, t("call.err.failed"))}</p> : null}
      </div>

      <div className="flex flex-wrap items-center justify-center gap-3">
        {!live ? (
          <Button size="lg" onClick={() => setAttempt(attempt + 1)}>
            <PhoneCall /> {t("call.again")}
          </Button>
        ) : null}
        <Button size="lg" variant="destructive" onClick={onEnd}>
          <PhoneOff /> {t("call.end")}
        </Button>
      </div>
    </div>
  );
}
