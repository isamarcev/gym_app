"use client";

import { useRouter } from "next/navigation";
import { useEffect } from "react";
import { useMe } from "@/components/containers/AppGate";
import { SubPage } from "@/components/chrome/Page";
import { SessionScreen } from "@/components/screens/SessionScreen";
import { StateBlock } from "@/components/ui/controls";
import { guardClosing, haptic, showBackButton } from "@/lib/telegram";
import { useLiveSession } from "@/lib/sync/useLiveSession";
import { useExercises } from "@/lib/useExercises";
import { useRestTimer } from "@/lib/restTimer";

export function SessionContainer({ id }: { id: string }) {
  const router = useRouter();
  const { me } = useMe();
  const exercises = useExercises();
  const live = useLiveSession(id, exercises.byId);
  const rest = useRestTimer(id);
  const { session, pending } = live;
  const { stop } = rest;

  useEffect(() => showBackButton(() => router.push("/")), [router]);
  useEffect(() => {
    guardClosing(pending > 0);
    return () => guardClosing(false);
  }, [pending]);
  useEffect(() => {
    if (!session || session.status === "active") return;
    stop();
    router.replace(session.status === "finished" ? `/history/${session.id}?done=1` : "/");
  }, [router, session, stop]);

  if (!session) {
    return (
      <SubPage title="Тренування" parent="/">
        <StateBlock
          title={live.loadError ? "Не вдалося відкрити" : "Відкриваю тренування…"}
          text={live.loadError ?? undefined}
        />
      </SubPage>
    );
  }
  return (
    <SessionScreen
      session={session}
      sync={live.sync}
      pending={pending}
      storageFailed={live.storageFailed}
      closing={live.closing}
      exercises={exercises.list}
      rest={rest}
      dispatch={live.dispatch}
      onExerciseCreated={exercises.put}
      onConfirmed={(_, restS) => {
        haptic("success");
        const seconds = restS ?? me.settings.default_rest_s;
        if (me.settings.timer_enabled && seconds > 0) rest.start(seconds);
      }}
      onRetry={live.retry}
      onTakeServer={live.takeServer}
      onKeepMine={live.keepMine}
    />
  );
}
