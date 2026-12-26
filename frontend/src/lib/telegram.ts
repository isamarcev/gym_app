/**
 * Thin wrapper over `window.Telegram.WebApp` (loaded in app/layout.tsx).
 *
 * Outside Telegram every call degrades to a no-op, so the app can be developed
 * in a plain browser with the backend's dev login.
 */

interface BackButton {
  show: () => void;
  hide: () => void;
  onClick: (handler: () => void) => void;
  offClick: (handler: () => void) => void;
}

interface TelegramWebApp {
  initData: string;
  colorScheme: "light" | "dark";
  ready: () => void;
  expand: () => void;
  isVersionAtLeast: (version: string) => boolean;
  onEvent: (name: string, handler: () => void) => void;
  setHeaderColor?: (color: string) => void;
  setBackgroundColor?: (color: string) => void;
  enableClosingConfirmation?: () => void;
  disableClosingConfirmation?: () => void;
  disableVerticalSwipes?: () => void;
  BackButton?: BackButton;
  HapticFeedback?: {
    selectionChanged: () => void;
    notificationOccurred: (type: "error" | "success" | "warning") => void;
  };
}

declare global {
  interface Window {
    Telegram?: { WebApp?: TelegramWebApp };
  }
}

function webApp(): TelegramWebApp | undefined {
  return typeof window === "undefined" ? undefined : window.Telegram?.WebApp;
}

/** Signed init data; empty outside Telegram. Never use `initDataUnsafe`. */
export function initData(): string {
  return webApp()?.initData ?? "";
}

function applyTheme(): void {
  const app = webApp();
  const dark = initData()
    ? app?.colorScheme === "dark"
    : window.matchMedia("(prefers-color-scheme: dark)").matches;
  document.documentElement.dataset.theme = dark ? "dark" : "light";
  if (app?.isVersionAtLeast?.("6.9")) {
    const canvas = getComputedStyle(document.documentElement).getPropertyValue("--c-canvas").trim();
    app.setHeaderColor?.(canvas);
    app.setBackgroundColor?.(canvas);
  }
}

/** Tell Telegram the shell is ready, take the full height, follow the theme. */
export function startTelegram(): void {
  const app = webApp();
  app?.ready();
  app?.expand();
  // why: a downward swipe on the set list would otherwise close the app.
  if (app?.isVersionAtLeast?.("7.7")) app.disableVerticalSwipes?.();
  applyTheme();
  app?.onEvent?.("themeChanged", applyTheme);
  window.matchMedia("(prefers-color-scheme: dark)").addEventListener("change", applyTheme);
}

/** Ask before closing while something is not on the server yet. */
export function guardClosing(active: boolean): void {
  const app = webApp();
  if (!app?.isVersionAtLeast?.("6.2")) return;
  if (active) app.enableClosingConfirmation?.();
  else app.disableClosingConfirmation?.();
}

/** Show the system back button; returns the cleanup. */
export function showBackButton(handler: () => void): () => void {
  const app = webApp();
  const button = app?.isVersionAtLeast?.("6.1") ? app.BackButton : undefined;
  if (!button) return () => undefined;
  button.onClick(handler);
  button.show();
  return () => {
    button.offClick(handler);
    button.hide();
  };
}

export function hasBackButton(): boolean {
  return Boolean(initData() && webApp()?.isVersionAtLeast?.("6.1"));
}

export function haptic(kind: "tap" | "success" | "error"): void {
  const feedback = webApp()?.isVersionAtLeast?.("6.1") ? webApp()?.HapticFeedback : undefined;
  if (kind === "tap") feedback?.selectionChanged();
  else feedback?.notificationOccurred(kind);
}
