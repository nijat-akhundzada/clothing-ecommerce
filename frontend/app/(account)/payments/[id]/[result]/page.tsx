import { notFound } from "next/navigation";

import { PaymentPage } from "@/features/payment";

export const metadata = { title: "Payment" };

export default async function PaymentReturn({ params }: { params: Promise<{ id: string; result: string }> }) {
  const { id, result } = await params;
  if (!/^\d+$/.test(id) || !["success", "cancel", "failure", "pending"].includes(result)) notFound();
  return <PaymentPage key={id} id={id} result={result} />;
}
