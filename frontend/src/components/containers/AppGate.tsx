"use client";

import { usePathname } from "next/navigation";
import { createContext, useCallback, useContext, useEffect, useState } from "react";
import { Button } from "@/components/ui/controls";
import { authenticate, BackendError, errorMessage } from "@/lib/api";
import { startTelegram } from "@/lib/telegram";
import type { Me } from "@/lib/types";

const MeContext = createContext<{ me: Me; setMe: (me: Me) => void } | null>(null);

export function useMe() {
  const value = useContext(MeContext);
  if (!value) throw new Error("useMe outside AppGate");
  return value;
}

/** Logs in before any screen renders. */
export function AppGate({ children }: { children: React.ReactNode }) {
  const path = usePathname();
  const gallery = path.startsWith("/dev/");
  const [me, setMe] = useState<Me | null>(null);
  const [problem, setProblem] = useState<{ text: string; canRetry: boolean } | null>(null);

  const enter = useCallback(() => {
    setProblem(null);
    authenticate().then(setMe, (cause: unknown) => {
      const refused = cause instanceof BackendError && !cause.isTransient;
      setProblem({ text: errorMessage(cause), canRetry: !refused });
    });
  }, []);

  useEffect(() => {
    startTelegram();
    if (!gallery) enter();
  }, [enter, gallery]);

  if (gallery) return <>{children}</>;
  if (me) return <MeContext.Provider value={{ me, setMe }}>{children}</MeContext.Provider>;
  return (
    <main className="flex min-h-dvh flex-col items-start justify-center gap-4 px-6">
      <p className="font-heading text-[44px] leading-none font-extrabold">Підхід</p>
      {problem ? (
        <>
          <p role="alert" className="text-copy text-muted">
            {problem.text}
          </p>
          {problem.canRetry && (
            <Button tone="primary" onPress={enter}>
              Повторити
            </Button>
          )}
        </>
      ) : (
        <p className="text-copy text-muted">Відкриваю щоденник…</p>
      )}
    </main>
  );
}
