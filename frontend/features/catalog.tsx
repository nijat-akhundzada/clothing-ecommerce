"use client";

import Image from "next/image";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { type FormEvent, useCallback, useState } from "react";

import { Drawer } from "@/components/drawer";
import { ErrorNotice, Pagination, ProductImage } from "@/components/shop";
import { json, money, request, type Cart, type Category, type Page, type Product } from "@/lib/api";
import { loginPath, useAuth } from "@/lib/auth";
import { useShop } from "@/lib/shop-state";
import { useResource } from "@/lib/use-resource";

const loadCategories = () => request<Category[]>("/categories/");
const loadFacets = () => request<{ sizes: string[]; colors: string[] }>("/catalog/facets/");
const loadNew = () => request<Page<Product>>("/products/?sort=newest");
const loadFeatured = () => request<Page<Product>>("/products/?featured=true");

function ProductGrid({ products }: { products: Product[] }) {
  return <div className="product-grid">{products.map((product) => <ProductCard key={product.id} product={product} />)}</div>;
}

export function HomeMerchandising() {
  const categories = useResource(loadCategories);
  const featured = useResource(loadFeatured);
  const arrivals = useResource(loadNew);
  const promoted = categories.data?.filter((category) => category.is_featured) ?? [];
  return (
    <div className="shell editorial-sections">
      <section id="collections" aria-labelledby="collection-title">
        <div className="collection-heading"><h2 id="collection-title">Shop by collection</h2><Link href="/products">View all ↗</Link></div>
        <ErrorNotice error={categories.error} />
        {categories.loading && <p role="status">Loading collections…</p>}
        <div className="collection-links">
          {categories.data?.map((category) => <Link key={category.id} href={`/products?category=${category.slug}`}>
            <span>{category.name}</span><span aria-hidden="true">↗</span>
          </Link>)}
        </div>
      </section>
      {featured.data?.results.length ? <section aria-labelledby="featured-title">
        <div className="collection-heading"><h2 id="featured-title">The FORMA edit</h2><Link href="/products?featured=true">View the edit ↗</Link></div>
        <ProductGrid products={featured.data.results.slice(0, 3)} />
      </section> : null}
      <ErrorNotice error={featured.error} />
      {promoted.map((category) => category.collection_message && <section className="promotion" key={category.id}>
        <div><p className="eyebrow">{category.name}</p><h2>{category.collection_message}</h2></div>
        <Link className="button" href={`/products?category=${category.slug}`}>Explore collection ↗</Link>
      </section>)}
      <section aria-labelledby="arrivals-title">
        <div className="collection-heading"><h2 id="arrivals-title">New arrivals</h2><Link href="/products?sort=newest">View arrivals ↗</Link></div>
        <ErrorNotice error={arrivals.error} />
        {arrivals.loading && <p role="status">Loading arrivals…</p>}
        {arrivals.data && <ProductGrid products={arrivals.data.results.slice(0, 3)} />}
      </section>
    </div>
  );
}

const filterKeys = ["search", "category", "size", "color", "min_price", "max_price", "availability", "featured", "sort"] as const;
type Filters = Partial<Record<(typeof filterKeys)[number], string>>;

