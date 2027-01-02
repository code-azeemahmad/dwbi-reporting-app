/** Responses of /api/v1/assistant (backend: app/schemas/assistant.py). */

import type { ExploreResult } from "./analytics";
import type { IssueListItem, IssuePriority } from "./api";

export interface AssistantStatus {
  available: boolean;
  /** "gemini" means the question is sent to Google. */
  provider: "none" | "ollama" | "gemini";
}

export interface AnswerPart {
  sentence: string;
  /** How the question was read, so that a misreading can be seen. */
  understood: { label: string; value: string }[];
  result: ExploreResult | null;
  /** The same question as it can be opened in the explorer. */
  query: {
    measure: string;
    rows: string;
    columns: string | null;
    filters: Record<string, string | null>;
  } | null;
  issues: IssueListItem[] | null;
  issue_total: number | null;
}

/** What was looked up last; sent back unchanged with the next question. */
export interface AskContext {
  question: string;
  split_by: string | null;
  then_by: string | null;
  [name: string]: unknown;
}

export interface AskResponse {
  status: "answered" | "unclear" | "not_allowed" | "unsupported";
  message: string | null;
  parts: AnswerPart[];
  /** Words of the question that had no influence on the answer. */
  unused: string[];
  context: AskContext | null;
}

export interface DraftPlace {
  department_id: string;
  building_id: string;
  floor_id: string | null;
  room_id: string | null;
  label: string;
}

/** A spoken report as a suggestion for the form; nothing has been saved. */
export interface ReportDraft {
  place: DraftPlace | null;
  /** What an unclear or contradictory place could be, and why it is unclear. */
  place_options: DraftPlace[];
  place_note: string | null;
  category_id: string | null;
  /** Null when only a place was named: what is wrong is still missing. */
  priority: IssuePriority | null;
  title: string | null;
  description: string | null;
  written_by_model: boolean;
}
