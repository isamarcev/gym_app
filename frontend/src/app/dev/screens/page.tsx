import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { ScreenGallery } from "@/components/dev/ScreenGallery";

export const metadata: Metadata = { title: "Підхід · screens" };

export default function ScreensPage() {
  if (process.env.NODE_ENV === "production") notFound();
  return <ScreenGallery />;
}
