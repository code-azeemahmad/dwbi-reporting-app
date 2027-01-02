"use client";

import { Loader2, SendHorizontal } from "lucide-react";
import { useState } from "react";

import { SectionCard } from "@/components/shared/section-card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Microphone } from "@/features/voice/microphone";
import { appendSpoken } from "@/features/voice/recognition";
import { errorMessage } from "@/lib/api-client";
import type { AskContext } from "@/types/assistant";

import { Answer } from "./answer";
import { useAsk, useAssistantStatus } from "./api";

const MIN_LENGTH = 2;
const MAX_LENGTH = 300; // as in the API

const EXAMPLES = [
  "What is the total number of classrooms?",
  "Which building has the most issues this year?",
  "How much did repairs cost each month?",
  "Show me critical issues that are still open",
];

/** Questions in everyday language. Presentation only: the API decides who may ask. */
export function AskPanel() {
  const { data: status } = useAssistantStatus();
  const [text, setText] = useState("");
  // Kept through an error or an unclear question, so that a follow-up still works.
  const [context, setContext] = useState<AskContext | null>(null);
  const [listening, setListening] = useState(false);
  const { mutate, data: answer, error, isPending, variables } = useAsk();
  if (!status || status.provider === "none") return null;

  const ask = (question: string) => {
    const said = question.trim();
    if (said.length < MIN_LENGTH || isPending || listening) return;
    setText(said);
    // The API uses the last look-up only for questions such as "and last year?".
    mutate(
      { question: said, previous: context },
      { onSuccess: (given) => setContext((last) => given.context ?? last) },
    );
  };
  return (
    <SectionCard
      title="Ask about your data"
      description="Type a question about rooms, issues, repairs or costs. Follow up with, for example, “and last year?”"
      className="print:hidden"
    >
      <form
        className="flex gap-2"
        onSubmit={(e) => {
          e.preventDefault();
          ask(text);
        }}
      >
        <Label htmlFor="assistant-question" className="sr-only">
          Your question
        </Label>
        <Input
          id="assistant-question"
          value={text}
          maxLength={MAX_LENGTH}
          dir="auto"
          autoComplete="off"
          enterKeyHint="send"
          placeholder={EXAMPLES[0]}
          disabled={!status.available}
          onChange={(e) => setText(e.target.value)}
          className="min-w-0 flex-1"
        />
        <Button
          type="submit"
          disabled={
            !status.available ||
            isPending ||
            listening ||
            text.trim().length < MIN_LENGTH
          }
        >
          {isPending ? (
            <Loader2 aria-hidden className="animate-spin" />
          ) : (
            <SendHorizontal aria-hidden />
          )}
          Ask
        </Button>
      </form>
      <Microphone
        className="mt-3"
        label="a question"
        disabled={!status.available || isPending}
        onListening={setListening}
        onPhrase={(said) =>
          setText((typed) => appendSpoken(typed, said).slice(0, MAX_LENGTH))
        }
      />
      {status.available ? (
        <div className="mt-3 flex flex-wrap gap-2">
          {EXAMPLES.map((example) => (
            <Button
              key={example}
              variant="outline"
              size="sm"
              className="h-auto min-h-10 max-w-full shrink text-left whitespace-normal mouse:h-auto mouse:min-h-8"
              disabled={isPending || listening}
              onClick={() => ask(example)}
            >
              {example}
            </Button>
          ))}
        </div>
      ) : (
        <p className="mt-3 text-sm text-muted-foreground">
          The assistant is not running right now. The Analytics page has the
          same figures.
        </p>
      )}
      {status.provider === "gemini" && (
        <p className="mt-3 text-xs text-muted-foreground">
          Your question and the names it can be about are sent to Google Gemini
          to be understood. The figures are not.
        </p>
      )}
      <div aria-live="polite" aria-busy={isPending}>
        {(isPending || error || answer) && (
          <div className="mt-4 space-y-3 border-t pt-4">
            <p dir="auto" className="text-sm break-words text-muted-foreground">
              {variables?.question}
            </p>
            {isPending ? (
              <p>Looking it up…</p>
            ) : error ? (
              <p role="alert" className="text-destructive">
                {errorMessage(error)}
              </p>
            ) : (
              answer && <Answer answer={answer} />
            )}
          </div>
        )}
      </div>
    </SectionCard>
  );
}
