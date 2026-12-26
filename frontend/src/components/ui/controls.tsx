import { cn } from "@/lib/cn";
import { Icon, type IconName } from "@/components/ui/icons";

const TONE = {
  primary: "bg-primary text-on-primary active:bg-primary-deep",
  plain: "bg-surface text-ink active:opacity-70",
  ghost: "bg-transparent text-ink active:opacity-60",
  danger: "bg-surface text-danger active:opacity-70",
} as const;

/** Text button; every size keeps a 44 px target. */
export function Button({
  children,
  onPress,
  tone = "plain",
  size = "md",
  icon,
  disabled = false,
  type = "button",
}: {
  children: React.ReactNode;
  onPress?: () => void;
  tone?: keyof typeof TONE;
  size?: "md" | "lg";
  icon?: IconName;
  disabled?: boolean;
  type?: "button" | "submit";
}) {
  return (
    <button
      type={type}
      onClick={onPress}
      disabled={disabled}
      className={cn(
        "flex items-center justify-center gap-2 rounded-btn px-4 font-semibold disabled:opacity-45",
        size === "lg" ? "min-h-14 w-full text-[18px]" : "min-h-11 text-copy",
        TONE[tone],
      )}
    >
      {icon && <Icon name={icon} size={20} />}
      {children}
    </button>
  );
}

export function IconButton({
  icon,
  label,
  onPress,
  tone = "ghost",
  disabled = false,
}: {
  icon: IconName;
  label: string;
  onPress?: () => void;
  tone?: keyof typeof TONE;
  disabled?: boolean;
}) {
  return (
    <button
      type="button"
      aria-label={label}
      title={label}
      onClick={onPress}
      disabled={disabled}
      className={cn(
        "flex h-11 w-11 flex-none items-center justify-center rounded-field disabled:opacity-30",
        TONE[tone],
      )}
    >
      <Icon name={icon} />
    </button>
  );
}

/** One choice out of a few, always visible. */
export function Segments<T extends string>({
  options,
  value,
  onChange,
  label,
}: {
  options: { value: T; label: string }[];
  value: T;
  onChange: (value: T) => void;
  label: string;
}) {
  return (
    <div role="group" aria-label={label} className="nosb flex gap-1 overflow-x-auto">
      {options.map((option) => (
        <button
          key={option.value}
          type="button"
          aria-pressed={option.value === value}
          onClick={() => onChange(option.value)}
          className={cn(
            "min-h-11 flex-none rounded-field px-3.5 text-note font-semibold whitespace-nowrap",
            option.value === value ? "bg-ink text-canvas" : "bg-surface text-ink",
          )}
        >
          {option.label}
        </button>
      ))}
    </div>
  );
}

export function Toggle({
  checked,
  onChange,
  children,
}: {
  checked: boolean;
  onChange: (value: boolean) => void;
  children: React.ReactNode;
}) {
  return (
    <button
      type="button"
      role="switch"
      aria-checked={checked}
      onClick={() => onChange(!checked)}
      className="flex min-h-11 w-full items-center justify-between gap-4 text-left text-copy text-ink"
    >
      <span>{children}</span>
      <span
        className={cn(
          "flex h-7 w-12 flex-none items-center rounded-full p-0.5 transition-colors",
          checked ? "justify-end bg-done" : "justify-start bg-surface",
        )}
      >
        <span className="h-6 w-6 rounded-full bg-card shadow" />
      </span>
    </button>
  );
}

export const FIELD =
  "min-h-11 w-full rounded-field border border-line bg-card px-3 text-copy text-ink placeholder:text-muted/70";

export function Field({
  label,
  hint,
  children,
}: {
  label: string;
  hint?: string;
  children: React.ReactNode;
}) {
  return (
    <label className="flex min-w-0 flex-col gap-1">
      <span className="text-mini font-medium text-muted">{label}</span>
      {children}
      {hint && <span className="text-mini text-muted">{hint}</span>}
    </label>
  );
}

export function Card({
  children,
  className,
  flush = false,
}: {
  children: React.ReactNode;
  className?: string;
  /** No padding: the content (a table) brings its own. */
  flush?: boolean;
}) {
  return (
    <section className={cn("rounded-card bg-card", !flush && "p-4", className)}>{children}</section>
  );
}

/** Empty, loading and broken states look the same everywhere. */
export function StateBlock({
  title,
  text,
  action,
}: {
  title: string;
  text?: string;
  action?: { label: string; onPress: () => void };
}) {
  return (
    <div className="flex flex-col items-start gap-3 rounded-card bg-card p-5">
      <p className="font-heading text-title font-bold text-ink">{title}</p>
      {text && <p className="text-copy text-muted">{text}</p>}
      {action && (
        <Button tone="primary" onPress={action.onPress}>
          {action.label}
        </Button>
      )}
    </div>
  );
}

export function Notice({
  tone = "plain",
  children,
}: {
  tone?: "plain" | "danger";
  children: React.ReactNode;
}) {
  return (
    <div
      role={tone === "danger" ? "alert" : "status"}
      className={cn(
        "rounded-field border px-3 py-2.5 text-note",
        tone === "danger" ? "border-danger text-danger" : "border-line text-ink",
      )}
    >
      {children}
    </div>
  );
}
