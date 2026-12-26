"use client";

import Link from "next/link";
import { useState } from "react";
import { Button, Card, Field, FIELD, StateBlock } from "@/components/ui/controls";
import { LoadState } from "@/components/ui/LoadState";
import { comparison, type Period } from "@/lib/diary";
import { minutes, planText, resultsText, seconds, shortDate } from "@/lib/format";
import type { Comparison, ComparisonCell } from "@/lib/types";
import { useLoad } from "@/lib/useLoad";

const PHONE_COLUMNS = 2;

/** The old spreadsheet: exercises against dates, with the plan of each date. */
export function TableTab({ period }: { period: Period }) {
  const [day, setDay] = useState("");
  const load = useLoad(`${period.from}${period.to}`, () => comparison(period));
  return (
    <LoadState load={load}>
      {(data) => {
        if (!data.columns.length) {
          return (
            <StateBlock
              title="За цей період тренувань немає"
              text="Тут вправи стоять рядками, а дати — стовпцями, як у вашій таблиці."
            />
          );
        }
        const names = [...new Set(data.columns.map((c) => c.name))];
        const columns = data.columns.filter((c) => !day || c.name === day);
        return (
          <>
            {names.length > 1 && (
              <Field label="День програми">
                <select className={FIELD} value={day} onChange={(e) => setDay(e.target.value)}>
                  <option value="">Усі дні</option>
                  {names.map((name) => (
                    <option key={name}>{name}</option>
                  ))}
                </select>
              </Field>
            )}
            <PhoneTable data={data} columns={columns} />
            <WideTable data={data} columns={columns} />
          </>
        );
      }}
    </LoadState>
  );
}

type Column = Comparison["columns"][number];

const rowsOf = (data: Comparison, columns: Column[]) =>
  data.rows.filter((r) => columns.some((c) => r.cells[c.sessionId]));

function changed(row: Comparison["rows"][number], columns: Column[], index: number): boolean {
  const own = row.cells[columns[index].sessionId];
  const before = columns.slice(0, index).findLast((c) => row.cells[c.sessionId]?.plan.length);
  if (!own?.plan.length || !before) return false;
  return planText(own.plan) !== planText(row.cells[before.sessionId].plan);
}

/** Two dates at a time, one under another: nothing scrolls sideways. */
function PhoneTable({ data, columns }: { data: Comparison; columns: Column[] }) {
  const [shift, setShift] = useState(0);
  const last = Math.max(0, columns.length - PHONE_COLUMNS);
  const start = Math.max(0, last - shift);
  const shown = columns.slice(start, start + PHONE_COLUMNS);
  return (
    <div className="flex flex-col gap-3 md:hidden">
      {columns.length > PHONE_COLUMNS && (
        <div className="flex items-center justify-between gap-2">
          <Button icon="back" disabled={start === 0} onPress={() => setShift(shift + 1)}>
            Раніше
          </Button>
          <Button disabled={shift === 0} onPress={() => setShift(Math.max(0, shift - 1))}>
            Пізніше
          </Button>
        </div>
      )}
      {rowsOf(data, shown).map((row) => (
        <Card key={row.variantId}>
          <h3 className="pb-1 text-copy leading-tight font-bold">{row.name}</h3>
          {shown.map((column, i) => (
            <div key={column.sessionId} className="border-t border-line py-2">
              <Link href={`/history/${column.sessionId}`} className="text-note font-semibold underline">
                {shortDate(column.date)}
              </Link>
              <Cell cell={row.cells[column.sessionId]} changed={changed(row, columns, start + i)} />
            </div>
          ))}
        </Card>
      ))}
    </div>
  );
}

function WideTable({ data, columns }: { data: Comparison; columns: Column[] }) {
  return (
    <div className="hidden overflow-x-auto rounded-card bg-card md:block">
      <table className="text-note">
        <thead>
          <tr className="text-left">
            <th className="sticky left-0 z-10 min-w-52 bg-card px-4 py-3">Вправа</th>
            {columns.map((c) => (
              <th key={c.sessionId} className="min-w-44 px-3 py-3 align-top">
                <Link href={`/history/${c.sessionId}`} className="underline">
                  {shortDate(c.date)}, {c.name}
                </Link>
                {c.plannedSets > 0 && (
                  <span className="block text-mini font-normal text-muted">
                    план {c.plannedDone} з {c.plannedSets}
                  </span>
                )}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rowsOf(data, columns).map((row) => (
            <tr key={row.variantId} className="border-t border-line align-top">
              <th className="sticky left-0 z-10 bg-card px-4 py-3 text-left">{row.name}</th>
              {columns.map((c, i) => (
                <td key={c.sessionId} className="px-3 py-3">
                  <Cell cell={row.cells[c.sessionId]} changed={changed(row, columns, i)} />
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function Cell({ cell, changed: isNew }: { cell?: ComparisonCell; changed: boolean }) {
  if (!cell) return <span className="block text-muted">—</span>;
  const meta = [
    cell.restS && `відпочинок ${seconds(cell.restS)}`,
    cell.plannedTimeS && `час ${minutes(cell.plannedTimeS)}`,
  ].filter(Boolean);
  return (
    <>
      <span className="block font-heading text-[18px] font-bold">{resultsText(cell.sets)}</span>
      {cell.plan.length > 0 && (
        <span className="block text-mini text-muted">
          план {planText(cell.plan)}
          {isNew && <b className="text-ink"> (змінено)</b>}
          {meta.length ? ` · ${meta.join(" · ")}` : ""}
        </span>
      )}
    </>
  );
}
