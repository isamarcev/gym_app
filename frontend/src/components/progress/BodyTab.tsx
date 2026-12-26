"use client";

import { useState } from "react";
import { LineChart } from "@/components/progress/LineChart";
import { Button, Card, Field, FIELD, Notice, Segments, StateBlock } from "@/components/ui/controls";
import { LoadState } from "@/components/ui/LoadState";
import { Sheet } from "@/components/ui/Sheet";
import { getMeasurements, saveMeasurements, type Period } from "@/lib/diary";
import { isoDate, kg, parseDecimal, shortDate } from "@/lib/format";
import type { Measurements } from "@/lib/types";
import { useAction } from "@/lib/useAction";
import { useLoad } from "@/lib/useLoad";

const BUILT_IN = [
  { metric: "body_mass", label: "Маса, кг" },
  { metric: "waist", label: "Талія, см" },
  { metric: "belly", label: "Живіт, см" },
  { metric: "chest", label: "Груди, см" },
  { metric: "hips", label: "Стегна, см" },
];
const CUSTOM = "custom:";
const labelOf = (metric: string) =>
  BUILT_IN.find((m) => m.metric === metric)?.label ?? `${metric.replace(CUSTOM, "")}, см`;

export function BodyTab({ period }: { period: Period }) {
  const load = useLoad(`${period.from}${period.to}`, () => getMeasurements(period));
  const [chosen, setChosen] = useState("body_mass");
  const [adding, setAdding] = useState(false);
  return (
    <>
      <Button tone="primary" size="lg" icon="plus" onPress={() => setAdding(true)}>
        Додати замір
      </Button>
      <LoadState load={load}>
        {(data) => {
          const metrics = [...new Set(data.items.map((m) => m.metric))];
          if (!metrics.length) {
            return (
              <StateBlock
                title="Замірів ще немає"
                text="Запишіть масу або обхвати. Для маси порахую середнє за 7 днів."
              />
            );
          }
          const metric = metrics.includes(chosen) ? chosen : metrics[0];
          return (
            <>
              <Segments
                label="Замір"
                value={metric}
                onChange={setChosen}
                options={metrics.map((m) => ({ value: m, label: labelOf(m) }))}
              />
              <Metric data={data} metric={metric} />
            </>
          );
        }}
      </LoadState>
      {adding && (
        <AddSheet
          known={(load.data?.items ?? []).map((m) => m.metric).filter((m) => m.startsWith(CUSTOM))}
          onClose={() => setAdding(false)}
          onSaved={() => {
            setAdding(false);
            load.reload();
          }}
        />
      )}
    </>
  );
}

function Metric({ data, metric }: { data: Measurements; metric: string }) {
  const items = data.items.filter((m) => m.metric === metric);
  const averages = metric === "body_mass" ? data.massAverage : [];
  const last = averages[averages.length - 1];
  return (
    <>
      <Card className="flex flex-col gap-2">
        {last && (
          <p className="text-copy">
            Середня за 7 днів:{" "}
            <b className="font-heading text-title">{kg(last.averageKg)} кг</b>{" "}
            <span className="text-note text-muted">за {last.days} з 7 днів</span>
          </p>
        )}
        <LineChart
          key={metric}
          label={labelOf(metric)}
          points={items.map((m) => ({ date: m.date, value: Number(m.value), text: kg(m.value) }))}
        />
      </Card>
      <Card flush>
        <table className="w-full text-note">
          <thead>
            <tr className="text-left text-muted">
              <th className="px-4 py-2 font-medium">Дата</th>
              <th className="py-2 pr-4 text-right font-medium">{labelOf(metric)}</th>
              {averages.length > 0 && <th className="py-2 pr-4 text-right font-medium">Середнє за 7 днів</th>}
            </tr>
          </thead>
          <tbody>
            {[...items].reverse().map((m) => {
              const average = averages.find((a) => a.date === m.date);
              return (
                <tr key={m.date} className="border-t border-line">
                  <td className="px-4 py-2.5">{shortDate(m.date)}</td>
                  <td className="py-2.5 pr-4 text-right font-heading text-copy font-bold">{kg(m.value)}</td>
                  {averages.length > 0 && (
                    <td className="py-2.5 pr-4 text-right">
                      {average ? `${kg(average.averageKg)} (${average.days}/7)` : "—"}
                    </td>
                  )}
                </tr>
              );
            })}
          </tbody>
        </table>
      </Card>
    </>
  );
}

function AddSheet({
  known,
  onClose,
  onSaved,
}: {
  known: string[];
  onClose: () => void;
  onSaved: () => void;
}) {
  const [date, setDate] = useState(() => isoDate(new Date()));
  const [typed, setTyped] = useState<Record<string, string>>({});
  const [customName, setCustomName] = useState("");
  const { busy, error, setError, run } = useAction();
  // Values of the chosen day are shown for correction, not typed anew.
  const stored = useLoad(date, () => getMeasurements({ from: date, to: date }));
  const saved = Object.fromEntries((stored.data?.items ?? []).map((m) => [m.metric, kg(m.value)]));
  const fields = [
    ...BUILT_IN,
    ...[...new Set(known)].map((metric) => ({ metric, label: labelOf(metric) })),
  ];

  function save() {
    const values: { metric: string; value: string | null }[] = [];
    for (const [key, text] of Object.entries(typed)) {
      const metric = key === "new" ? CUSTOM + customName.trim() : key;
      if (key === "new" && !text.trim()) continue;
      if (metric === CUSTOM) return setError("Дайте назву своєму заміру");
      const value = text.trim() ? parseDecimal(text) : null;
      if (text.trim() && !value) return setError("Заміри мають бути числами");
      values.push({ metric, value });
    }
    if (!values.length) return setError("Заповніть хоча б одне поле");
    void run(async () => {
      await saveMeasurements(date, values);
      onSaved();
    });
  }

  return (
    <Sheet
      title="Замір"
      onClose={onClose}
      footer={
        <Button tone="primary" size="lg" disabled={busy} onPress={save}>
          Зберегти
        </Button>
      }
    >
      <Field label="Дата">
        <input
          type="date"
          className={FIELD}
          value={date}
          max={isoDate(new Date())}
          onChange={(e) => {
            if (!e.target.value) return;
            setDate(e.target.value);
            setTyped({});
          }}
        />
      </Field>
      <div className="grid grid-cols-2 gap-3">
        {fields.map(({ metric, label }) => (
          <Field key={metric} label={label}>
            <input
              className={FIELD}
              inputMode="decimal"
              value={typed[metric] ?? saved[metric] ?? ""}
              onChange={(e) => setTyped({ ...typed, [metric]: e.target.value })}
            />
          </Field>
        ))}
      </div>
      <div className="grid grid-cols-2 gap-3">
        <Field label="Свій замір">
          <input
            className={FIELD}
            placeholder="Біцепс"
            maxLength={40}
            value={customName}
            onChange={(e) => setCustomName(e.target.value)}
          />
        </Field>
        <Field label="Значення, см">
          <input
            className={FIELD}
            inputMode="decimal"
            value={typed.new ?? ""}
            onChange={(e) => setTyped({ ...typed, new: e.target.value })}
          />
        </Field>
      </div>
      {error && <Notice tone="danger">{error}</Notice>}
    </Sheet>
  );
}
