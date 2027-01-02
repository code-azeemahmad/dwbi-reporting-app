"use client";

import { useCallback, useEffect, useRef, useState } from "react";

import {
  LANGUAGES,
  newPart,
  problemText,
  recognitionClass,
  type Language,
  type Recognition,
} from "./recognition";

/** One microphone at a time, although a page can have several buttons. */
let active: Recognition | null = null;

/**
 * Listens while switched on and passes on each finished phrase. The microphone is released
 * when the component goes away, and when the page is hidden.
 */
export function useSpeech(onPhrase: (text: string) => void) {
  const recognition = useRef<Recognition | null>(null);
  const deliver = useRef(onPhrase);
  const [listening, setListening] = useState(false);
  const [interim, setInterim] = useState("");
  const [problem, setProblem] = useState<string>();

  useEffect(() => {
    deliver.current = onPhrase;
  });

  const abort = useCallback(() => {
    recognition.current?.abort();
    recognition.current = null;
  }, []);

  useEffect(() => {
    const onHide = () => document.hidden && recognition.current?.stop();
    document.addEventListener("visibilitychange", onHide);
    return () => {
      document.removeEventListener("visibilitychange", onHide);
      abort();
      // A page that is only hidden keeps its state and can come back.
      setListening(false);
      setInterim("");
    };
  }, [abort]);

  const start = (language: Language) => {
    const Class = recognitionClass();
    if (!Class) return;
    abort();
    active?.stop();
    const current = new Class();
    recognition.current = current;
    active = current;
    let lastPhrase = "";
    const isCurrent = () => recognition.current === current;
    current.lang = LANGUAGES[language].code;
    current.continuous = true;
    current.interimResults = true;
    current.onresult = ({ results, resultIndex }) => {
      if (!isCurrent()) return;
      let unfinished = "";
      for (let i = resultIndex; i < results.length; i++) {
        const text = results[i][0].transcript;
        if (results[i].isFinal) {
          const added = newPart(lastPhrase, text);
          lastPhrase = text;
          if (added) deliver.current(added);
        } else unfinished += text;
      }
      setInterim(unfinished);
    };
    current.onerror = ({ error }) => {
      if (isCurrent()) setProblem(problemText(error));
    };
    current.onend = () => {
      if (active === current) active = null;
      if (!isCurrent()) return;
      recognition.current = null;
      setListening(false);
      setInterim("");
    };
    setProblem(undefined);
    try {
      current.start();
      setListening(true);
    } catch {
      recognition.current = null;
      setProblem(problemText("failed"));
    }
  };

  // Ends after the last words have been recognised.
  const stop = useCallback(() => recognition.current?.stop(), []);
  return { listening, interim, problem, start, stop };
}
