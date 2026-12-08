import { Suspense } from "react";

import { Browse } from "@/features/catalog";

export const metadata = { title: "Shop clothing" };

export default function ProductsPage() {
  return <Suspense fallback={<p className="shell retail-catalog" role="status">Loading products…</p>}><Browse /></Suspense>;
}
