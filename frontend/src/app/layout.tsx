import type { Metadata, Viewport } from "next";
import Script from "next/script";
import { AppGate } from "@/components/containers/AppGate";
import "./globals.css";

export const metadata: Metadata = {
  title: "Підхід",
  description: "Щоденник тренувань",
  robots: { index: false, follow: false },
};

// why no maximumScale: pinch zoom is an accessibility need; inputs are 16 px,
// so iOS does not zoom on focus by itself.
export const viewport: Viewport = {
  width: "device-width",
  initialScale: 1,
  viewportFit: "cover",
  interactiveWidget: "resizes-content",
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    // why suppress: the Telegram SDK writes its CSS variables on <html>.
    <html lang="uk" suppressHydrationWarning>
      <body className="min-h-dvh bg-canvas text-ink antialiased">
        {/* Telegram Mini App SDK: exposes window.Telegram.WebApp (lib/telegram.ts) */}
        <Script src="https://telegram.org/js/telegram-web-app.js" strategy="beforeInteractive" />
        <AppGate>{children}</AppGate>
      </body>
    </html>
  );
}
