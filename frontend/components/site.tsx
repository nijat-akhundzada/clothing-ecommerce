"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";

import { useAuth } from "@/lib/auth";

export function Header() {
  const { user, signOut } = useAuth();
  const pathname = usePathname();
  const router = useRouter();
  return (
    <header className="site-header">
      <div className="shell header-inner">
        <Link className="wordmark" href="/" aria-label="Forma home">forma<span>.</span></Link>
        <nav aria-label="Main navigation" className="main-nav">
          <Link href="/" aria-current={pathname === "/" ? "page" : undefined}>Shop</Link>
          {user && <Link href="/orders" aria-current={pathname.startsWith("/orders") ? "page" : undefined}>Orders</Link>}
        </nav>
        <div className="header-actions">
          {user ? <button type="button" onClick={() => { signOut(); router.push("/"); }}>Sign out</button> : <Link href="/login">Sign in</Link>}
          <Link className="bag-link" href="/cart" aria-current={pathname === "/cart" ? "page" : undefined}>
            <span className="bag-icon" aria-hidden="true" /> <span>Bag</span>
          </Link>
        </div>
      </div>
    </header>
  );
}

export function Footer() {
  return (
    <footer className="site-footer">
      <div className="shell footer-inner">
        <Link className="wordmark" href="/" aria-label="Forma home">forma<span>.</span></Link>
        <Link href="/#collection">Shop the collection</Link>
      </div>
    </footer>
  );
}
