"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { SubPage } from "@/components/chrome/Page";
import { CarryOver } from "@/components/program/CarryOver";
import { HistoryDetailScreen } from "@/components/screens/HistoryDetailScreen";
import { CorrectSheet } from "@/components/session/CorrectSheet";
import { Button, Notice } from "@/components/ui/controls";
import { LoadState } from "@/components/ui/LoadState";
import { getSession, sendEvent } from "@/lib/diary";
import { draftFromSession, saveCopy } from "@/lib/programDraft";
import type { SessionItem, SessionSet } from "@/lib/types";
import { useAction } from "@/lib/useAction";
import { useLoad } from "@/lib/useLoad";

export function HistoryDetailContainer({ id, justDone }: { id: string; justDone: boolean }) {
  const router = useRouter();
  const load = useLoad(id, () => getSession(id));
  const [correcting, setCorrecting] = useState<{ item: SessionItem; row: SessionSet } | null>(null);
  const [carrying, setCarrying] = useState(false);
  const { busy, error, setError, run } = useAction();
  const session = load.data;
  return (
    <SubPage title={session?.name ?? "Тренування"} parent={justDone ? "/" : "/history"}>
      {justDone && <Notice>Тренування збережено.</Notice>}
      <LoadState load={load}>
        {(data) => (
          <>
            <HistoryDetailScreen
              session={data}
              onCorrect={(item, row) => {
                setError(null);
                setCorrecting({ item, row });
              }}
            />
            {data.status === "finished" && (
              <div className="flex flex-col gap-2">
                {data.programId && (
                  <Button size="lg" onPress={() => setCarrying(true)}>
                    Перенести результати в план
                  </Button>
                )}
                <Button
                  size="lg"
                  icon="copy"
                  onPress={() => {
                    saveCopy(draftFromSession(data));
                    router.push("/programs/new?copy=1");
                  }}
                >
                  Повторити як нову програму
                </Button>
                {justDone && (
                  <Button tone="primary" size="lg" onPress={() => router.push("/")}>
                    На головну
                  </Button>
                )}
              </div>
            )}
          </>
        )}
      </LoadState>
      {session && correcting && (
        <CorrectSheet
          {...correcting}
          busy={busy}
          error={error}
          onClose={() => setCorrecting(null)}
          onSave={(actual, reason) =>
            void run(async () => {
              load.set(
                await sendEvent(
                  session.id,
                  { type: "correct_result", setId: correcting.row.id, actual, reason },
                  { version: session.version },
                ),
              );
              setCorrecting(null);
            })
          }
        />
      )}
      {session && carrying && <CarryOver session={session} onClose={() => setCarrying(false)} />}
    </SubPage>
  );
}
