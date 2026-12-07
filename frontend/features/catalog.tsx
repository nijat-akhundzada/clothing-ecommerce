"use client";

import Image from "next/image";
import Link from "next/link";
import { usePathname, useSearchParams } from "next/navigation";
import { type FormEvent, useCallback, useEffect, useId, useRef, useState } from "react";

import { Drawer } from "@/components/drawer";
import { ErrorNotice, ProductImage } from "@/components/shop";
import { json, money, request, type Cart, type Category, type Page, type Product } from "@/lib/api";
import { loginPath, useAuth } from "@/lib/auth";
import { useShop } from "@/lib/shop-state";
import { useResource } from "@/lib/use-resource";

const loadCategories = () => request<Category[]>("/categories/");
const loadFacets = () => request<{ sizes: string[]; colors: string[] }>("/catalog/facets/");
const loadNew = () => request<Page<Product>>("/products/?sort=newest");
const loadFeatured = () => request<Page<Product>>("/products/?featured=true");

function ProductGrid({ products, from, savePosition }: {
  products: Product[];
  from?: string;
  savePosition?: () => void;
}) {
  return <div className="product-grid">{products.map((product) =>
    <ProductCard key={product.id} product={product} from={from} savePosition={savePosition} />)}</div>;
}

function ProductRail({ title, href, products }: { title: string; href: string; products: Product[] }) {
  const track = useRef<HTMLDivElement>(null);
  const titleId = useId();
  const [edges, setEdges] = useState({ left: false, right: false });
  useEffect(() => {
    const element = track.current;
    if (!element) return;
    function measure() {
      if (!element) return;
      setEdges({ left: element.scrollLeft > 1, right: element.scrollLeft + element.clientWidth < element.scrollWidth - 1 });
    }
    const observer = new ResizeObserver(measure);
    observer.observe(element);
    element.addEventListener("scroll", measure, { passive: true });
    return () => { observer.disconnect(); element.removeEventListener("scroll", measure); };
  }, [products.length]);

  function move(direction: number) {
    const element = track.current;
    if (!element) return;
    const gap = parseFloat(getComputedStyle(element).columnGap) || 0;
    const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    element.scrollBy({ left: direction * (element.clientWidth + gap), behavior: reduceMotion ? "instant" : "smooth" });
  }

  return (
    <section className="retail-section" aria-labelledby={titleId}>
      <div className="retail-section-heading">
        <h2 id={titleId}>{title}</h2>
        <div className="rail-actions">
          <Link href={href}>View all</Link>
          <button type="button" onClick={() => move(-1)} disabled={!edges.left} aria-label={`Previous ${title.toLowerCase()}`}>←</button>
          <button type="button" onClick={() => move(1)} disabled={!edges.right} aria-label={`Next ${title.toLowerCase()}`}>→</button>
        </div>
      </div>
      <div className="product-rail" ref={track}>
        {products.map((product) => <ProductCard key={product.id} product={product} />)}
      </div>
    </section>
  );
}

export function HomeMerchandising() {
  const categories = useResource(loadCategories);
  const featured = useResource(loadFeatured);
  const arrivals = useResource(loadNew);
  return (
    <div className="shell retail-home">
      <section id="collections" aria-labelledby="collection-title">
        <div className="retail-section-heading"><h2 id="collection-title">Shop by category</h2><Link href="/products">All clothing</Link></div>
        <ErrorNotice error={categories.error} />
        {categories.loading && <p className="muted" role="status">Loading categories…</p>}
        <div className="retail-category-list">
          {categories.data?.map((category) => <Link key={category.id} href={`/products?category=${category.slug}`}>{category.name}<span aria-hidden="true">↗</span></Link>)}
        </div>
      </section>
      <ErrorNotice error={arrivals.error ?? featured.error} />
      {arrivals.loading && <p className="muted" role="status">Loading new arrivals…</p>}
      {!!arrivals.data?.results.length && <ProductRail title="New arrivals" href="/products?sort=newest" products={arrivals.data.results} />}
      {!!featured.data?.results.length && <ProductRail title="Featured products" href="/products?featured=true" products={featured.data.results} />}
    </div>
  );
}

