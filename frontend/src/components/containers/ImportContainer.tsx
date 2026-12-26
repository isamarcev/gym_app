"use client";

import { useMemo, useState } from "react";
import { SubPage } from "@/components/chrome/Page";
import { ExercisePicker } from "@/components/exercise/ExercisePicker";
import { Button, Card, Field, FIELD, Notice, StateBlock, Toggle } from "@/components/ui/controls";
import { LoadState } from "@/components/ui/LoadState";
import { cn } from "@/lib/cn";
import { applyImport, listImports, revertImport, stageImport } from "@/lib/diary";
import { plural, seconds } from "@/lib/format";
import type { ImportBatch, ImportRow } from "@/lib/types";
import { useAction } from "@/lib/useAction";
import { useExercises } from "@/lib/useExercises";
import { useLoad } from "@/lib/useLoad";

const REASON: Record<string, string> = {
  excluded: "вимкнено вами",
  already_imported: "вже є в історії",
  unparsed: "не вдалося прочитати",
  inherited_load: "вагу не підтверджено",
  unknown_exercise: "вправу не обрано",
  future_date: "дата в майбутньому",
  mode_mismatch: "запис не підходить до способу обліку вправи",
};
const SKIPPED: Record<string, string> = {
  no_dates: "аркуш без дат",
  no_header: "немає заголовків",
  no_date: "немає дати",
  incomplete: "немає повторів або часу",
  unparsed: "не вдалося прочитати",
};
const STATUS: Record<ImportBatch["status"], string> = {
  preview: "не застосовано",
  applied: "в історії",
  reverted: "скасовано",
};
const MAX_BYTES = 5 * 1024 * 1024;

function toBase64(file: File): Promise<string> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(String(reader.result).split(",")[1] ?? "");
    reader.onerror = () => reject(reader.error);
    reader.readAsDataURL(file);
  });
}

export function ImportContainer() {
  const past = useLoad("imports", listImports);
  const [batch, setBatch] = useState<ImportBatch | null>(null);
  const { busy, error, setError, run } = useAction();

  return (
    <SubPage title="Імпорт історії" parent="/settings">
      {error && <Notice tone="danger">{error}</Notice>}
      {batch ? (
        <Preview
          key={batch.id + batch.status}
          batch={batch}
          busy={busy}
          onApply={(body) =>
            void run(async () => {
              setBatch(await applyImport(batch.id, body));
              past.reload();
            })
          }
          onReset={() => setBatch(null)}
        />
      ) : (
        <>
          <Card className="flex flex-col gap-3">
            <p className="text-copy">
              Підходять два вигляди таблиці: журнал, де один рядок — один підхід, або вправи рядками, а
              дати стовпцями. Аркуші з заняттями та вимірюваннями читаються окремо.
            </p>
            <p className="text-note text-muted">
              У Google Таблицях: Файл → Завантажити → Microsoft Excel. Спершу покажу, що розпізнано.
              Без вашого підтвердження в історію нічого не потрапить.
            </p>
            <label className="flex min-h-14 cursor-pointer items-center justify-center rounded-btn bg-primary px-4 text-[18px] font-semibold text-on-primary focus-within:outline-2">
              {busy ? "Читаю файл…" : "Обрати файл"}
              <input
                type="file"
                accept=".xlsx,.csv"
                disabled={busy}
                className="sr-only"
                onChange={(e) => {
                  const file = e.target.files?.[0];
                  e.target.value = "";
                  if (!file) return;
                  if (file.size > MAX_BYTES) return setError("Файл більший за 5 МБ");
                  void run(async () => setBatch(await stageImport(file.name, await toBase64(file))));
                }}
              />
            </label>
          </Card>
          <LoadState load={past}>
            {(files) =>
              files.length ? (
                <section>
                  <h2 className="pb-2 text-copy font-bold">Попередні файли</h2>
                  <ul className="overflow-hidden rounded-card bg-card">
                    {files.map((f) => (
                      <li
                        key={f.id}
                        className="flex min-h-14 items-center justify-between gap-3 border-b border-line px-4 py-2 last:border-0"
                      >
                        <span className="min-w-0">
                          <span className="block truncate text-copy font-semibold">{f.filename}</span>
                          <span className="block text-note text-muted">
                            {STATUS[f.status]}
                            {f.result ? `, тренувань: ${f.result.sessions}` : ""}
                          </span>
                        </span>
                        {f.status === "applied" && (
                          <Button
                            tone="danger"
                            disabled={busy}
                            onPress={() =>
                              void run(async () => {
                                await revertImport(f.id);
                                past.reload();
                              })
                            }
                          >
                            Скасувати
                          </Button>
                        )}
                      </li>
                    ))}
                  </ul>
                  <p className="pt-2 text-note text-muted">
                    Скасування прибирає тренування з файлу. Заміри лишаються.
                  </p>
                </section>
              ) : null
            }
          </LoadState>
        </>
      )}
    </SubPage>
  );
}

