import { BuilderContainer } from "@/components/containers/BuilderContainer";

export default async function ProgramPage({ params }: { params: Promise<{ id: string }> }) {
  return <BuilderContainer id={(await params).id} />;
}
