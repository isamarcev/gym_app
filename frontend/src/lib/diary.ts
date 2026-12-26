/** Calls of the diary API, one function per endpoint. */

import { apiGet, apiWrite, type WriteOptions } from "@/lib/api";
import type {
  Comparison,
  Exercise,
  ExerciseStats,
  HistoryPage,
  ImportBatch,
  Me,
  Measurements,
  Program,
  ProgramSummary,
  Session,
  SessionEvent,
  Today,
  WeeklyStats,
} from "@/lib/types";

export interface Period {
  from: string;
  to: string;
}

export const getToday = () => apiGet<Today>("/today");

export const listExercises = (archived = false) =>
  apiGet<Exercise[]>("/exercises", { archived });
export const createExercise = (body: {
  name: string;
  mode: string;
  countMode: string;
  muscleGroup: string;
  equipmentKey: string;
  stepKg: string;
}) => apiWrite<Exercise>("POST", "/exercises", body);
export const editExercise = (
  id: string,
  body: { name?: string; stepKg?: string; archived?: boolean },
) => apiWrite<Exercise>("PATCH", `/exercises/${id}`, body);

export const listPrograms = () => apiGet<ProgramSummary[]>("/programs");
export const getProgram = (id: string) => apiGet<Program>(`/programs/${id}`);
export const createProgram = (body: unknown, options?: WriteOptions) =>
  apiWrite<Program>("POST", "/programs", body, options);
export const publishRevision = (id: string, body: unknown, options?: WriteOptions) =>
  apiWrite<Program>("POST", `/programs/${id}/revisions`, body, options);
export type ProgramAction = "activate" | "archive" | "next_round" | "skip_slot" | "undo_skip";
export const programAction = (id: string, action: ProgramAction, slotId?: string) =>
  apiWrite<Program>("POST", `/programs/${id}/actions`, { action, slotId: slotId ?? null });

export const startSession = (body: {
  slotId?: string;
  programId?: string;
  dayKey?: string;
}) => apiWrite<Session>("POST", "/sessions", body);
export const getSession = (id: string) => apiGet<Session>(`/sessions/${id}`);
export const listSessions = (params: {
  from?: string;
  to?: string;
  variantId?: string;
  programId?: string;
  cursor?: string | null;
  limit?: number;
}) => apiGet<HistoryPage>("/sessions", params);
export const sendEvent = (id: string, event: SessionEvent, options: WriteOptions) =>
  apiWrite<Session>("POST", `/sessions/${id}/events`, event, options);

export const weeklyStats = (period: Period) => apiGet<WeeklyStats>("/stats/weekly", { ...period });
export const exerciseStats = (period: Period, variantId: string, minReps: number) =>
  apiGet<ExerciseStats>("/stats/exercise", { ...period, variantId, minReps });
export const comparison = (period: Period, programId?: string, dayKey?: string) =>
  apiGet<Comparison>("/stats/comparison", { ...period, programId, dayKey });

export const getMeasurements = (period: Period) =>
  apiGet<Measurements>("/measurements", { ...period });
export const saveMeasurements = (
  date: string,
  values: { metric: string; value: string | null }[],
) => apiWrite<unknown>("PUT", "/measurements", { date, values });

export const saveSettings = (body: { timerEnabled?: boolean; defaultRestS?: number }) =>
  apiWrite<Me["settings"]>("PATCH", "/me/settings", body);
export const logout = () => apiWrite<unknown>("POST", "/logout", undefined);

export const stageImport = (filename: string, contentBase64: string) =>
  apiWrite<ImportBatch>("POST", "/imports", { filename, contentBase64 });
export const applyImport = (
  id: string,
  body: {
    year: number | null;
    mapping: { name: string; variantId: string | null }[];
    acceptInherited: boolean;
    excluded: string[];
  },
) => apiWrite<ImportBatch>("POST", `/imports/${id}/apply`, body);
export const revertImport = (id: string) =>
  apiWrite<ImportBatch>("POST", `/imports/${id}/revert`, undefined);
export const listImports = () =>
  apiGet<Pick<ImportBatch, "id" | "filename" | "status" | "result">[]>("/imports");