const filterKeys = ["category", "size", "color", "min_price", "max_price", "availability"] as const;
const queryKeys = ["search", "featured", "sort", ...filterKeys] as const;
type Filters = Partial<Record<(typeof queryKeys)[number], string>>;
type Facets = { sizes: string[]; colors: string[] };
type Listing = { products: Product[]; total: number; page: number; hasMore: boolean };
type Snapshot = { query: string; listing: Listing; scrollY: number };
let catalogReturn: Snapshot | null = null;

const sortChoices = [
  { value: "", label: "Recommended" }, { value: "newest", label: "Newest arrivals" },
  { value: "price_asc", label: "Price: low to high" }, { value: "price_desc", label: "Price: high to low" },
];

const standardSizes = ["XXS", "XS", "S", "M", "L", "XL", "XXL", "XXXL"];

const swatchColors: Record<string, string> = {
  black: "#2d2e2b", chalk: "#f5f1e8", cream: "#efe6d2", oat: "#d3c1a5", charcoal: "#494945",
  indigo: "#314668", stone: "#b9b09f", olive: "#7b8063", sand: "#cfb99a", white: "#fff",
  navy: "#303a50", rose: "#c38687", blue: "#8ca9c6", green: "#3f6351", ecru: "#e5ded0",
  caramel: "#a9754d", brown: "#735543", camel: "#b4885c", burgundy: "#733a48", sage: "#9ca88c",
};

function catalogHref(query: string) {
  return query ? `/products?${query}` : "/products";
}

function makeQuery(filters: Filters) {
  const query = new URLSearchParams();
  for (const key of queryKeys) if (filters[key]) query.set(key, filters[key]);
  return query.toString();
}

export function Browse() {
  const params = useSearchParams();
  const filters: Filters = {};
  for (const key of queryKeys) {
    const value = params.get(key);
    if (value) filters[key] = value;
  }
  const query = makeQuery(filters);
  return <BrowseResults key={query} filters={filters} query={query} />;
}

