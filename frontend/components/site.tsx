"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { type FormEvent } from "react";

import { Drawer } from "@/components/drawer";
import { Bag } from "@/features/bag";
import { loginPath, useAuth } from "@/lib/auth";
import { useShop } from "@/lib/shop-state";

export function Header() {
  const { user, signOut } = useAuth();
  const { bagOpen, setBagOpen } = useShop();
  const pathname = usePathname();
  const router = useRouter();

  function search(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const query = String(new FormData(event.currentTarget).get("search") ?? "").trim();
    router.push(query ? `/products?search=${encodeURIComponent(query)}` : "/products");
  }

  return (
    <header className="site-header">
      <div className="shell header-inner">
        <Link className="wordmark" href="/" aria-label="Forma home">forma<span>.</span></Link>
        <nav aria-label="Main navigation" className="main-nav">
          <Link href="/products" aria-current={pathname === "/products" ? "page" : undefined}>Shop</Link>
          <Link className="header-editorial" href="/#collections">Collections</Link>
        </nav>
        <div className="header-actions">
          <Link href={user ? "/wishlist" : loginPath("/wishlist")}>Wishlist</Link>
          {user ? <details className="account-menu"><summary>Account</summary><div>
            <Link href="/orders">Orders</Link>
            <button type="button" onClick={() => { setBagOpen(false); signOut(); router.push("/"); }}>Sign out</button>
          </div></details> : <Link href="/login">Sign in</Link>}
          {user
            ? <button type="button" className="bag-link" onClick={() => setBagOpen(true)}><span className="bag-icon" aria-hidden="true" />Bag</button>
            : <Link className="bag-link" href={loginPath("/cart")}><span className="bag-icon" aria-hidden="true" />Bag</Link>}
        </div>
        <form className="header-search" role="search" onSubmit={search}>
          <input name="search" type="search" maxLength={120} placeholder="Search clothing" aria-label="Search clothing" />
          <button type="submit" aria-label="Submit search">↗</button>
        </form>
      </div>
      {bagOpen && <Drawer title="Your bag" onClose={() => setBagOpen(false)}>
        <Bag compact onNavigate={() => setBagOpen(false)} />
      </Drawer>}
    </header>
  );
}

export function Footer() {
  return (
    <footer className="site-footer">
      <div className="shell footer-inner">
        <Link className="wordmark" href="/" aria-label="Forma home">forma<span>.</span></Link>
        <nav aria-label="Footer navigation" className="footer-nav">
          <Link href="/products">Shop clothing</Link>
          <Link href="/#collections">Collections</Link>
          <Link href="/orders">Order history</Link>
        </nav>
      </div>
    </footer>
  );
}
