import { StateBlock } from "@/components/ui/controls";
import type { Loaded } from "@/lib/useLoad";

/** The content once it is there; otherwise why it is not. */
export function LoadState<T>({
  load,
  children,
}: {
  load: Loaded<T>;
  children: (data: T) => React.ReactNode;
}) {
  if (load.data !== null) {
    return (
      <>
        {load.error && (
          <StateBlock title="Не вдалося оновити" text={load.error} action={{ label: "Повторити", onPress: load.reload }} />
        )}
        {children(load.data)}
      </>
    );
  }
  if (load.error) {
    return (
      <StateBlock
        title="Не вдалося завантажити"
        text={load.error}
        action={{ label: "Повторити", onPress: load.reload }}
      />
    );
  }
  return (
    <div aria-busy="true" className="flex flex-col gap-3">
      <span className="sr-only">Завантаження</span>
      <div className="h-36 animate-pulse rounded-card bg-card" />
      <div className="h-24 animate-pulse rounded-card bg-card" />
    </div>
  );
}