function BrowseResults({ filters, query }: { filters: Filters; query: string }) {
  const [restored] = useState(() => catalogReturn?.query === query ? catalogReturn : null);
  const [listing, setListing] = useState<Listing | null>(restored?.listing ?? null);
  const [loadingMore, setLoadingMore] = useState(false);
  const [error, setError] = useState<unknown>(null);
  const [open, setOpen] = useState(false);
  const moreRequest = useRef<AbortController | null>(null);
  const categories = useResource(loadCategories);
  const facets = useResource(loadFacets);
  const category = categories.data?.find((item) => item.slug === filters.category);
  const heading = filters.search ? `Results for “${filters.search}”` : filters.featured ? "Featured products" : category?.name ?? "All clothing";
  const activeFilters = filterKeys.filter((key) => filters[key]);
  const href = catalogHref(query);

  useEffect(() => {
    if (restored) {
      if (catalogReturn === restored) catalogReturn = null;
      let frame = requestAnimationFrame(() => {
        frame = requestAnimationFrame(() => window.scrollTo({ top: restored.scrollY, behavior: "instant" }));
      });
      return () => cancelAnimationFrame(frame);
    }
    const controller = new AbortController();
    const url = new URLSearchParams(query);
    url.set("page", "1");
    request<Page<Product>>(`/products/?${url}`, { signal: AbortSignal.any([controller.signal, AbortSignal.timeout(15000)]) })
      .then((response) => {
        if (!controller.signal.aborted) setListing({ products: response.results, total: response.count, page: 1, hasMore: !!response.next });
      })
      .catch((failure) => { if (!controller.signal.aborted) setError(failure); });
    return () => controller.abort();
  }, [query, restored]);

  useEffect(() => () => moreRequest.current?.abort(), []);

  function update(next: Filters) {
    setOpen(false);
    const nextQuery = makeQuery(next);
    if (nextQuery !== query) {
      catalogReturn = null;
      window.history.replaceState(null, "", catalogHref(nextQuery));
      window.scrollTo({ top: 0, behavior: "instant" });
    }
  }

  function clearFilters() {
    update({ search: filters.search, featured: filters.featured, sort: filters.sort });
  }

  function applyFilters(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const next = { ...filters };
    for (const key of filterKeys) next[key] = String(form.get(key) ?? "");
    update(next);
  }

  async function loadMore() {
    if (!listing?.hasMore || moreRequest.current) return;
    const controller = new AbortController();
    moreRequest.current = controller;
    setLoadingMore(true);
    setError(null);
    const page = listing.page + 1;
    const url = new URLSearchParams(query);
    url.set("page", String(page));
    try {
      const response = await request<Page<Product>>(`/products/?${url}`, {
        signal: AbortSignal.any([controller.signal, AbortSignal.timeout(15000)]),
      });
      if (!controller.signal.aborted) {
        const known = new Set(listing.products.map((product) => product.id));
        setListing({
          products: [...listing.products, ...response.results.filter((product) => !known.has(product.id))],
          total: response.count, page, hasMore: !!response.next,
        });
      }
    } catch (failure) {
      if (!controller.signal.aborted) setError(failure);
    } finally {
      moreRequest.current = null;
      if (!controller.signal.aborted) setLoadingMore(false);
    }
  }

  const controls = <CatalogFilters filters={filters} categories={categories.data ?? []} facets={facets.data}
    error={categories.error ?? facets.error} onApply={applyFilters} />;
  return (
    <section className="shell retail-catalog" aria-labelledby="browse-title">
      <nav className="retail-breadcrumb" aria-label="Breadcrumb">
        <ol><li><Link href="/">Home</Link></li><li><Link href="/products">Shop</Link></li>
          {(category || filters.search || filters.featured) && <li aria-current="page">{category?.name ?? (filters.search ? "Search results" : "Featured")}</li>}
        </ol>
      </nav>
      <h1 id="browse-title">{heading}</h1>
      <div className="retail-catalog-layout">
        <aside className="retail-sidebar" aria-label="Product filters">
          <div className="retail-sidebar-title"><h2>Filters</h2>{activeFilters.length > 0 && <button type="button" onClick={clearFilters}>Reset</button>}</div>
          {controls}
        </aside>
        <div className="retail-results">
          <div className="retail-toolbar">
            <button className="retail-mobile-filter" type="button" onClick={() => setOpen(true)}>Filters{activeFilters.length > 0 && ` (${activeFilters.length})`}</button>
            <span className="retail-count" role="status">{listing ? `${listing.total} ${listing.total === 1 ? "product" : "products"}` : error ? "Products unavailable" : "Loading products…"}</span>
            <label><span>Sort by</span><select value={filters.sort ?? ""} onChange={(event) => update({ ...filters, sort: event.target.value })}>
              {sortChoices.map((option) => <option key={option.value} value={option.value}>{option.label}</option>)}
            </select></label>
          </div>
          {activeFilters.length > 0 && <ul className="active-filters" aria-label="Applied filters">
            {activeFilters.map((key) => {
              const labels = { category: category?.name ?? filters.category, size: `Size ${filters.size}`, color: filters.color,
                min_price: `Min ${filters.min_price} ₼`, max_price: `Max ${filters.max_price} ₼`, availability: filters.availability === "true" ? "In stock" : "Sold out" };
              return <li key={key}><button type="button" onClick={() => update({ ...filters, [key]: undefined })} aria-label={`Remove filter: ${labels[key]}`}>{labels[key]} <span aria-hidden="true">×</span></button></li>;
            })}
          </ul>}
          <ErrorNotice error={error} />
          {!listing && !error && <div className="product-grid" aria-hidden="true">
            {[0, 1, 2, 3, 4, 5].map((index) => <div className="retail-skeleton" key={index} />)}
          </div>}
          {listing?.products.length === 0 && <div className="empty"><p>No products match these filters.</p>
            <button className="text-link" onClick={() => update({})}>Clear search and filters</button></div>}
          {!!listing?.products.length && <>
            <ProductGrid products={listing.products} from={href} savePosition={() => {
              catalogReturn = { query, listing, scrollY: window.scrollY };
            }} />
            <div className="retail-load-more">
              <p>Showing {listing.products.length} of {listing.total} products</p>
              {listing.hasMore && <button className="button secondary" disabled={loadingMore} onClick={() => void loadMore()}>{loadingMore ? "Loading products…" : "Load more"}</button>}
            </div>
          </>}
        </div>
      </div>
      {open && <Drawer title="Filters" onClose={() => setOpen(false)}>
        {activeFilters.length > 0 && <button className="text-link" type="button" onClick={clearFilters}>Reset filters</button>}
        {controls}
      </Drawer>}
    </section>
  );
}

