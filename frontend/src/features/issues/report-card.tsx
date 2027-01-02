"use client";

import { Loader2, Sparkles } from "lucide-react";
import { useState } from "react";

import { SectionCard } from "@/components/shared/section-card";
import { Button } from "@/components/ui/button";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { useAssistantStatus, useReportDraft } from "@/features/assistant/api";
import { Microphone } from "@/features/voice/microphone";
import { appendSpoken } from "@/features/voice/recognition";
import { errorMessage } from "@/lib/api-client";
import type { DraftPlace, ReportDraft } from "@/types/assistant";

const MIN_LENGTH = 5;
const MAX_LENGTH = 1500; // as in the API

function resultText(draft: ReportDraft): string {
  if (!draft.description)
    return "What is wrong there? Add it above and fill in the form again, or write it below.";
  const how = draft.written_by_model ? "" : " with your own words";
  return `The form is filled in${how}. Please check it before you submit.`;
}

/** Say or type a report in one go; the form below is filled in from it, never submitted. */
export function ReportCard({
  onDraft,
  onPlace,
  disabled,
}: {
  /** Puts the draft into the form and returns what was already there and stays. */
  onDraft: (draft: ReportDraft) => string[];
  onPlace: (place: DraftPlace) => void;
  disabled?: boolean;
}) {
  const status = useAssistantStatus("reports");
  const [text, setText] = useState("");
  const [kept, setKept] = useState<string[]>([]);
  const [chosen, setChosen] = useState<DraftPlace>();
  const [listening, setListening] = useState(false);
  const { mutate, data: draft, error, isPending } = useReportDraft();

  const fill = () => {
    setChosen(undefined);
    mutate(text.trim(), { onSuccess: (found) => setKept(onDraft(found)) });
  };
  const choose = (place: DraftPlace) => {
    setChosen(place);
    onPlace(place);
  };
  const mayReachGoogle = status.data?.provider === "gemini" || status.isError;

  return (
    <SectionCard
      title="Describe the problem"
      description="Say or type everything at once, in English or Urdu. The form below is filled in for you to check."
      bodyClassName="space-y-3"
    >
      <Label htmlFor="report-text" className="sr-only">
        The problem in your own words
      </Label>
      <Textarea
        id="report-text"
        rows={3}
        dir="auto"
        value={text}
        maxLength={MAX_LENGTH}
        disabled={disabled}
        placeholder="e.g. Report this issue: location is N4, the ceiling fan is making noise"
        onChange={(e) => setText(e.target.value)}
      />
      <div className="flex flex-wrap items-center justify-between gap-3">
        <Microphone
          label="the problem"
          className="flex-1 basis-60"
          disabled={disabled || isPending}
          onListening={setListening}
          onPhrase={(said) =>
            setText((typed) => appendSpoken(typed, said).slice(0, MAX_LENGTH))
          }
        />
        <Button
          type="button"
          onClick={fill}
          disabled={
            disabled ||
            isPending ||
            listening ||
            status.isPending ||
            text.trim().length < MIN_LENGTH
          }
        >
          {isPending ? (
            <Loader2 aria-hidden className="animate-spin" />
          ) : (
            <Sparkles aria-hidden />
          )}
          Fill in the form
        </Button>
      </div>
      {mayReachGoogle && (
        <p className="text-xs text-muted-foreground">
          Your text and the list of problem types are sent to Google Gemini to
          write the report. Leave out names and other personal details.
        </p>
      )}
      <div aria-live="polite" aria-busy={isPending} className="text-sm">
        {isPending ? (
          <p>Writing your report…</p>
        ) : error ? (
          <p role="alert" className="text-destructive">
            {errorMessage(error)}
          </p>
        ) : (
          draft && (
            <div className="space-y-2 border-t pt-3">
              <p>{resultText(draft)}</p>
              {kept.length > 0 && (
                <p className="text-muted-foreground">
                  Kept what you had entered: {kept.join(", ")}.
                </p>
              )}
              {draft.place_note && !chosen && <p>{draft.place_note}</p>}
              {draft.place_options.length > 0 && (
                <div
                  role="group"
                  aria-label="Which place?"
                  className="flex flex-wrap gap-2"
                >
                  {draft.place_options.map((place) => (
                    <Button
                      key={place.room_id ?? place.floor_id ?? place.building_id}
                      type="button"
                      size="sm"
                      variant={chosen === place ? "default" : "outline"}
                      aria-pressed={chosen === place}
                      className="h-auto min-h-10 max-w-full shrink text-left whitespace-normal mouse:h-auto mouse:min-h-8"
                      onClick={() => choose(place)}
                    >
                      {place.label}
                    </Button>
                  ))}
                </div>
              )}
            </div>
          )
        )}
      </div>
    </SectionCard>
  );
}
