"use client";

import { HistoryDetailScreen } from "@/components/screens/HistoryDetailScreen";
import { SessionScreen, type SessionScreenProps } from "@/components/screens/SessionScreen";
import { TodayScreen } from "@/components/screens/TodayScreen";
import { SESSION, TODAY } from "@/lib/fixtures/diary";

export interface ScreenEntry {
  id: string;
  group: string;
  title: string;
  ref?: string;
  note?: string;
  frame?: boolean;
  statusBar?: boolean;
  homeIndicator?: boolean;
  render: () => React.ReactNode;
}

const nothing = () => undefined;
const session = (patch: Partial<SessionScreenProps>) => (
  <Scroll>
    <SessionScreen
      session={SESSION}
      sync={{ kind: "synced" }}
      pending={0}
      storageFailed={false}
      closing={false}
      exercises={[]}
      rest={{ left: null, extend: nothing, stop: nothing }}
      dispatch={nothing}
      onConfirmed={nothing}
      onExerciseCreated={nothing}
      onRetry={nothing}
      onTakeServer={nothing}
      onKeepMine={nothing}
      {...patch}
    />
  </Scroll>
);
const Scroll = ({ children }: { children: React.ReactNode }) => (
  <div className="h-full transform-gpu overflow-y-auto">{children}</div>
);

/** The same screens the app renders, on fixtures; nothing here calls the API. */
export const SCREENS: ScreenEntry[] = [
  { id: "session", group: "session", title: "Зал", ref: "F-003", render: () => session({}) },
  {
    id: "session-offline",
    group: "session",
    title: "Зал без зв’язку",
    ref: "D-005",
    render: () => session({ sync: { kind: "offline" }, pending: 2 }),
  },
  {
    id: "session-conflict",
    group: "session",
    title: "Зал, конфлікт версій",
    ref: "D-005",
    render: () => session({ sync: { kind: "conflict", server: SESSION }, pending: 1 }),
  },
  {
    id: "today",
    group: "today",
    title: "Сьогодні",
    ref: "F-002",
    render: () => (
      <Scroll>
        <div className="flex flex-col gap-3 p-4">
          <TodayScreen
            today={TODAY}
            busy={false}
            onStart={nothing}
            onContinue={nothing}
            onAction={nothing}
            onCreateProgram={nothing}
          />
        </div>
      </Scroll>
    ),
  },
  {
    id: "history-detail",
    group: "history",
    title: "Підсумок",
    ref: "F-004",
    render: () => (
      <Scroll>
        <div className="flex flex-col gap-3 p-4">
          <HistoryDetailScreen session={SESSION} onCorrect={nothing} />
        </div>
      </Scroll>
    ),
  },
];