export function Browse({ initial }: { initial: Filters }) {
  const [filters, setFilters] = useState(initial);
  const [page, setPage] = useState(1);
  const [open, setOpen] = useState(false);
  const categories = useResource(loadCategories);
  const facets = useResource(loadFacets);
  const load = useCallback(() => {
    const query = new URLSearchParams({ page: String(page) });
    for (const key of filterKeys) {
      if (filters[key]) query.set(key, filters[key]);
    }
    return request<Page<Product>>(`/products/?${query}`);
  }, [filters, page]);
  const products = useResource(load);

  function apply(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const next: Filters = { search: filters.search, sort: filters.sort, featured: filters.featured };
    for (const key of ["category", "size", "color", "min_price", "max_price", "availability"] as const) {
      next[key] = String(form.get(key) ?? "");
    }
    setFilters(next);
    setPage(1);
    setOpen(false);
  }
  return (
    <section className="shell page-content" aria-labelledby="browse-title">
      <p className="eyebrow">The wardrobe</p>
      <h1 id="browse-title">{filters.search ? `Search: ${filters.search}` : filters.featured ? "The FORMA edit" : "Shop clothing"}</h1>
      <div className="browse-toolbar">
        <button type="button" className="button secondary" onClick={() => setOpen(true)}>Filters</button>
        <span className="muted" role="status">{products.data ? `${products.data.count} styles` : "Loading styles…"}</span>
        <label>Sort <select value={filters.sort ?? ""} onChange={(event) => { setFilters({ ...filters, sort: event.target.value }); setPage(1); }}>
          <option value="">Default</option><option value="newest">Newest</option>
          <option value="price_asc">Price · Low to high</option><option value="price_desc">Price · High to low</option>
        </select></label>
      </div>
      {open && <Drawer title="Filters" onClose={() => setOpen(false)}>
        <ErrorNotice error={categories.error ?? facets.error} />
        <form className="form-stack" onSubmit={apply}>
          <label>Category <select name="category" defaultValue={filters.category ?? ""}><option value="">All categories</option>
            {categories.data?.map((item) => <option value={item.slug} key={item.id}>{item.name}</option>)}
          </select></label>
          <label>Size <select name="size" defaultValue={filters.size ?? ""}><option value="">All sizes</option>
            {facets.data?.sizes.map((value) => <option key={value}>{value}</option>)}
          </select></label>
          <label>Color <select name="color" defaultValue={filters.color ?? ""}><option value="">All colors</option>
            {facets.data?.colors.map((value) => <option key={value}>{value}</option>)}
          </select></label>
          <div className="price-fields">
            <label>Minimum (AZN)<input type="number" min={0} step=".01" name="min_price" defaultValue={filters.min_price} /></label>
            <label>Maximum (AZN)<input type="number" min={0} step=".01" name="max_price" defaultValue={filters.max_price} /></label>
          </div>
          <label>Availability <select name="availability" defaultValue={filters.availability ?? ""}>
            <option value="">All styles</option><option value="true">In stock</option><option value="false">Sold out</option>
          </select></label>
          <button className="button">Show results</button>
        </form>
      </Drawer>}
      <ErrorNotice error={products.error} />
      {products.data?.results.length === 0 && <div className="empty"><p>No styles match these filters.</p>
        <button className="text-link" onClick={() => { setFilters({}); setPage(1); }}>Clear filters</button></div>}
      {products.data && <>
        <ProductGrid products={products.data.results} />
        <Pagination page={page} previous={products.data.previous} next={products.data.next} onChange={setPage} />
      </>}
    </section>
  );
}

function Favorite({ product }: { product: Product }) {
  const { user } = useAuth();
  const { favorites, setFavorite } = useShop();
  const pathname = usePathname();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<unknown>(null);
  const active = !!favorites?.some((item) => item.id === product.id);

  if (!user) return <Link className="favorite" href={loginPath(pathname)} aria-label={`Sign in to save ${product.name}`}>♡</Link>;
  return <>
    <button type="button" className="favorite" aria-pressed={active} aria-label={`${active ? "Remove" : "Save"} ${product.name}`}
      disabled={!favorites || busy} onClick={async () => {
        setError(null);
        setBusy(true);
        try { await setFavorite(product.id, !active); } catch (failure) { setError(failure); } finally { setBusy(false); }
      }}>{active ? "♥" : "♡"}</button>
    <ErrorNotice error={error} />
  </>;
}

function ProductCard({ product }: { product: Product }) {
  const cheapest = product.variants.reduce<string | null>(
    (price, variant) => price === null || Number(variant.unit_price) < Number(price) ? variant.unit_price : price, null,
  );
  return (
    <article className="product-tile">
      <Link className="product-card" href={`/products/${product.slug}`}>
        <ProductImage product={product} />
        <div className="card-copy">
          <h3>{product.name}</h3>
          {cheapest !== null && <span>{product.variants.some((item) => item.unit_price !== cheapest) ? "From " : ""}{money(cheapest)}</span>}
        </div>
        <p className="muted">{product.variants.some((variant) => variant.available) ? product.category.name : "Sold out"}</p>
      </Link>
      <Favorite product={product} />
    </article>
  );
}

export function Wishlist() {
  const { favorites, favoritesLoading, favoritesError } = useShop();
  return <>
    <h1>Your wishlist</h1>
    <ErrorNotice error={favoritesError} />
    {favoritesLoading && <p role="status">Loading your saved styles…</p>}
    {favorites && (favorites.length
      ? <ProductGrid products={favorites} />
      : <div className="empty"><p>You haven’t saved any styles yet.</p><Link className="button" href="/products">Explore clothing</Link></div>)}
  </>;
}

export function ProductDetail({ slug }: { slug: string }) {
  const load = useCallback(() => request<Product>(`/products/${encodeURIComponent(slug)}/`), [slug]);
  const { data, error, loading } = useResource(load);
  return (
    <div className="shell page-content">
      <Link className="back-link" href="/products">← Shop all clothing</Link>
      {loading && <p role="status">Loading product…</p>}
      <ErrorNotice error={error} />
      {data && <><ProductInfo key={data.id} product={data} /><Related product={data} /></>}
    </div>
  );
}

