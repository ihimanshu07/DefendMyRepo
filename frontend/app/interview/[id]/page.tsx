import { InterviewClient } from "@/components/InterviewClient";

export default async function InterviewPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = await params;
  return <InterviewClient id={id} />;
}
