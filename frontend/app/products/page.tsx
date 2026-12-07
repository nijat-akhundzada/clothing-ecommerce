import { Browse } from "@/features/catalog";

export const metadata = { title: "Shop clothing" };

export default async function ProductsPage({ searchParams }: {
  searchParams: Promise<Record<string, string | string[] | undefined>>;
}) {
  const filters = Object.fromEntries(
    Object.entries(await searchParams).filter((entry): entry is [string, string] => typeof entry[1] === "string"),
  );
  return <Browse key={JSON.stringify(filters)} initial={filters} />;
}
