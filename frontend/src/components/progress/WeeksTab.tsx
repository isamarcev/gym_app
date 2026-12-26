"use client";

import { Card, StateBlock } from "@/components/ui/controls";
import { LoadState } from "@/components/ui/LoadState";
import { weeklyStats, type Period } from "@/lib/diary";
import { minutes, shortDate } from "@/lib/format";
import { useLoad } from "@/lib/useLoad";

export function WeeksTab({ period }: { period: Period }) {
  const load = useLoad(`${period.from}${period.to}`, () => weeklyStats(period));
  return (
    <LoadState load={load}>
      {({ weeks, target }) => {
        if (weeks.every((w) => w.sessions === 0)) {
          return <StateBlock title="За цей період тренувань немає" text="Оберіть довший період." />;
        }
        const top = Math.max(target ?? 0, ...weeks.map((w) => w.sessions));
        return (
          <Card flush>
            <table className="w-full text-note">
              <thead>
                <tr className="text-left text-muted">
                  <th className="px-4 py-2 font-medium">Тиждень</th>
                  <th className="py-2 font-medium">Занять{target ? `, мета ${target}` : ""}</th>
                  <th className="py-2 pr-2 text-right font-medium">Робочих</th>
                  <th className="py-2 pr-4 text-right font-medium">Кардіо</th>
                </tr>
              </thead>
              <tbody>
                {[...weeks].reverse().map((w) => (
                  <tr key={w.start} className="border-t border-line">
                    <td className="px-4 py-3 whitespace-nowrap">від {shortDate(w.start)}</td>
                    <td className="py-3 pr-3">
                      <span className="flex items-center gap-2">
                        <b className="w-4 font-heading text-[18px]">{w.sessions}</b>
                        <span aria-hidden className="h-3 flex-1 rounded-full bg-surface">
                          <span
                            className={`block h-3 rounded-full ${
                              target && w.sessions >= target ? "bg-done" : "bg-ink"
                            }`}
                            style={{ width: `${(w.sessions / top) * 100}%` }}
                          />
                        </span>
                      </span>
                    </td>
                    <td className="py-3 pr-2 text-right">{w.workSets}</td>
                    <td className="py-3 pr-4 text-right whitespace-nowrap">
                      {w.cardioSeconds ? minutes(w.cardioSeconds) : "—"}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </Card>
        );
      }}
    </LoadState>
  );
}