function rowText(row: ImportRow): string {
  return row.sets
    .map((s) =>
      s.seconds
        ? seconds(s.seconds)
        : `${s.warmup ? "Р " : ""}${s.loadG === null ? "" : String(s.loadG / 1000).replace(".", ",")}×${s.reps}${s.inherited ? "*" : ""}`,
    )
    .join(" · ");
}

function Preview({
  batch,
  busy,
  onApply,
  onReset,
}: {
  batch: ImportBatch;
  busy: boolean;
  onApply: (body: Parameters<typeof applyImport>[1]) => void;
  onReset: () => void;
}) {
  const exercises = useExercises();
  const [mapping, setMapping] = useState<Record<string, string | null>>(() =>
    Object.fromEntries(batch.exercises.map((e) => [e.name, e.variantId])),
  );
  const [year, setYear] = useState("");
  const [inherited, setInherited] = useState(false);
  const [excluded, setExcluded] = useState<Set<string>>(new Set());
  const [picking, setPicking] = useState<string | null>(null);

  const needsYear =
    batch.rows.some((r) => r.year === null) || batch.measurements.some((m) => m.year === null);
  const hasInherited = batch.rows.some((r) => r.issues.includes("inherited_load"));
  const byDate = useMemo(() => {
    const groups = new Map<string, ImportRow[]>();
    for (const row of batch.rows) {
      const name = batch.sessions.find((s) => s.key === row.sessionKey)?.name;
      const title = name ? `${row.dateRaw}, ${name}` : row.dateRaw;
      groups.set(title, [...(groups.get(title) ?? []), row]);
    }
    return [...groups];
  }, [batch.rows, batch.sessions]);

  function verdict(row: ImportRow): string | null {
    if (row.alreadyImported) return REASON.already_imported;
    if (row.issues.includes("unparsed")) return REASON.unparsed;
    if (row.issues.includes("inherited_load") && !inherited) return REASON.inherited_load;
    if (!mapping[row.exerciseName]) return REASON.unknown_exercise;
    return null;
  }

  if (batch.status !== "preview" && batch.result) {
    return (
      <>
        <StateBlock
          title="Готово"
          text={`Додано: ${plural(batch.result.sessions, "тренування", "тренування", "тренувань")}, ${plural(batch.result.measurements, "замір", "заміри", "замірів")}.`}
          action={{ label: "До файлів", onPress: onReset }}
        />
        {batch.result.leftOut.length > 0 && (
          <Card>
            <h2 className="pb-1 text-copy font-bold">Не потрапило в історію</h2>
            <ul className="text-note">
              {batch.result.leftOut.map((l) => (
                <li key={l.cell} className="border-t border-line py-2">
                  <b>{l.cell}</b>: {l.raw}
                  <span className="block text-muted">{REASON[l.reason] ?? l.reason}</span>
                </li>
              ))}
            </ul>
          </Card>
        )}
      </>
    );
  }

  const ready = batch.rows.filter((r) => !excluded.has(r.fingerprint) && !verdict(r)).length;
  const validYear = /^20\d\d$/.test(year);
  return (
    <>
      <p className="text-copy text-muted">
        {batch.filename}: знайдено записів {batch.rows.length}, замірів {batch.measurements.length}.
      </p>
      {batch.skipped.length > 0 && (
        <Card>
          <h2 className="pb-1 text-copy font-bold">Не вистачає даних</h2>
          <p className="pb-2 text-note text-muted">
            Ці рядки не потраплять в історію. Доповніть таблицю або пропустіть їх.
          </p>
          <ul className="text-note">
            {batch.skipped.map((s) => (
              <li key={`${s.sheet}${s.cell}`} className="border-t border-line py-2">
                <b>{s.raw ?? s.sheet}</b>
                <span className="block text-muted">
                  {SKIPPED[s.reason] ?? s.reason}
                  {s.cell ? `, ${s.sheet}, ${s.cell}` : ""}
                </span>
              </li>
            ))}
          </ul>
        </Card>
      )}
      {(needsYear || hasInherited) && (
        <Card className="flex flex-col gap-3">
          {needsYear && (
            <Field label="Рік для дат без року">
              <input
                className={FIELD}
                inputMode="numeric"
                maxLength={4}
                placeholder={String(new Date().getFullYear())}
                value={year}
                onChange={(e) => setYear(e.target.value)}
              />
            </Field>
          )}
          {hasInherited && (
            <Toggle checked={inherited} onChange={setInherited}>
              Повтори без ваги (позначені *) зроблено з попередньою вагою
            </Toggle>
          )}
        </Card>
      )}
      {batch.exercises.length > 0 && (
        <section>
          <h2 className="pb-2 text-copy font-bold">Вправи</h2>
          <ul className="overflow-hidden rounded-card bg-card">
            {batch.exercises.map(({ name }) => {
              const matched = mapping[name] ? exercises.byId.get(mapping[name]!) : undefined;
              return (
                <li key={name} className="border-b border-line last:border-0">
                  <button
                    type="button"
                    onClick={() => setPicking(name)}
                    className="flex min-h-14 w-full flex-col justify-center px-4 py-2 text-left active:bg-surface"
                  >
                    <span className="text-copy font-semibold">{name}</span>
                    <span className={cn("text-note", matched ? "text-muted" : "text-danger")}>
                      {matched ? `→ ${matched.name}` : "Оберіть вправу"}
                    </span>
                  </button>
                </li>
              );
            })}
          </ul>
        </section>
      )}
      {byDate.map(([date, rows]) => (
        <Card key={date}>
          <h2 className="pb-1 text-copy font-bold">{date}</h2>
          {rows.map((row) => {
            const problem = verdict(row);
            const on = !problem && !excluded.has(row.fingerprint);
            return (
              <button
                key={row.fingerprint}
                type="button"
                role="checkbox"
                aria-checked={on}
                disabled={Boolean(problem)}
                onClick={() => {
                  const next = new Set(excluded);
                  if (!next.delete(row.fingerprint)) next.add(row.fingerprint);
                  setExcluded(next);
                }}
                className="flex min-h-12 w-full items-center gap-3 border-t border-line py-2 text-left"
              >
                <span
                  className={cn(
                    "flex h-6 w-6 flex-none items-center justify-center rounded-md border-2 font-bold",
                    on ? "border-done bg-done text-canvas" : "border-muted/50",
                  )}
                >
                  {on && "✓"}
                </span>
                <span className="min-w-0 flex-1 text-note">
                  <span className="block font-semibold">{row.exerciseName}</span>
                  <span className="block text-muted">
                    {row.cell}: {row.raw}
                  </span>
                  {problem && <span className="block text-danger">{problem}</span>}
                </span>
                <span className="max-w-[45%] text-right font-heading text-copy font-bold">{rowText(row)}</span>
              </button>
            );
          })}
        </Card>
      ))}
      <Button
        tone="primary"
        size="lg"
        disabled={busy || (needsYear && !validYear) || (!ready && !batch.measurements.length)}
        onPress={() =>
          onApply({
            year: validYear ? Number(year) : null,
            mapping: Object.entries(mapping).map(([name, variantId]) => ({ name, variantId })),
            acceptInherited: inherited,
            excluded: [...excluded],
          })
        }
      >
        {needsYear && !validYear ? "Вкажіть рік" : `Додати в історію: ${ready}`}
      </Button>
      <Button size="lg" onPress={onReset}>
        Інший файл
      </Button>
      {picking && (
        <ExercisePicker
          title={`«${picking}» — це`}
          exercises={exercises.list}
          onCreated={exercises.put}
          onClose={() => setPicking(null)}
          onPick={(exercise) => {
            setMapping({ ...mapping, [picking]: exercise.id });
            setPicking(null);
          }}
        />
      )}
    </>
  );
}
