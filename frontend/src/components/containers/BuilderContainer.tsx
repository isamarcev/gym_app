"use client";

import { useRouter } from "next/navigation";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { SubPage } from "@/components/chrome/Page";
import { BuilderScreen } from "@/components/screens/BuilderScreen";
import { Button, Notice } from "@/components/ui/controls";
import { LoadState } from "@/components/ui/LoadState";
import { Sheet } from "@/components/ui/Sheet";
import { newId } from "@/lib/api";
import { createProgram, getProgram, programAction, publishRevision } from "@/lib/diary";
import {
  DraftError,
  draftFromProgram,
  emptyProgram,
  takeCopy,
  toWire,
  type ProgramDraft,
} from "@/lib/programDraft";
import { guardClosing } from "@/lib/telegram";
import type { Exercise, Program } from "@/lib/types";
import { useAction } from "@/lib/useAction";
import { useExercises } from "@/lib/useExercises";
import { useLoad } from "@/lib/useLoad";

/** `id` edits a program, no `id` creates one; `copied` starts from a copy. */
export function BuilderContainer({ id, copied = false }: { id?: string; copied?: boolean }) {
  const exercises = useExercises();
  const program = useLoad<Program | false>(id ?? "new", async () => (id ? getProgram(id) : false));
  const both = useMemo(
    () => ({
      ...program,
      data:
        program.data !== null && exercises.load.data ? { program: program.data || null } : null,
      error: program.error ?? exercises.load.error,
      reload: () => {
        program.reload();
        exercises.load.reload();
      },
      set: () => undefined,
    }),
    [exercises.load, program],
  );
  return (
    <LoadState load={both}>
      {({ program: loaded }) => (
        <Editor
          key={loaded?.id ?? "new"}
          program={loaded}
          copied={copied}
          exercises={exercises.list}
          byId={exercises.byId}
          onExerciseCreated={exercises.put}
        />
      )}
    </LoadState>
  );
}

function Editor({
  program: initial,
  copied,
  exercises,
  byId,
  onExerciseCreated,
}: {
  program: Program | null;
  copied: boolean;
  exercises: Exercise[];
  byId: Map<string, Exercise>;
  onExerciseCreated: (exercise: Exercise) => void;
}) {
  const router = useRouter();
  const [program, setProgram] = useState(initial);
  const [draft, setDraft] = useState<ProgramDraft>(() =>
    initial
      ? draftFromProgram(initial)
      : ((copied ? takeCopy() : null) ?? emptyProgram()),
  );
  const [dirty, setDirty] = useState(!initial && copied);
  const [saved, setSaved] = useState(false);
  const [leaving, setLeaving] = useState(false);
  const [focus, setFocus] = useState<{ dayKey?: string; itemKey?: string } | null>(null);
  const { busy, error, setError, run } = useAction();
  // One key per attempt to save the same content: a repeat after a lost
  // answer must not create a second program.
  const attempt = useRef<{ body: string; key: string } | null>(null);

  useEffect(() => {
    guardClosing(dirty);
    return () => guardClosing(false);
  }, [dirty]);
  const onBack = useCallback(() => {
    if (!dirty) return true;
    setLeaving(true);
    return false;
  }, [dirty]);

  function save(activate: boolean) {
    let body: ReturnType<typeof toWire>;
    try {
      body = toWire(draft, byId);
    } catch (cause) {
      if (!(cause instanceof DraftError)) throw cause;
      setError(cause.message);
      setFocus({ dayKey: cause.dayKey, itemKey: cause.itemKey });
      return;
    }
    const text = JSON.stringify([body, program?.revisionNo]);
    if (attempt.current?.body !== text) attempt.current = { body: text, key: newId() };
    const { key } = attempt.current;
    void run(async () => {
      const next = program
        ? await publishRevision(program.id, { ...body, baseRevision: program.revisionNo }, { key })
        : await createProgram(body, { key });
      setProgram(next);
      setDirty(false);
      if (activate) {
        await programAction(next.id, "activate");
        router.push("/");
        return;
      }
      setSaved(true);
      if (!program) router.replace(`/programs/${next.id}`);
    });
  }

  return (
    <SubPage
      title={program ? "Редагування програми" : "Нова програма"}
      parent="/programs"
      onBack={onBack}
      footer={
        <>
          <Button
            tone={program?.state === "active" ? "primary" : "plain"}
            size="lg"
            disabled={busy || (!dirty && Boolean(program))}
            onPress={() => save(false)}
          >
            {busy ? "Зберігаю…" : program ? "Зберегти" : "У чернетки"}
          </Button>
          {program?.state !== "active" && (
            <Button tone="primary" size="lg" disabled={busy} onPress={() => save(true)}>
              Активувати
            </Button>
          )}
        </>
      }
    >
      {error && <Notice tone="danger">{error}</Notice>}
      {saved && !dirty && (
        <Notice>
          Збережено, версія {program?.revisionNo}. Минулі тренування зберегли свій план.
          {program?.state === "active" ? " Додані дні з’являться з наступного кола." : ""}
        </Notice>
      )}
      <BuilderScreen
        draft={draft}
        exercises={exercises}
        byId={byId}
        focus={focus}
        onExerciseCreated={onExerciseCreated}
        onChange={(next) => {
          setDraft(next);
          setDirty(true);
          setSaved(false);
          setError(null);
        }}
      />
      {leaving && (
        <Sheet
          title="Є незбережені зміни"
          onClose={() => setLeaving(false)}
          footer={
            <Button tone="danger" size="lg" onPress={() => router.push("/programs")}>
              Вийти без збереження
            </Button>
          }
        >
          <p className="text-copy text-muted">Якщо вийти зараз, зміни в програмі зникнуть.</p>
        </Sheet>
      )}
    </SubPage>
  );
}