function Related({ product }: { product: Product }) {
  const load = useCallback(() => request<Page<Product>>(`/products/?category=${product.category.slug}`), [product.category.slug]);
  const { data } = useResource(load);
  const related = data?.results.filter((item) => item.id !== product.id).slice(0, 3);
  if (!related?.length) return null;
  return <section className="related"><div className="collection-heading"><h2>Wear it with</h2></div><ProductGrid products={related} /></section>;
}

function Gallery({ product }: { product: Product }) {
  const cover = product.image_url;
  const images = [
    ...(cover ? [{ id: 0, url: cover, alt_text: product.name }] : []),
    ...product.images.filter((image) => image.url !== cover),
  ];
  const [index, setIndex] = useState(0);
  const [zoom, setZoom] = useState(false);
  const active = images[index];
  if (!active) return <ProductImage product={product} priority />;
  return <div>
    <button className="product-image gallery-hero" onClick={() => setZoom(true)} aria-label="Zoom product image">
      <Image unoptimized fill src={active.url} alt={active.alt_text || product.name} sizes="(min-width: 800px) 55vw, 100vw" />
    </button>
    {images.length > 1 && <div className="gallery-thumbs" aria-label="Product images">{images.map((image, position) => (
      <button type="button" key={image.id} onClick={() => setIndex(position)} aria-pressed={position === index} aria-label={`View image ${position + 1}`}>
        <Image unoptimized fill src={image.url} alt="" sizes="80px" />
      </button>
    ))}</div>}
    {zoom && <Drawer title={product.name} onClose={() => setZoom(false)}>
      <div className="product-image zoom-image"><Image unoptimized fill src={active.url} alt={active.alt_text || product.name} sizes="100vw" /></div>
    </Drawer>}
  </div>;
}

function ProductInfo({ product }: { product: Product }) {
  const { user, api } = useAuth();
  const { setBagOpen } = useShop();
  const [color, setColor] = useState(product.variants.find((variant) => variant.available)?.color ?? product.variants[0]?.color ?? "");
  const [size, setSize] = useState("");
  const [quantity, setQuantity] = useState(1);
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<unknown>(null);
  const colors = [...new Set(product.variants.map((variant) => variant.color))];
  const sizes = product.variants.filter((variant) => variant.color === color);
  const selected = sizes.find((variant) => variant.size === size);
  const shownPrice = selected?.unit_price ?? sizes[0]?.unit_price;
  const canSelect = sizes.some((variant) => variant.available);

  async function putInBag(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!selected?.available || pending) return;
    setPending(true);
    setError(null);
    try {
      await api<Cart>(`/cart/items/${selected.id}/`, json("POST", { quantity }));
      setBagOpen(true);
    } catch (failure) {
      setError(failure);
    } finally {
      setPending(false);
    }
  }

  return (
    <div className="product-detail">
      <Gallery product={product} />
      <form className="product-info" onSubmit={putInBag}>
        <p className="eyebrow">{product.category.name}</p>
        <div className="detail-title"><h1>{product.name}</h1><Favorite product={product} /></div>
        {shownPrice && <p className="detail-price">{!selected && sizes.some((variant) => variant.unit_price !== shownPrice) ? "Select a size for pricing" : money(shownPrice)}</p>}
        <p className="product-description">{product.description}</p>
        {colors.length > 0 && <>
          <fieldset disabled={pending}><legend>Color</legend><div className="filters">
            {colors.map((value) => <button className="chip swatch" type="button" key={value} aria-pressed={value === color}
              onClick={() => { setColor(value); setSize(""); setError(null); }}>{value}</button>)}
          </div></fieldset>
          <fieldset disabled={pending}><legend>Size</legend><div className="filters">
            {sizes.map((variant) => <button type="button" className="chip" key={variant.id} aria-pressed={variant.size === size}
              aria-label={`${variant.size}${variant.available ? "" : " · Sold out"}`}
              onClick={() => { setSize(variant.size); setError(null); }}>{variant.size}</button>)}
          </div></fieldset>
          <details className="size-guide"><summary>Size guide</summary><p>Lettered sizes follow standard sizing. Numbered denim sizes are waist sizes in inches.</p></details>
        </>}
        <p className="muted" role="status">{selected ? (selected.available ? "In stock" : "Sold out") : (canSelect ? "Select a size" : "Sold out")}</p>
        {user
          ? <div className="purchase-controls">
            <label>Quantity<input type="number" min={1} max={99} required value={quantity} disabled={pending} onChange={(event) => setQuantity(event.target.valueAsNumber || 1)} /></label>
            <button className="button" disabled={!selected?.available || pending}>{pending ? "Adding…" : "Add to bag"}</button>
          </div>
          : canSelect && <Link className="button" href={loginPath(`/products/${product.slug}`)}>Sign in to shop</Link>}
        <ErrorNotice error={error} />
      </form>
    </div>
  );
}