function CatalogFilters({ filters, categories, facets, error, onApply }: {
  filters: Filters;
  categories: Category[];
  facets: Facets | null;
  error: unknown;
  onApply: (event: FormEvent<HTMLFormElement>) => void;
}) {
  const sizes = [...(facets?.sizes ?? (filters.size ? [filters.size] : []))].sort((left, right) => {
    const leftRank = standardSizes.indexOf(left);
    const rightRank = standardSizes.indexOf(right);
    if (leftRank < 0 && rightRank < 0) return left.localeCompare(right, undefined, { numeric: true });
    if (leftRank < 0) return 1;
    if (rightRank < 0) return -1;
    return leftRank - rightRank;
  });
  const colors = facets?.colors ?? (filters.color ? [filters.color] : []);
  return (
    <form className="retail-filters" onSubmit={onApply}>
      <ErrorNotice error={error} />
      <div className="retail-filter-groups">
        <details open>
          <summary>Category</summary>
          <div className="filter-options">
            <label><input type="radio" name="category" value="" defaultChecked={!filters.category} />All clothing</label>
            {categories.map((item) => <label key={item.slug}><input type="radio" name="category" value={item.slug} defaultChecked={item.slug === filters.category} />{item.name}</label>)}
          </div>
        </details>
        <details open>
          <summary>Size</summary>
          <div className="filter-sizes">
            {["", ...sizes].map((size) => <label key={size}><input type="radio" name="size" value={size} defaultChecked={size === (filters.size ?? "")} /><span>{size || "All"}</span></label>)}
          </div>
        </details>
        <details open>
          <summary>Color</summary>
          <div className="filter-options filter-colors">
            {["", ...colors].map((color) => <label key={color}>
              <input type="radio" name="color" value={color} defaultChecked={color === (filters.color ?? "")} />
              {color && <span className="color-dot" aria-hidden="true" style={{ backgroundColor: swatchColors[color] ?? "transparent" }} />}
              <span>{color || "All colors"}</span>
            </label>)}
          </div>
        </details>
        <details open>
          <summary>Price</summary>
          <div className="retail-prices">
            <label>Min ₼ <input type="number" min={0} step=".01" name="min_price" defaultValue={filters.min_price} placeholder="0.00" /></label>
            <label>Max ₼ <input type="number" min={0} step=".01" name="max_price" defaultValue={filters.max_price} placeholder="Any" /></label>
          </div>
        </details>
        <details open>
          <summary>Availability</summary>
          <div className="filter-options">{[["", "All products"], ["true", "In stock"], ["false", "Sold out"]].map(([value, label]) =>
            <label key={value}><input type="radio" name="availability" value={value} defaultChecked={value === (filters.availability ?? "")} />{label}</label>)}</div>
        </details>
      </div>
      <button className="button">Apply filters</button>
    </form>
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

function ProductCard({ product, from, savePosition }: { product: Product; from?: string; savePosition?: () => void }) {
  const cheapest = product.variants.reduce<string | null>(
    (price, variant) => price === null || Number(variant.unit_price) < Number(price) ? variant.unit_price : price, null,
  );
  const href = from ? `/products/${product.slug}?from=${encodeURIComponent(from)}` : `/products/${product.slug}`;
  return (
    <article className="product-tile">
      <Link className="product-card" href={href} onNavigate={savePosition} prefetch={false}>
        <ProductImage product={product} />
        <div className="card-copy">
          <h3>{product.name}</h3>
          <p className="card-category">{product.category.name}</p>
          <p className="card-price">{cheapest !== null ?
            <>{product.variants.some((item) => item.unit_price !== cheapest) && "From "}{money(cheapest).replace(" AZN", " ₼")}</>
            : "Price unavailable"}
          </p>
        </div>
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

export function ProductDetail({ slug, returnTo }: { slug: string; returnTo?: string }) {
  const load = useCallback(() => request<Product>(`/products/${encodeURIComponent(slug)}/`), [slug]);
  const { data, error, loading } = useResource(load);
  return (
    <div className="shell page-content">
      <Link className="back-link" href={returnTo ?? "/products"} scroll={!returnTo}>{returnTo ? "← Back to results" : "← Shop all clothing"}</Link>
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
