/**
 * Progressive-enhancement Web Speech API wrapper (TTS + STT) in EN / ES / HI.
 * Gracefully degrades on browsers without microphone permission or SpeechRecognition.
 */

import type { LanguageCode } from "./types";

const BCP47_MAP: Record<LanguageCode, string> = {
  en: "en-US",
  es: "es-ES",
  hi: "hi-IN",
  kn: "kn-IN",
};

export function isTtsSupported(): boolean {
  return typeof window !== "undefined" && "speechSynthesis" in window;
}

export function speakText(text: string, language: LanguageCode, onEnd?: () => void): boolean {
  if (!isTtsSupported() || !text) return false;
  try {
    window.speechSynthesis.cancel();
    const utterance = new SpeechSynthesisUtterance(text);
    utterance.lang = BCP47_MAP[language] || "en-US";
    utterance.rate = 0.96;
    if (onEnd) {
      utterance.onend = onEnd;
      utterance.onerror = onEnd;
    }
    window.speechSynthesis.speak(utterance);
    return true;
  } catch {
    onEnd?.();
    return false;
  }
}

export function stopSpeaking(): void {
  if (isTtsSupported()) {
    window.speechSynthesis.cancel();
  }
}

interface SpeechRecognitionLike {
  lang: string;
  interimResults: boolean;
  maxAlternatives: number;
  onresult: ((ev: { results: ArrayLike<ArrayLike<{ transcript: string }>> }) => void) | null;
  onerror: ((ev: { error: string }) => void) | null;
  onend: (() => void) | null;
  start: () => void;
  stop: () => void;
}

export function isSttSupported(): boolean {
  if (typeof window === "undefined") return false;
  const w = window as unknown as Record<string, unknown>;
  return Boolean(w.SpeechRecognition || w.webkitSpeechRecognition);
}

export function startVoiceDictation(
  language: LanguageCode,
  onTranscript: (text: string) => void,
  onStatusChange: (listening: boolean, errorMsg?: string) => void,
): (() => void) | null {
  if (!isSttSupported()) {
    onStatusChange(false, "Browser voice dictation unavailable — type or click a sample chip instead.");
    return null;
  }

  const w = window as unknown as {
    SpeechRecognition?: new () => SpeechRecognitionLike;
    webkitSpeechRecognition?: new () => SpeechRecognitionLike;
  };
  const Ctor = w.SpeechRecognition || w.webkitSpeechRecognition;
  if (!Ctor) return null;

  try {
    const recognition = new Ctor();
    recognition.lang = BCP47_MAP[language] || "en-US";
    recognition.interimResults = false;
    recognition.maxAlternatives = 1;

    recognition.onresult = (event) => {
      const transcript = event.results?.[0]?.[0]?.transcript || "";
      if (transcript) onTranscript(transcript);
    };
    recognition.onerror = (event) => {
      onStatusChange(false, `Mic notice (${event.error}): you can type or click a 1-click demo chip.`);
    };
    recognition.onend = () => {
      onStatusChange(false);
    };

    onStatusChange(true);
    recognition.start();
    return () => recognition.stop();
  } catch {
    onStatusChange(false, "Microphone unavailable — type or click a sample chip.");
    return null;
  }
}
