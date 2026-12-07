import { notFound } from "next/navigation";

import { PaymentReturn } from "@/features/payment";

export const metadata = { title: "Payment", referrer: "no-referrer" as const };

export default async function PaymentReturnRoute({ params }: { params: Promise<{ id: string; result: string }> }) {
  const { id, result } = await params;
  if (!/^\d+$/.test(id) || !["success", "cancel", "failure", "pending"].includes(result)) notFound();
  return <PaymentReturn key={`${id}/${result}`} id={id} result={result} />;
}
