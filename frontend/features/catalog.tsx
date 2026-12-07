"use client";

import Link from "next/link";
import { useCallback, useState } from "react";

import { ErrorNotice, Pagination, ProductImage } from "@/components/shop";
import { ApiError, json, money, request, type Cart, type Category, type Page, type Product } from "@/lib/api";
import { loginPath, useAuth } from "@/lib/auth";
import { useResource } from "@/lib/use-resource";

const loadCategories = () => request<Category[]>("/categories/");

export function Collection() {
  const [category, setCategory] = useState("");
  const [page, setPage] = useState(1);
  const categories = useResource(loadCategories);
  const loadProducts = useCallback(() => {
    const query = new URLSearchParams({ page: String(page) });
    if (category) query.set("category", category);
    return request<Page<Product>>(`/products/?${query}`);
  }, [category, page]);
  const products = useResource(loadProducts);

  return (
    <section className="shell collection" id="collection" aria-labelledby="collection-title">
      <div className="collection-heading">
        <h2 id="collection-title">Shop the collection</h2>
        {products.data && <span className="muted">{products.data.count} {products.data.count === 1 ? "style" : "styles"}</span>}
      </div>
      <div className="filters" role="group" aria-label="Filter by category">
        {[{ slug: "", name: "All clothing" }, ...(categories.data ?? [])].map((item) => (
          <button key={item.slug} type="button" className="chip" aria-pressed={category === item.slug}
            onClick={() => { setCategory(item.slug); setPage(1); }}>{item.name}</button>
        ))}
      </div>
      <ErrorNotice error={categories.error} />
      <ErrorNotice error={products.error} />
      {products.loading && <p className="empty" role="status">Loading clothing…</p>}
      {products.data?.results.length === 0 && <p className="empty">There are no products in this collection yet.</p>}
      {products.data && (
        <>
          <div className="product-grid">
            {products.data.results.map((product) => <ProductCard key={product.id} product={product} />)}
          </div>
          <Pagination page={page} previous={products.data.previous} next={products.data.next} onChange={setPage} />
        </>
      )}
    </section>
  );
}

function ProductCard({ product }: { product: Product }) {
  const cheapest = product.variants.reduce<string | null>(
    (price, variant) => price === null || Number(variant.unit_price) < Number(price) ? variant.unit_price : price,
    null,
  );
  const pricesVary = product.variants.some((variant) => variant.unit_price !== cheapest);
  return (
    <Link className="product-card" href={`/products/${product.slug}`}>
      <ProductImage product={product} />
      <div className="card-copy">
        <h3>{product.name}</h3>
        {cheapest !== null && <span>{pricesVary && "From "}{money(cheapest)}</span>}
      </div>
      <p className="muted">{product.variants.some((variant) => variant.available) ? product.category.name : "Sold out"}</p>
    </Link>
  );
}

export function ProductDetail({ slug }: { slug: string }) {
  const load = useCallback(() => request<Product>(`/products/${encodeURIComponent(slug)}/`), [slug]);
  const { data, error, loading } = useResource(load);
  return (
    <div className="shell page-content">
      <Link className="back-link" href="/#collection">← Shop all clothing</Link>
      {loading && <p role="status">Loading product…</p>}
      <ErrorNotice error={error} />
      {data && <ProductInfo key={data.id} product={data} />}
    </div>
  );
}

function ProductInfo({ product }: { product: Product }) {
  const { user, api } = useAuth();
  const [color, setColor] = useState(product.variants.find((variant) => variant.available)?.color ?? product.variants[0]?.color ?? "");
  const [size, setSize] = useState("");
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<unknown>(null);
  const [added, setAdded] = useState(false);
  const colors = [...new Set(product.variants.map((variant) => variant.color))];
  const sizes = product.variants.filter((variant) => variant.color === color);
  const selected = sizes.find((variant) => variant.size === size);
  const shownPrice = selected?.unit_price ?? sizes[0]?.unit_price;
  const canSelect = sizes.some((variant) => variant.available);
  const hasPriceRange = !selected && sizes.some((variant) => variant.unit_price !== shownPrice);

  async function putInBag() {
    if (!selected?.available || pending) return;
    setPending(true);
    setError(null);
    setAdded(false);
    try {
      const cart = await api<Cart>("/cart/");
      const quantity = (cart.items.find((item) => item.variant_id === selected.id)?.quantity ?? 0) + 1;
      if (quantity > 99) throw new ApiError(400, "validation_error", "You can add up to 99 units per item.");
      await api<Cart>(`/cart/items/${selected.id}/`, json("PUT", { quantity }));
      setAdded(true);
    } catch (failure) {
      setError(failure);
    } finally {
      setPending(false);
    }
  }

  return (
    <div className="product-detail">
      <ProductImage product={product} priority />
      <div className="product-info">
        <p className="eyebrow">{product.category.name}</p>
        <h1>{product.name}</h1>
        {shownPrice && !hasPriceRange && <p className="detail-price">{money(shownPrice)}</p>}
        <p className="product-description">{product.description}</p>
        {colors.length > 0 && (
          <>
            <fieldset disabled={pending}>
              <legend>Color</legend>
              <div className="filters">
                {colors.map((value) => (
                  <button className="chip swatch" type="button" key={value} aria-pressed={value === color}
                    onClick={() => { setColor(value); setSize(""); setAdded(false); setError(null); }}>{value}</button>
                ))}
              </div>
            </fieldset>
            <fieldset disabled={pending}>
              <legend>Size</legend>
              <div className="filters">
                {sizes.map((variant) => (
                  <button type="button" className="chip" key={variant.id} aria-pressed={variant.size === size}
                    title={`${money(variant.unit_price)}${variant.available ? "" : " · Sold out"}`}
                    aria-label={`${variant.size}${variant.available ? "" : " · Sold out"}`}
                    onClick={() => { setSize(variant.size); setAdded(false); setError(null); }}>{variant.size}</button>
                ))}
              </div>
            </fieldset>
          </>
        )}
        <p className="muted" role="status">
          {selected ? (selected.available ? "In stock" : "Sold out") : (canSelect ? "Select a size" : "Sold out")}
        </p>
        {user ? (
          <button className="button" type="button" disabled={!selected?.available || pending} onClick={putInBag}>
            {pending ? "Adding…" : "Add to bag"}
          </button>
        ) : canSelect && (
          <Link className="button" href={loginPath(`/products/${product.slug}`)}>Sign in to shop</Link>
        )}
        <ErrorNotice error={error} />
        {added && <p role="status">Added to your bag. <Link className="text-link" href="/cart">View bag</Link></p>}
      </div>
    </div>
  );
}
