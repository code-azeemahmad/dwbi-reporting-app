import { vi } from "vitest";

import type { Recognition } from "@/features/voice/recognition";

/** Stands in for the browser's speech recognition; tests decide what it hears. */
export class FakeRecognition implements Recognition {
  static last: FakeRecognition | undefined;
  lang = "";
  continuous = false;
  interimResults = false;
  onresult: Recognition["onresult"] = null;
  onerror: Recognition["onerror"] = null;
  onend: Recognition["onend"] = null;
  start = vi.fn(() => {
    FakeRecognition.last = this;
  });
  stop = vi.fn(() => this.onend?.());
  abort = vi.fn();

  hear(transcript: string, isFinal = true) {
    const results = { length: 1, 0: { isFinal, 0: { transcript } } };
    this.onresult?.({ resultIndex: 0, results });
  }
}

export function installFakeSpeech() {
  FakeRecognition.last = undefined;
  vi.stubGlobal("SpeechRecognition", FakeRecognition);
}
