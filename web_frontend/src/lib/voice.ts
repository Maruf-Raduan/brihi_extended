"use client";

// Voice in chat: the browser turns speech into text, the server reads answers aloud.
import { useEffect, useRef, useState, useSyncExternalStore } from "react";

import { chatSpeech } from "./endpoints";

interface Recognition {
  lang: string;
  interimResults: boolean;
  onresult: ((e: { results: ArrayLike<ArrayLike<{ transcript: string }>> }) => void) | null;
  onerror: ((e: { error: string }) => void) | null;
  onend: (() => void) | null;
  start: () => void;
  stop: () => void;
  abort: () => void;
}
type RecognitionCtor = new () => Recognition;

const recognitionCtor = (): RecognitionCtor | undefined => {
  const w = window as unknown as { SpeechRecognition?: RecognitionCtor; webkitSpeechRecognition?: RecognitionCtor };
  return w.SpeechRecognition ?? w.webkitSpeechRecognition;
};
const voiceLang = (lang: "bn" | "en") => (lang === "bn" ? "bn-BD" : "en-US");
const never = () => () => {};

/** Speech to text into the message box; the farmer reads it before sending. */
export function useDictation(lang: "bn" | "en", onText: (text: string) => void, onError: () => void) {
  const supported = useSyncExternalStore(never, () => Boolean(recognitionCtor()), () => false);
  const [listening, setListening] = useState(false);
  const active = useRef<Recognition | null>(null);

  useEffect(() => () => active.current?.abort(), []);

  function toggle() {
    if (active.current) {
      active.current.stop();
      return;
    }
    const Ctor = recognitionCtor();
    if (!Ctor) return;
    const rec = new Ctor();
    rec.lang = voiceLang(lang);
    rec.interimResults = true;
    rec.onresult = (e) => onText(Array.from(e.results, (r) => r[0].transcript).join(""));
    rec.onerror = (e) => {
      if (e.error !== "aborted" && e.error !== "no-speech") onError();
    };
    rec.onend = () => {
      active.current = null;
      setListening(false);
    };
    active.current = rec;
    setListening(true);
    rec.start();
  }

  return { supported, listening, toggle };
}

/** Reads one answer aloud at a time, with the server's voice. */
export function useReadAloud(onError: () => void) {
  const [speakingId, setSpeakingId] = useState<string | null>(null);
  const audio = useRef<HTMLAudioElement | null>(null);
  const turn = useRef(0);

  function stop() {
    turn.current++;
    if (audio.current) {
      audio.current.pause();
      URL.revokeObjectURL(audio.current.src);
      audio.current = null;
    }
    setSpeakingId(null);
  }

  useEffect(
    () => () => {
      turn.current++;
      audio.current?.pause();
    },
    [],
  );

  async function toggle(id: string, text: string) {
    const again = speakingId === id;
    stop();
    if (again) return;
    const mine = turn.current;
    setSpeakingId(id);
    try {
      const sound = await chatSpeech(text.slice(0, 4000));
      if (mine !== turn.current) return;
      const player = new Audio(URL.createObjectURL(sound));
      player.onended = stop;
      audio.current = player;
      await player.play();
    } catch {
      if (mine !== turn.current) return;
      stop();
      onError();
    }
  }

  return { speakingId, toggle };
}
