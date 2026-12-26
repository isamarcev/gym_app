"use client";

import { useEffect, useRef } from "react";
import { IconButton } from "@/components/ui/controls";

/** Bottom sheet over the page; a native dialog handles focus and Escape. */
export function Sheet({
  title,
  onClose,
  children,
  footer,
}: {
  title: string;
  onClose: () => void;
  children: React.ReactNode;
  footer?: React.ReactNode;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const dialog = ref.current;
    if (dialog && !dialog.open) dialog.showModal();
    return () => dialog?.close();
  }, []);
  return (
    <dialog
      ref={ref}
      aria-label={title}
      onCancel={(event) => {
        event.preventDefault();
        onClose();
      }}
      onClick={(event) => {
        if (event.target === ref.current) onClose();
      }}
      className="fixed inset-x-0 top-auto bottom-0 mx-auto max-h-[88dvh] w-full max-w-[560px] rounded-t-sheet bg-canvas p-0 text-ink backdrop:bg-black/50"
    >
      <div className="flex max-h-[88dvh] flex-col">
        <header className="flex flex-none items-center justify-between gap-2 py-2 pr-2 pl-4">
          <h2 className="font-heading text-title font-bold">{title}</h2>
          <IconButton icon="close" label="Закрити" onPress={onClose} />
        </header>
        <div className="flex min-h-0 flex-1 flex-col gap-3 overflow-y-auto px-4 pb-4">
          {children}
        </div>
        {footer && (
          <footer className="flex flex-none gap-2 border-t border-line px-4 pt-3 pb-3">
            {footer}
          </footer>
        )}
        <div className="pb-safe" />
      </div>
    </dialog>
  );
}
