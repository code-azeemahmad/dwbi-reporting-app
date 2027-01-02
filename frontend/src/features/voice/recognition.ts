/**
 * The browser's own speech recognition (Web Speech API). Some browsers send the sound to
 * their maker to recognise it; the application never receives or stores it.
 */

export const LANGUAGES = {
  en: { code: "en-US", label: "English", short: "EN" },
  ur: { code: "ur-PK", label: "Urdu", short: "اردو" },
} as const;
export type Language = keyof typeof LANGUAGES;

interface Alternative {
  transcript: string;
}
interface Result {
  readonly isFinal: boolean;
  readonly [index: number]: Alternative;
}
export interface RecognitionEvent {
  resultIndex: number;
  results: { readonly length: number; readonly [index: number]: Result };
}

/** The part of the API that is used; TypeScript does not know it yet. */
export interface Recognition {
  lang: string;
  continuous: boolean;
  interimResults: boolean;
  onresult: ((event: RecognitionEvent) => void) | null;
  onerror: ((event: { error: string }) => void) | null;
  onend: (() => void) | null;
  start: () => void;
  stop: () => void;
  abort: () => void;
}
type RecognitionClass = new () => Recognition;

export function recognitionClass(): RecognitionClass | undefined {
  if (typeof window === "undefined") return undefined;
  const w = window as unknown as Record<string, RecognitionClass | undefined>;
  return w.SpeechRecognition ?? w.webkitSpeechRecognition;
}

/** A problem in words; undefined for what needs no message, such as silence. */
export function problemText(error: string): string | undefined {
  switch (error) {
    case "not-allowed":
    case "service-not-allowed":
      return "The microphone is blocked. Allow it in the browser's site settings.";
    case "audio-capture":
      return "No microphone was found.";
    case "network":
      return "Speech recognition needs an internet connection.";
    case "language-not-supported":
      return "This browser cannot recognise this language. Try the other one.";
    case "no-speech":
    case "aborted":
      return undefined;
    default:
      return "Speech recognition stopped. Please try again.";
  }
}

/**
 * What a finished phrase adds to the one before. Chrome on Android repeats a phrase while it
 * grows ("the fan", "the fan is broken"), each time as if it were finished.
 */
export function newPart(previous: string, phrase: string): string {
  const before = previous.trim().toLowerCase();
  const now = phrase.trim();
  return before && now.toLowerCase().startsWith(before)
    ? now.slice(before.length).trim()
    : now;
}

/** New text after what is already there, with one space between. */
export function appendSpoken(current: string, spoken: string): string {
  const added = spoken.trim();
  if (!added) return current;
  return current.trim() ? `${current.trimEnd()} ${added}` : added;
}
