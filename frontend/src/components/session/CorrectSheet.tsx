"use client";

import { useState } from "react";
import { setLabel } from "@/components/session/ItemCard";
import { Button, Field, FIELD, Notice } from "@/components/ui/controls";
import { Sheet } from "@/components/ui/Sheet";
import { isLoaded, isTimed, LOAD_UNIT, parseCount, parseDecimal } from "@/lib/format";
import type { ResultInput, SessionItem, SessionSet } from "@/lib/types";

export function CorrectSheet({
  item,
  row,
  busy,
  error,
  onSave,
  onClose,
}: {
  item: SessionItem;
  row: SessionSet;
  busy: boolean;
  error: string | null;
  onSave: (actual: ResultInput, reason: string) => void;
  onClose: () => void;
}) {
  const from = row.actual ?? row.draft;
  const timed = isTimed(item.mode);
  const [load, setLoad] = useState((from?.loadKg ?? "").replace(".", ","));
  const [amount, setAmount] = useState(String((timed ? from?.seconds : from?.reps) ?? ""));
  const [reason, setReason] = useState("");
  const [wrong, setWrong] = useState<string | null>(null);

  function save() {
    const loadKg = isLoaded(item.mode) ? parseDecimal(load) : null;
    const value = parseCount(amount);
    if (isLoaded(item.mode) && load.trim() && loadKg === null) return setWrong("Вага має бути числом");
    if (value === null) return setWrong(timed ? "Вкажіть час у секундах" : "Вкажіть повтори");
    if (!reason.trim()) return setWrong("Напишіть, чому виправляєте");
    onSave(
      {
        loadKg,
        loadUnknown: isLoaded(item.mode) && loadKg === null,
        reps: timed ? null : value,
        seconds: timed ? value : null,
        rir: row.actual?.rir ?? null,
      },
      reason.trim(),
    );
  }

  return (
    <Sheet
      title={`${item.name}, ${setLabel(item, row).toLocaleLowerCase("uk")}`}
      onClose={onClose}
      footer={
        <Button tone="primary" size="lg" disabled={busy} onPress={save}>
          Виправити
        </Button>
      }
    >
      <div className="grid grid-cols-2 gap-3">
        {isLoaded(item.mode) && (
          <Field label={LOAD_UNIT[item.mode]} hint="Порожньо — вага невідома">
            <input className={FIELD} inputMode="decimal" value={load} onChange={(e) => setLoad(e.target.value)} />
          </Field>
        )}
        <Field label={timed ? "Час, с" : "Повтори"}>
          <input className={FIELD} inputMode="numeric" value={amount} onChange={(e) => setAmount(e.target.value)} />
        </Field>
      </div>
      <Field label="Причина">
        <input
          className={FIELD}
          maxLength={500}
          placeholder="Помилився у вазі"
          value={reason}
          onChange={(e) => setReason(e.target.value)}
        />
      </Field>
      {(wrong ?? error) && <Notice tone="danger">{wrong ?? error}</Notice>}
      <p className="text-note text-muted">Старе значення лишиться в журналі виправлень.</p>
    </Sheet>
  );
}
