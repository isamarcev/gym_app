"use client";

import { useMemo, useState } from "react";
import { TabPage } from "@/components/chrome/Page";
import { BodyTab } from "@/components/progress/BodyTab";
import { StrengthTab } from "@/components/progress/StrengthTab";
import { TableTab } from "@/components/progress/TableTab";
import { WeeksTab } from "@/components/progress/WeeksTab";
import { Field, FIELD, Segments } from "@/components/ui/controls";
import { daysAgo, isoDate } from "@/lib/format";

type Tab = "strength" | "table" | "weeks" | "body";
type Span = "4" | "8" | "12" | "own";

export function ProgressContainer() {
  const [tab, setTab] = useState<Tab>("strength");
  const [span, setSpan] = useState<Span>("8");
  const [from, setFrom] = useState(() => daysAgo(56));
  const [to, setTo] = useState(() => isoDate(new Date()));
  const period = useMemo(() => {
    if (span !== "own") return { from: daysAgo(Number(span) * 7 - 1), to: isoDate(new Date()) };
    return from <= to ? { from, to } : { from: to, to: from };
  }, [span, from, to]);

  return (
    <TabPage title="Прогрес">
      <Segments
        label="Розділ"
        value={tab}
        onChange={setTab}
        options={[
          { value: "strength", label: "Вправи" },
          { value: "table", label: "Таблиця" },
          { value: "weeks", label: "Тижні" },
          { value: "body", label: "Заміри" },
        ]}
      />
      <Segments
        label="Період"
        value={span}
        onChange={setSpan}
        options={[
          { value: "4", label: "4 тижні" },
          { value: "8", label: "8" },
          { value: "12", label: "12" },
          { value: "own", label: "Свій" },
        ]}
      />
      {span === "own" && (
        <div className="grid grid-cols-2 gap-3">
          <Field label="Від">
            <input type="date" className={FIELD} value={from} onChange={(e) => e.target.value && setFrom(e.target.value)} />
          </Field>
          <Field label="До">
            <input type="date" className={FIELD} value={to} onChange={(e) => e.target.value && setTo(e.target.value)} />
          </Field>
        </div>
      )}
      {tab === "strength" && <StrengthTab period={period} />}
      {tab === "table" && <TableTab period={period} />}
      {tab === "weeks" && <WeeksTab period={period} />}
      {tab === "body" && <BodyTab period={period} />}
    </TabPage>
  );
}
