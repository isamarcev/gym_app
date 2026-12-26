"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { TabPage } from "@/components/chrome/Page";
import { Button, Card, Notice, StateBlock } from "@/components/ui/controls";
import { LoadState } from "@/components/ui/LoadState";
import { getProgram, listPrograms, programAction, type ProgramAction } from "@/lib/diary";
import { draftFromProgram, saveCopy } from "@/lib/programDraft";
import type { ProgramSummary } from "@/lib/types";
import { useAction } from "@/lib/useAction";
import { useLoad } from "@/lib/useLoad";

const GROUPS: { state: ProgramSummary["state"]; title: string }[] = [
  { state: "active", title: "Активна" },
  { state: "draft", title: "Чернетки" },
  { state: "archived", title: "Архів" },
];

export function ProgramsContainer() {
  const router = useRouter();
  const load = useLoad("programs", listPrograms);
  const { busy, error, run } = useAction();

  const act = (program: ProgramSummary, action: ProgramAction) =>
    void run(async () => {
      await programAction(program.id, action);
      load.reload();
    });
  const copy = (program: ProgramSummary) =>
    void run(async () => {
      saveCopy(draftFromProgram(await getProgram(program.id), true));
      router.push("/programs/new?copy=1");
    });

  return (
    <TabPage title="Програми">
      {error && <Notice tone="danger">{error}</Notice>}
      <Button tone="primary" size="lg" icon="plus" onPress={() => router.push("/programs/new")}>
        Нова програма
      </Button>
      <LoadState load={load}>
        {(programs) =>
          programs.length === 0 ? (
            <StateBlock
              title="Тут будуть ваші програми"
              text="Програма складається з днів: наприклад, A, B і C. Їх можна проходити в будь-який день тижня."
            />
          ) : (
            GROUPS.map(({ state, title }) => {
              const group = programs.filter((p) => p.state === state);
              if (!group.length) return null;
              return (
                <section key={state} className="flex flex-col gap-2">
                  <h2 className="pt-2 text-copy font-bold">{title}</h2>
                  {group.map((program) => (
                    <Card key={program.id} className="flex flex-col gap-3">
                      <Link href={`/programs/${program.id}`} className="block">
                        <span className="block font-heading text-title font-bold">
                          {program.name}
                        </span>
                        <span className="block text-note text-muted">
                          {program.dayNames.join(" · ")}
                          {program.state === "active" ? ` · коло ${program.currentRound}` : ""}
                          {program.roundsTarget ? ` з ${program.roundsTarget}` : ""}
                          {program.weeklyTarget ? ` · ${program.weeklyTarget} на тиждень` : ""}
                        </span>
                      </Link>
                      <div className="flex flex-wrap gap-2">
                        {program.state !== "active" && (
                          <Button disabled={busy} onPress={() => act(program, "activate")}>
                            Зробити активною
                          </Button>
                        )}
                        <Button onPress={() => router.push(`/programs/${program.id}`)}>
                          Редагувати
                        </Button>
                        <Button disabled={busy} icon="copy" onPress={() => copy(program)}>
                          Копія
                        </Button>
                        {program.state === "active" && (
                          <Button tone="danger" disabled={busy} onPress={() => act(program, "archive")}>
                            Завершити
                          </Button>
                        )}
                      </div>
                    </Card>
                  ))}
                </section>
              );
            })
          )
        }
      </LoadState>
    </TabPage>
  );
}
