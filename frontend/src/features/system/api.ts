import { api } from "@/lib/api-client";

export interface Readiness {
  status: "ok" | "unavailable";
  database: "ok" | "unreachable";
}

export const systemKeys = { readiness: ["system", "readiness"] as const };

export function fetchReadiness(signal?: AbortSignal): Promise<Readiness> {
  return api.get<Readiness>("/health/ready", undefined, signal);
}
