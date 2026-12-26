"use client";

import { useState } from "react";
import { Button, Field, FIELD, Notice } from "@/components/ui/controls";
import { createExercise } from "@/lib/diary";
import { errorMessage } from "@/lib/api";
import { EQUIPMENT_LABEL, GROUP_LABEL, MODE_LABEL, parseDecimal } from "@/lib/format";
import type { CountMode, Exercise, LoadMode } from "@/lib/types";

/** The equipment usually decides how the weight is counted. */
const MODE_BY_EQUIPMENT: Record<string, LoadMode> = {
  barbell: "bar_total",
  trap_bar: "bar_total",
  kettlebell: "bar_total",
  ez_bar: "plates_only",
  smith: "plates_only",
  dumbbell: "pair_each",
  machine: "machine",
  cable: "machine",
  bodyweight: "bodyweight",
  band: "bodyweight",
  cardio: "cardio",
};
const DEFAULT_STEP: Partial<Record<LoadMode, string>> = { pair_each: "2", machine: "5" };

export function ExerciseForm({
  initialName,
  onCreated,
}: {
  initialName: string;
  onCreated: (exercise: Exercise) => void;
}) {
  const [name, setName] = useState(initialName);
  const [equipment, setEquipment] = useState("machine");
  const [mode, setMode] = useState<LoadMode>("machine");
  const [count, setCount] = useState<CountMode>("simultaneous");
  const [group, setGroup] = useState("other");
  const [step, setStep] = useState("5");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function save() {
    const stepKg = parseDecimal(step);
    if (!name.trim()) return setError("Дайте вправі назву");
    if (!stepKg || Number(stepKg) <= 0) return setError("Крок ваги має бути більшим за нуль");
    setBusy(true);
    setError(null);
    try {
      onCreated(
        await createExercise({
          name: name.trim(),
          mode,
          countMode: count,
          muscleGroup: group,
          equipmentKey: equipment,
          stepKg,
        }),
      );
    } catch (cause) {
      setError(errorMessage(cause));
      setBusy(false);
    }
  }

  return (
    <div className="flex flex-col gap-3">
      <Field label="Назва">
        <input className={FIELD} value={name} onChange={(e) => setName(e.target.value)} />
      </Field>
      <div className="grid grid-cols-2 gap-3">
        <Field label="Обладнання">
          <select
            className={FIELD}
            value={equipment}
            onChange={(e) => {
              const next = MODE_BY_EQUIPMENT[e.target.value] ?? mode;
              setEquipment(e.target.value);
              setMode(next);
              setStep(DEFAULT_STEP[next] ?? "2.5");
            }}
          >
            {Object.entries(EQUIPMENT_LABEL).map(([key, label]) => (
              <option key={key} value={key}>
                {label}
              </option>
            ))}
          </select>
        </Field>
        <Field label="Група м’язів">
          <select className={FIELD} value={group} onChange={(e) => setGroup(e.target.value)}>
            {Object.entries(GROUP_LABEL).map(([key, label]) => (
              <option key={key} value={key}>
                {label}
              </option>
            ))}
          </select>
        </Field>
      </div>
      <Field label="Що записуємо" hint="Після створення не змінюється: інший облік — інша вправа">
        <select className={FIELD} value={mode} onChange={(e) => setMode(e.target.value as LoadMode)}>
          {Object.entries(MODE_LABEL).map(([key, label]) => (
            <option key={key} value={key}>
              {label}
            </option>
          ))}
        </select>
      </Field>
      <div className="grid grid-cols-2 gap-3">
        <Field label="Повтори">
          <select
            className={FIELD}
            value={count}
            onChange={(e) => setCount(e.target.value as CountMode)}
          >
            <option value="simultaneous">Разом</option>
            <option value="per_side">На кожну сторону</option>
          </select>
        </Field>
        <Field label="Крок ваги, кг">
          <input
            className={FIELD}
            inputMode="decimal"
            value={step}
            onChange={(e) => setStep(e.target.value)}
          />
        </Field>
      </div>
      {error && <Notice tone="danger">{error}</Notice>}
      <Button tone="primary" size="lg" disabled={busy} onPress={() => void save()}>
        Створити вправу
      </Button>
    </div>
  );
}
