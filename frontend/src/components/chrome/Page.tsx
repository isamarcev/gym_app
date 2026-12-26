"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { Icon, type IconName } from "@/components/ui/icons";
import { IconButton } from "@/components/ui/controls";
import { cn } from "@/lib/cn";
import { hasBackButton, showBackButton } from "@/lib/telegram";

const TABS: { href: string; label: string; icon: IconName }[] = [
  { href: "/", label: "Сьогодні", icon: "today" },
  { href: "/programs", label: "Програми", icon: "programs" },
  { href: "/history", label: "Історія", icon: "history" },
  { href: "/progress", label: "Прогрес", icon: "progress" },
];

/** A top-level screen: heading, settings and the tab bar. */
export function TabPage({
  title,
  children,
  action,
}: {
  title: string;
  children: React.ReactNode;
  action?: React.ReactNode;
}) {
  const path = usePathname();
  return (
    <div className="mx-auto flex min-h-dvh w-full max-w-[860px] flex-col">
      <header className="pt-safe flex items-center justify-between gap-2 px-4">
        <h1 className="py-3 font-heading text-screen font-bold">{title}</h1>
        <div className="flex items-center">
          {action}
          <Link
            href="/settings"
            aria-label="Налаштування"
            className="flex h-11 w-11 items-center justify-center rounded-field active:opacity-60"
          >
            <Icon name="gear" />
          </Link>
        </div>
      </header>
      <main className="flex flex-1 flex-col gap-3 px-4 pb-28">{children}</main>
      <nav
        aria-label="Розділи"
        className="pb-safe fixed inset-x-0 bottom-0 z-10 border-t border-line bg-canvas"
      >
        <div className="mx-auto grid max-w-[560px] grid-cols-4">
          {TABS.map((tab) => {
            const active = path === tab.href;
            return (
              <Link
                key={tab.href}
                href={tab.href}
                aria-current={active ? "page" : undefined}
                className={cn(
                  "flex min-h-14 flex-col items-center justify-center gap-0.5 text-mini font-semibold",
                  active ? "text-ink" : "text-muted",
                )}
              >
                <span
                  className={cn(
                    "flex h-7 w-12 items-center justify-center rounded-full",
                    active && "bg-primary text-on-primary",
                  )}
                >
                  <Icon name={tab.icon} />
                </span>
                {tab.label}
              </Link>
            );
          })}
        </div>
      </nav>
    </div>
  );
}

/** A nested screen: Telegram's back button, or our own outside of it. */
export function SubPage({
  title,
  parent,
  children,
  action,
  onBack,
  footer,
}: {
  title: string;
  parent: string;
  children: React.ReactNode;
  action?: React.ReactNode;
  /** Return false to stay on the page. */
  onBack?: () => boolean;
  footer?: React.ReactNode;
}) {
  const router = useRouter();
  const [native, setNative] = useState(true);
  useEffect(() => {
    setNative(hasBackButton());
    return showBackButton(() => {
      if (onBack?.() !== false) router.push(parent);
    });
  }, [onBack, parent, router]);
  return (
    <div className="mx-auto flex min-h-dvh w-full max-w-[860px] flex-col">
      <header className="pt-safe sticky top-0 z-10 flex items-center gap-1 bg-canvas px-2">
        {!native && (
          <IconButton
            icon="back"
            label="Назад"
            onPress={() => {
              if (onBack?.() !== false) router.push(parent);
            }}
          />
        )}
        <h1 className="min-w-0 flex-1 truncate px-2 py-3 font-heading text-title font-bold">
          {title}
        </h1>
        {action}
      </header>
      <main className={cn("flex flex-1 flex-col gap-3 px-4 pt-1", footer ? "pb-32" : "pb-10")}>
        {children}
      </main>
      {footer && (
        <div className="pb-safe fixed inset-x-0 bottom-0 z-10 border-t border-line bg-canvas">
          <div className="mx-auto flex max-w-[860px] gap-2 px-4 py-3">{footer}</div>
        </div>
      )}
    </div>
  );
}
