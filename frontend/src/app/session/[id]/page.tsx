import { SessionContainer } from "@/components/containers/SessionContainer";

export default async function SessionPage({ params }: { params: Promise<{ id: string }> }) {
  return <SessionContainer id={(await params).id} />;
}
