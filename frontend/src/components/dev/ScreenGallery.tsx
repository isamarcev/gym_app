"use client";

import { useEffect, useState } from "react";
import { PhoneFrame } from "@/components/dev/PhoneFrame";
import { SCREENS, type ScreenEntry } from "@/components/dev/registry";

function Stage({ entry }: { entry: ScreenEntry }) {
  const content = entry.render();
  if (entry.frame === false) return <>{content}</>;
  return (
    <PhoneFrame
      statusBar={entry.statusBar ?? true}
      homeIndicator={entry.homeIndicator ?? true}
    >
      {content}
    </PhoneFrame>
  );
}

function EntryLabel({ entry }: { entry: ScreenEntry }) {
  return (
    <div className="flex items-baseline gap-2">
      <a
        href={`#${entry.id}`}
        className="rounded-[5px] bg-ink/9 px-[7px] py-[3px] font-mono text-[10.5px] font-semibold text-ink"
      >
        {entry.id}
      </a>
      <span className="text-mini text-ink/55">{entry.title}</span>
      {entry.ref && <span className="font-mono text-[10.5px] text-primary">{entry.ref}</span>}
    </div>
  );
}

/**
 * Screen gallery for acceptance: a wall of every frame at once, or one screen
 * in focus with its mockup ref.
 *
 * Deep links go through `window.location.hash` on purpose — `useSearchParams`
 * fails `next build` unless the whole tree sits inside <Suspense>.
 */
export function ScreenGallery() {
  const [focusId, setFocusId] = useState<string | null>(null);
  const [resetKey, setResetKey] = useState(0);

  useEffect(() => {
    function readHash() {
      setFocusId(window.location.hash.slice(1) || null);
    }
    readHash();
    window.addEventListener("hashchange", readHash);
    return () => window.removeEventListener("hashchange", readHash);
  }, []);

  const focused = SCREENS.find((entry) => entry.id === focusId) ?? null;

  if (focused) {
    return (
      <main className="min-h-dvh bg-surface px-11 py-9">
        <div className="mb-6 flex flex-wrap items-center gap-3">
          <button
            type="button"
            onClick={() => {
              window.location.hash = "";
            }}
            className="rounded-field border border-ink/16 px-3 py-[7px] text-note font-semibold text-ink active:opacity-70"
          >
            All screens
          </button>
          <button
            type="button"
            onClick={() => setResetKey((value) => value + 1)}
            className="rounded-field border border-ink/16 px-3 py-[7px] text-note font-semibold text-ink active:opacity-70"
          >
            Reset
          </button>
          <EntryLabel entry={focused} />
        </div>
        {focused.note && (
          <p className="mb-6 max-w-[560px] text-note text-muted">{focused.note}</p>
        )}
        <Stage key={`${focused.id}-${resetKey}`} entry={focused} />
      </main>
    );
  }

  return (
    <main className="min-h-dvh bg-surface px-11 py-9">
      <h1 className="font-heading text-title text-ink">
        Gymlog · screens on fixtures
      </h1>
      <p className="mt-2 mb-9 max-w-[560px] text-copy text-muted">
        Acceptance tool: the screens here run on fixtures and never call the
        backend — the live routes render the same screens against /v1. Tap an
        id to focus one screen.
      </p>
      <div className="flex flex-wrap gap-9">
        {SCREENS.map((entry) => (
          <div key={entry.id} id={`wall-${entry.id}`} className="flex flex-none flex-col gap-[10px]">
            <EntryLabel entry={entry} />
            <Stage entry={entry} />
          </div>
        ))}
      </div>
    </main>
  );
}
