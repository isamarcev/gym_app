"use client";

import { useState } from "react";
import { localDate, shortDate } from "@/lib/format";

export interface ChartPoint {
  date: string;
  value: number;
  text: string;
}

const W = 340;
const H = 170;
const PAD = { left: 38, right: 12, top: 14, bottom: 24 };

/** Round step so that the axis has three to five readable marks. */
function ticks(low: number, high: number): number[] {
  // A single value still needs an axis around it.
  if (low === high) return [low - 1, low, low + 1].map((v) => Number(Math.max(0, v).toFixed(6)));
  const span = high - low;
  const raw = span / 3;
  const power = 10 ** Math.floor(Math.log10(raw));
  const step = [1, 2, 2.5, 5, 10].map((m) => m * power).find((s) => s >= raw) ?? raw;
  const start = Math.floor(low / step) * step;
  const marks: number[] = [];
  for (let value = start; value < high + step * 0.999; value += step) marks.push(Number(value.toFixed(6)));
  return marks;
}

/**
 * One series over real calendar distances. Gaps stay gaps in time: a missing
 * workout is never drawn as zero. The same numbers follow in a table.
 */
export function LineChart({
  points,
  label,
  reversed = false,
  onSelect,
}: {
  points: ChartPoint[];
  label: string;
  /** Assistance: less is better, so the axis is flipped. */
  reversed?: boolean;
  onSelect?: (index: number) => void;
}) {
  const [active, setActive] = useState<number | null>(null);
  const values = points.map((p) => p.value);
  const marks = ticks(Math.min(...values), Math.max(...values));
  const low = marks[0];
  const high = marks[marks.length - 1];
  const times = points.map((p) => localDate(p.date).getTime());
  const from = Math.min(...times);
  const span = Math.max(...times) - from;
  const x = (i: number) =>
    span ? PAD.left + ((times[i] - from) / span) * (W - PAD.left - PAD.right) : (PAD.left + W - PAD.right) / 2;
  const y = (value: number) => {
    const share = (value - low) / (high - low);
    return PAD.top + (reversed ? share : 1 - share) * (H - PAD.top - PAD.bottom);
  };
  const shown = active ?? points.length - 1;
  const current = points[shown];

  return (
    <figure>
      <figcaption className="flex items-baseline justify-between pb-1">
        <span className="text-note text-muted">{label}</span>
        <span className="text-note">
          {shortDate(current.date)}: <b className="font-heading text-[18px]">{current.text}</b>
        </span>
      </figcaption>
      <svg viewBox={`0 0 ${W} ${H}`} className="w-full" role="img" aria-label={`${label}, графік. Дані в таблиці нижче`}>
        {marks.map((mark) => (
          <g key={mark}>
            <line x1={PAD.left} x2={W - PAD.right} y1={y(mark)} y2={y(mark)} stroke="var(--c-line)" />
            <text x={PAD.left - 6} y={y(mark) + 4} textAnchor="end" fontSize="12" fill="var(--c-muted)">
              {String(mark).replace(".", ",")}
            </text>
          </g>
        ))}
        <polyline
          points={points.map((p, i) => `${x(i)},${y(p.value)}`).join(" ")}
          fill="none"
          stroke="var(--c-ink)"
          strokeWidth="2.5"
          strokeLinejoin="round"
        />
        {points.map((p, i) => (
          <circle
            key={i}
            cx={x(i)}
            cy={y(p.value)}
            r={i === shown ? 6 : 4}
            fill={i === shown ? "var(--c-primary)" : "var(--c-card)"}
            stroke="var(--c-ink)"
            strokeWidth="2"
          />
        ))}
        <text x={x(0)} y={H - 6} textAnchor={span ? "start" : "middle"} fontSize="12" fill="var(--c-muted)">
          {shortDate(points[0].date)}
        </text>
        {span > 0 && (
          <text x={W - PAD.right} y={H - 6} textAnchor="end" fontSize="12" fill="var(--c-muted)">
            {shortDate(points[points.length - 1].date)}
          </text>
        )}
        {points.map((_, i) => {
          const left = i ? (x(i - 1) + x(i)) / 2 : 0;
          const right = i < points.length - 1 ? (x(i) + x(i + 1)) / 2 : W;
          return (
            <rect
              key={i}
              x={left}
              y={0}
              width={right - left}
              height={H}
              fill="transparent"
              onPointerEnter={() => setActive(i)}
              onClick={() => {
                setActive(i);
                onSelect?.(i);
              }}
            />
          );
        })}
      </svg>
    </figure>
  );
}
