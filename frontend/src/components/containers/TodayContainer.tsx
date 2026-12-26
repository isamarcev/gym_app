"use client";

import { useRouter } from "next/navigation";
import { TabPage } from "@/components/chrome/Page";
import { TodayScreen } from "@/components/screens/TodayScreen";
import { Notice } from "@/components/ui/controls";
import { LoadState } from "@/components/ui/LoadState";
import { getToday, programAction, startSession } from "@/lib/diary";
import { useAction } from "@/lib/useAction";
import { useLoad } from "@/lib/useLoad";

export function TodayContainer() {
  const router = useRouter();
  const load = useLoad("today", getToday);
  const { busy, error, run } = useAction();
  return (
    <TabPage title="Сьогодні">
      {error && <Notice tone="danger">{error}</Notice>}
      <LoadState load={load}>
        {(today) => (
          <TodayScreen
            today={today}
            busy={busy}
            onContinue={(id) => router.push(`/session/${id}`)}
            onCreateProgram={() => router.push("/programs/new")}
            onStart={(body) =>
              void run(async () => {
                const session = await startSession(body);
                router.push(`/session/${session.id}`);
              })
            }
            onAction={(action, slotId) =>
              void run(async () => {
                if (!today.program) return;
                await programAction(today.program.id, action, slotId);
                load.reload();
              })
            }
          />
        )}
      </LoadState>
    </TabPage>
  );
}
