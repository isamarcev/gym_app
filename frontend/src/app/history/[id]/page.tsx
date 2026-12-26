import { HistoryDetailContainer } from "@/components/containers/HistoryDetailContainer";

export default async function HistoryDetailPage({
  params,
  searchParams,
}: {
  params: Promise<{ id: string }>;
  searchParams: Promise<{ done?: string }>;
}) {
  return (
    <HistoryDetailContainer id={(await params).id} justDone={(await searchParams).done === "1"} />
  );
}
