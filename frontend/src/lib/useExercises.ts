"use client";

import { useMemo } from "react";
import { listExercises } from "@/lib/diary";
import type { Exercise } from "@/lib/types";
import { useLoad } from "@/lib/useLoad";

/** The owner's exercises with an index by id, archived ones included. */
export function useExercises() {
  const load = useLoad("exercises", () => listExercises(true));
  const { data, set } = load;
  const byId = useMemo(() => new Map((data ?? []).map((e) => [e.id, e])), [data]);
  const put = (exercise: Exercise) =>
    set(
      [...(data ?? []).filter((e) => e.id !== exercise.id), exercise].sort((a, b) =>
        a.name.localeCompare(b.name, "uk"),
      ),
    );
  return { load, list: data ?? [], byId, put };
}
