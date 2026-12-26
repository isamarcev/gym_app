import { HomeIndicator } from "@/components/chrome/HomeIndicator";
import { StatusBar } from "@/components/chrome/StatusBar";

/**
 * The 390×844 mockup frame — gallery only, never part of a real screen.
 *
 * Height chain: `h-[844px]` here → `min-h-0 flex-1` on the slot → `h-full
 * min-h-0` inside ScreenShell. Drop `min-h-0` at any level and the inner scroll
 * areas stop scrolling.
 */
export function PhoneFrame({
  children,
  statusBar = true,
  homeIndicator = true,
}: {
  children: React.ReactNode;
  statusBar?: boolean;
  homeIndicator?: boolean;
}) {
  return (
    <div className="flex h-[844px] w-[390px] flex-none flex-col overflow-hidden rounded-[42px] border border-ink/9 bg-canvas ">
      {statusBar && <StatusBar />}
      <div className="min-h-0 flex-1">{children}</div>
      {homeIndicator && <HomeIndicator />}
    </div>
  );
}
