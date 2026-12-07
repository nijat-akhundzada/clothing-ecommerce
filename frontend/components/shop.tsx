import Image from "next/image";
import Link from "next/link";

import { errorMessage, type Product } from "@/lib/api";

export function ErrorNotice({ error }: { error: unknown }) {
  return error ? <p className="notice" role="alert">{errorMessage(error)}</p> : null;
}

export function ProductImage({ product, priority = false }: { product: Product; priority?: boolean }) {
  const image = product.image_url ?? product.images[0]?.url;
  if (!image) {
    return <div className="product-image image-placeholder"><span>{product.category.name}</span></div>;
  }
  return (
    <div className="product-image">
      <Image unoptimized fill preload={priority} src={image} alt={product.name}
        sizes={priority ? "(min-width: 800px) 55vw, 100vw" : "(min-width: 960px) 25vw, 50vw"} />
    </div>
  );
}

export function Empty({ children, onNavigate }: { children: string; onNavigate?: () => void }) {
  return <div className="empty"><p>{children}</p><Link className="button secondary" href="/products" onClick={onNavigate}>Browse clothing</Link></div>;
}

export function Pagination({ page, previous, next, onChange }: {
  page: number;
  previous: string | null;
  next: string | null;
  onChange: (page: number) => void;
}) {
  if (!previous && !next) return null;
  return (
    <nav className="pagination" aria-label="Pagination">
      <button className="button secondary" disabled={!previous} onClick={() => onChange(page - 1)}>Previous</button>
      <span>Page {page}</span>
      <button className="button secondary" disabled={!next} onClick={() => onChange(page + 1)}>Next</button>
    </nav>
  );
}
