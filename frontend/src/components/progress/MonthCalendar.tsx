"use client";

import { Card, IconButton } from "@/components/ui/controls";
import { cn } from "@/lib/cn";
import { isoDate } from "@/lib/format";

const WEEKDAYS = ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Нд"];
const TITLE = new Intl.DateTimeFormat("uk", { month: "long", year: "numeric" });

export function MonthCalendar({
  month,
  marked,
  selected,
  onMonth,
  onSelect,
}: {
  month: Date;
  marked: Set<string>;
  selected: string | null;
  onMonth: (month: Date) => void;
  onSelect: (day: string) => void;
}) {
  const year = month.getFullYear();
  const index = month.getMonth();
  const lead = (new Date(year, index, 1).getDay() + 6) % 7;
  const count = new Date(year, index + 1, 0).getDate();
  const today = isoDate(new Date());
  return (
    <Card flush className="px-2 py-3">
      <div className="flex items-center justify-between">
        <IconButton icon="back" label="Попередній місяць" onPress={() => onMonth(new Date(year, index - 1, 1))} />
        <h2 className="text-copy font-bold">{TITLE.format(month)}</h2>
        <IconButton icon="next" label="Наступний місяць" onPress={() => onMonth(new Date(year, index + 1, 1))} />
      </div>
      <div className="grid grid-cols-7 text-center">
        {WEEKDAYS.map((name) => (
          <span key={name} className="py-1 text-mini text-muted">
            {name}
          </span>
        ))}
        {Array.from({ length: lead }, (_, i) => (
          <span key={`lead-${i}`} />
        ))}
        {Array.from({ length: count }, (_, i) => {
          const iso = isoDate(new Date(year, index, i + 1));
          const trained = marked.has(iso);
          return (
            <button
              key={iso}
              type="button"
              disabled={!trained}
              aria-pressed={selected === iso}
              aria-label={`${i + 1}${trained ? ", було тренування" : ""}`}
              onClick={() => onSelect(iso)}
              className="flex min-h-11 items-center justify-center"
            >
              <span
                className={cn(
                  "flex h-9 w-9 items-center justify-center rounded-full text-copy",
                  trained ? "bg-done-soft font-bold text-done" : "text-muted",
                  selected === iso && "bg-done text-canvas",
                  iso === today && "ring-2 ring-primary",
                )}
              >
                {i + 1}
              </span>
            </button>
          );
        })}
      </div>
    </Card>
  );
}
