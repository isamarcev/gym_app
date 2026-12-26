"use client";

import Link from "next/link";
import { useState } from "react";
import { useMe } from "@/components/containers/AppGate";
import { SubPage } from "@/components/chrome/Page";
import { Button, Card, Field, FIELD, Notice, Toggle } from "@/components/ui/controls";
import { Icon } from "@/components/ui/icons";
import { Sheet } from "@/components/ui/Sheet";
import { apiBlob } from "@/lib/api";
import { logout, saveSettings } from "@/lib/diary";
import { saveFile } from "@/lib/saveFile";
import { clearAll, pendingCount } from "@/lib/sync/store";
import { useAction } from "@/lib/useAction";

const RESTS = [0, 30, 45, 60, 90, 120, 150, 180, 240, 300];

export function SettingsContainer() {
  const { me, setMe } = useMe();
  const { busy, error, run } = useAction();
  const [leaving, setLeaving] = useState<number | null>(null);

  const change = (body: { timerEnabled?: boolean; defaultRestS?: number }) =>
    void run(async () => {
      const settings = await saveSettings(body);
      setMe({ ...me, settings: { ...me.settings, ...settings } });
    });
  const download = (format: "json" | "csv") =>
    void run(async () => {
      const { blob, name } = await apiBlob(`/export?format=${format}`);
      await saveFile(blob, name);
    });

  return (
    <SubPage title="Налаштування" parent="/">
      {error && <Notice tone="danger">{error}</Notice>}
      <Card className="flex flex-col gap-3">
        <h2 className="text-copy font-bold">Таймер відпочинку</h2>
        <Toggle
          checked={me.settings.timer_enabled}
          onChange={(timerEnabled) => change({ timerEnabled })}
        >
          Запускати після підходу
        </Toggle>
        <Field label="Якщо в плані не вказано">
          <select
            className={FIELD}
            value={me.settings.default_rest_s}
            onChange={(e) => change({ defaultRestS: Number(e.target.value) })}
          >
            {RESTS.map((s) => (
              <option key={s} value={s}>
                {s ? `${s} с` : "Не запускати"}
              </option>
            ))}
          </select>
        </Field>
        <p className="text-note text-muted">
          Коли застосунок згорнуто, звуку не буде. Час рахується правильно й після повернення.
        </p>
      </Card>

      <nav className="overflow-hidden rounded-card bg-card">
        <Row href="/exercises" title="Вправи" text="Назви, крок ваги, свої вправи" />
        <Row href="/import" title="Імпорт історії" text="З файлу XLSX або CSV" />
      </nav>

      <Card className="flex flex-col gap-3">
        <h2 className="text-copy font-bold">Експорт</h2>
        <p className="text-note text-muted">
          Усе, що ви записали: вправи, програми, тренування, заміри.
        </p>
        <div className="grid grid-cols-2 gap-2">
          <Button disabled={busy} onPress={() => download("json")}>
            JSON
          </Button>
          <Button disabled={busy} onPress={() => download("csv")}>
            CSV у ZIP
          </Button>
        </div>
      </Card>

      <p className="text-note text-muted">
        Кілограми, сантиметри, часовий пояс {me.timezone}. Версія {process.env.NEXT_PUBLIC_VERSION}.
      </p>
      <Button
        tone="danger"
        onPress={() => void pendingCount().then(setLeaving)}
      >
        Вийти
      </Button>
      {leaving !== null && (
        <Sheet
          title="Вийти зі щоденника?"
          onClose={() => setLeaving(null)}
          footer={
            <Button
              tone="danger"
              size="lg"
              disabled={busy}
              onPress={() =>
                void run(async () => {
                  await logout();
                  await clearAll().catch(() => undefined);
                  window.location.assign("/");
                })
              }
            >
              {leaving ? "Вийти й втратити записи" : "Вийти"}
            </Button>
          }
        >
          <p className="text-copy text-muted">
            {leaving
              ? `Ще не надіслано дій: ${leaving}. Якщо вийти зараз, вони зникнуть. Відкрийте тренування і зачекайте на зв’язок.`
              : "Щоб увійти знову, закрийте застосунок і відкрийте його через бота."}
          </p>
        </Sheet>
      )}
    </SubPage>
  );
}

function Row({ href, title, text }: { href: string; title: string; text: string }) {
  return (
    <Link
      href={href}
      className="flex min-h-16 items-center justify-between gap-3 border-b border-line px-4 py-2 last:border-0 active:bg-surface"
    >
      <span>
        <span className="block text-copy font-semibold">{title}</span>
        <span className="block text-note text-muted">{text}</span>
      </span>
      <Icon name="next" size={18} />
    </Link>
  );
}
