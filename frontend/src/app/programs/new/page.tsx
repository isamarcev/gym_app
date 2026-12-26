import { BuilderContainer } from "@/components/containers/BuilderContainer";

export default async function NewProgramPage({
  searchParams,
}: {
  searchParams: Promise<{ copy?: string }>;
}) {
  return <BuilderContainer copied={(await searchParams).copy === "1"} />;
}
