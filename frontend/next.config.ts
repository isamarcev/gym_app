import type { NextConfig } from "next";
import { version } from "./package.json";

// Backend base URL used by the Next.js server (API proxy)
const API_URL = process.env.API_URL ?? "http://localhost:8000";

/**
 * Backend paths reachable from the browser, one line per endpoint: whatever is
 * not listed here is not public. None of them ends with a slash.
 */
const ENDPOINTS = [
  "auth/telegram",
  "auth/dev",
  "logout",
  "me",
  "me/settings",
  "today",
  "exercises",
  "exercises/:id",
  "programs",
  "programs/:id",
  "programs/:id/revisions",
  "programs/:id/actions",
  "sessions",
  "sessions/:id",
  "sessions/:id/events",
  "stats/weekly",
  "stats/exercise",
  "stats/comparison",
  "measurements",
  "export",
  "imports",
  "imports/:id/apply",
  "imports/:id/revert",
];

const SECURITY_HEADERS = [
  { key: "X-Content-Type-Options", value: "nosniff" },
  { key: "Referrer-Policy", value: "no-referrer" },
  // Telegram Web opens Mini Apps in an iframe; nobody else may frame us.
  {
    key: "Content-Security-Policy",
    value: "frame-ancestors https://web.telegram.org https://*.telegram.org",
  },
];

const nextConfig: NextConfig = {
  // why overridable: `next build` and `next dev` share `.next`, so a production
  // build run while the dev server is up leaves it serving half-overwritten
  // chunks. Verification builds use `NEXT_DIST_DIR=.next-verify npm run build`.
  distDir: process.env.NEXT_DIST_DIR ?? ".next",
  reactStrictMode: true,
  poweredByHeader: false,
  // Self-contained server bundle for a production Docker image
  output: "standalone",
  env: { NEXT_PUBLIC_VERSION: version },
  async rewrites() {
    return ENDPOINTS.map((path) => ({
      source: `/api/backend/v1/${path}`,
      destination: `${API_URL}/v1/${path}`,
    }));
  },
  async headers() {
    return [{ source: "/:path*", headers: SECURITY_HEADERS }];
  },
};

export default nextConfig;
