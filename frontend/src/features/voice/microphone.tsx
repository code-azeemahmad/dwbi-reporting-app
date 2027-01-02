"use client";

import { Mic, Square } from "lucide-react";
import { useEffect, useId, useSyncExternalStore } from "react";

import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";

import { LANGUAGES, recognitionClass, type Language } from "./recognition";
import { useSpeech } from "./use-speech";

const STORAGE_KEY = "voice-language";
const CHANGED = "voice-language-changed";

function subscribe(onChange: () => void) {
  window.addEventListener(CHANGED, onChange);
  return () => window.removeEventListener(CHANGED, onChange);
}

function readLanguage(): Language {
  try {
    return localStorage.getItem(STORAGE_KEY) === "ur" ? "ur" : "en";
  } catch {
    return "en"; // storage can be switched off
  }
}

function chooseLanguage(language: Language) {
  try {
    localStorage.setItem(STORAGE_KEY, language);
  } catch {
    return; // stays as it is
  }
  window.dispatchEvent(new Event(CHANGED));
}

const never = () => () => {};

/**
 * Speaking instead of typing, in English or Urdu. Shows nothing in browsers without speech
 * recognition, such as Firefox.
 */
export function Microphone({
  label,
  onPhrase,
  onListening,
  disabled,
  className,
}: {
  /** What is spoken, e.g. "the description". */
  label: string;
  onPhrase: (text: string) => void;
  /** Told when listening starts and ends, to wait for the last words before sending. */
  onListening?: (listening: boolean) => void;
  disabled?: boolean;
  className?: string;
}) {
  const supported = useSyncExternalStore(
    never,
    () => recognitionClass() !== undefined,
    () => false,
  );
  const language = useSyncExternalStore<Language>(
    subscribe,
    readLanguage,
    () => "en",
  );
  const { listening, interim, problem, start, stop } = useSpeech(onPhrase);
  const statusId = useId();
  useEffect(() => {
    onListening?.(listening);
  }, [listening, onListening]);
  useEffect(() => {
    if (disabled) stop();
  }, [disabled, stop]);
  if (!supported) return null;
  return (
    <div className={cn("flex min-w-0 flex-wrap items-center gap-2", className)}>
      <Button
        type="button"
        variant={listening ? "destructive" : "outline"}
        size="sm"
        disabled={disabled && !listening}
        aria-pressed={listening}
        aria-describedby={statusId}
        aria-label={listening ? `Stop speaking ${label}` : `Speak ${label}`}
        onClick={() => (listening ? stop() : start(language))}
      >
        {listening ? <Square aria-hidden /> : <Mic aria-hidden />}
        {listening ? "Stop" : "Speak"}
      </Button>
      <div
        role="group"
        aria-label="Spoken language"
        className="flex overflow-hidden rounded-md border"
      >
        {(Object.keys(LANGUAGES) as Language[]).map((l) => (
          <button
            key={l}
            type="button"
            aria-pressed={language === l}
            aria-label={LANGUAGES[l].label}
            disabled={listening || disabled}
            onClick={() => chooseLanguage(l)}
            className={cn(
              "min-h-10 px-3 text-sm outline-none mouse:min-h-8 focus-visible:ring-[3px] focus-visible:ring-ring/50 disabled:opacity-60",
              language === l
                ? "bg-primary text-primary-foreground"
                : "bg-background hover:bg-muted",
            )}
          >
            {LANGUAGES[l].short}
          </button>
        ))}
      </div>
      <div className="min-w-0 flex-1 basis-40 text-sm break-words">
        {/* Read aloud: that it listens, not every word, which it would hear again. */}
        <p
          id={statusId}
          role="status"
          className={problem ? "text-destructive" : "text-muted-foreground"}
        >
          {problem ?? (listening ? "Listening…" : "")}
        </p>
        {interim && (
          <p aria-hidden dir="auto" className="text-muted-foreground">
            {interim}
          </p>
        )}
      </div>
      <p className="basis-full text-xs text-muted-foreground">
        To recognise speech, your browser may send the sound to its maker, such
        as Google.
      </p>
    </div>
  );
}
