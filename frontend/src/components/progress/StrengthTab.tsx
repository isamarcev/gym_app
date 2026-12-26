"use client";

import Link from "next/link";
import { useMemo, useState } from "react";
import { ExercisePicker } from "@/components/exercise/ExercisePicker";
import { LineChart } from "@/components/progress/LineChart";
import { Button, Card, Field, FIELD, StateBlock } from "@/components/ui/controls";
import { LoadState } from "@/components/ui/LoadState";
import { comparison, exerciseStats, type Period } from "@/lib/diary";
import { isLoaded, isTimed, kg, MODE_LABEL, resultsText, seconds, shortDate } from "@/lib/format";
import type { ExerciseStats } from "@/lib/types";
import { useExercises } from "@/lib/useExercises";
import { useLoad } from "@/lib/useLoad";

export function StrengthTab({ period }: { period: Period }) {
  const exercises = useExercises();
  const [chosen, setChosen] = useState<string | null>(null);
  const [minReps, setMinReps] = useState("1");
  const [picking, setPicking] = useState(false);
  const periodKey = `${period.from}${period.to}`;
  // The exercises trained in this period come first, as they have data.
  const trained = useLoad(periodKey, () => comparison(period));
  const recent = useMemo(() => trained.data?.rows ?? [], [trained.data]);
  const variantId = chosen ?? recent[0]?.variantId ?? null;
  const stats = useLoad<ExerciseStats | false>(
    `${periodKey}${variantId}${minReps}`,
    async () => (variantId ? exerciseStats(period, variantId, Number(minReps)) : false),
  );
  const name = variantId ? exercises.byId.get(variantId)?.name : undefined;

  return (
    <>
      <div className="grid grid-cols-[1fr_128px] items-end gap-2">
        <Field label="Вправа">
          <button
            type="button"
            onClick={() => setPicking(true)}
            className={`${FIELD} truncate text-left font-semibold`}
          >
            {name ?? "Обрати"}
          </button>
        </Field>
        <Field label="Підходи від">
          <select className={FIELD} value={minReps} onChange={(e) => setMinReps(e.target.value)}>
            {[1, 3, 5, 8, 10, 12].map((n) => (
              <option key={n} value={n}>
                {n} повт.
              </option>
            ))}
          </select>
        </Field>
      </div>
      <LoadState load={stats}>
        {(data) =>
          !data || !data.points.length ? (
            <StateBlock
              title="За цей період даних немає"
              text="Завершіть тренування з цією вправою або оберіть довший період."
            />
          ) : (
            <Stats data={data} minReps={Number(minReps)} />
          )
        }
      </LoadState>
      {picking && (
        <ExercisePicker
          title="Вправа для графіка"
          exercises={exercises.list}
          suggested={recent.map((r) => r.variantId)}
          onCreated={exercises.put}
          onClose={() => setPicking(false)}
          onPick={(exercise) => {
            setChosen(exercise.id);
            setPicking(false);
          }}
        />
      )}
    </>
  );
}

function Stats({ data, minReps }: { data: ExerciseStats; minReps: number }) {
  const [volume, setVolume] = useState(false);
  const { exercise, points } = data;
  const { mode } = exercise;
  const timed = isTimed(mode);
  const main = points.flatMap((p) => {
    const raw = isLoaded(mode)
      ? p.bestLoadKg && { value: Number(p.bestLoadKg), text: `${kg(p.bestLoadKg)} кг` }
      : timed
        ? p.totalSeconds && { value: p.totalSeconds / 60, text: seconds(p.totalSeconds) }
        : p.bestReps && { value: p.bestReps, text: `${p.bestReps} повт.` };
    return raw ? [{ date: p.date, ...raw }] : [];
  });
  const volumes = points.flatMap((p) =>
    p.volumeKg
      ? [{ date: p.date, value: Number(p.volumeKg), text: `${Number(p.volumeKg).toLocaleString("uk")} кг` }]
      : [],
  );
  const label = isLoaded(mode)
    ? mode === "assistance"
      ? "Найменша допомога, кг. Вище — сильніше"
      : `Найбільша вага${minReps > 1 ? ` від ${minReps} повт.` : ""}, кг`
    : timed
      ? "Час за тренування, хв"
      : "Найбільше повторів за підхід";
  const showVolume = volume && volumes.length > 0;
  return (
    <>
      <Card className="flex flex-col gap-2">
        <p className="text-note text-muted">{MODE_LABEL[mode]}</p>
        {showVolume ? (
          <LineChart key="volume" points={volumes} label="Обʼєм: кг × повтори" />
        ) : main.length ? (
          <LineChart key="main" points={main} label={label} reversed={mode === "assistance"} />
        ) : (
          <p className="text-copy text-muted">
            Немає підходів від {minReps} повторів. Зменште поріг.
          </p>
        )}
        {volumes.length > 0 && (
          <Button onPress={() => setVolume(!volume)}>{volume ? "Показати вагу" : "Показати обʼєм"}</Button>
        )}
      </Card>
      <Card flush className="overflow-x-auto">
        <table className="w-full text-note">
          <thead>
            <tr className="text-left text-muted">
              <th className="px-4 py-2 font-medium">Дата</th>
              <th className="py-2 pr-3 font-medium">Підходи</th>
              {volumes.length > 0 && <th className="py-2 pr-4 text-right font-medium">Обʼєм, кг</th>}
            </tr>
          </thead>
          <tbody>
            {[...points].reverse().map((p) => (
              <tr key={p.sessionId} className="border-t border-line align-top">
                <td className="px-4 py-2 whitespace-nowrap">
                  <Link href={`/history/${p.sessionId}`} className="font-semibold underline">
                    {shortDate(p.date)}
                  </Link>
                </td>
                <td className="py-2 pr-3">
                  {p.sets.map((s, i) => (
                    <span key={i} className="mr-2 inline-block font-heading text-copy font-semibold">
                      {resultsText([s])}
                      {s.rir !== null && <span className="text-mini text-muted"> запас {s.rir}</span>}
                    </span>
                  ))}
                </td>
                {volumes.length > 0 && (
                  <td className="py-2 pr-4 text-right">
                    {p.volumeKg ? Number(p.volumeKg).toLocaleString("uk") : "—"}
                    {p.volumeCounted < p.volumeTotal && (
                      <span className="block text-mini text-muted">
                        {p.volumeCounted} з {p.volumeTotal} підх.
                      </span>
                    )}
                  </td>
                )}
              </tr>
            ))}
          </tbody>
        </table>
      </Card>
    </>
  );
}
