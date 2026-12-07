import { ProductDetail } from "@/features/catalog";

export default async function ProductPage({ params, searchParams }: {
  params: Promise<{ slug: string }>;
  searchParams: Promise<{ from?: string | string[] }>;
}) {
  const [{ slug }, { from }] = await Promise.all([params, searchParams]);
  const returnTo = typeof from === "string" && /^\/products(?:\?[^#]*)?$/.test(from) ? from : undefined;
  return <ProductDetail slug={slug} returnTo={returnTo} />;
}
