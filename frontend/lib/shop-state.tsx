"use client";

import { createContext, useCallback, useContext, useState, type ReactNode } from "react";

import { json, type Product } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { useResource } from "@/lib/use-resource";

type ShopState = {
  bagOpen: boolean;
  setBagOpen: (open: boolean) => void;
  favorites: Product[] | null;
  favoritesLoading: boolean;
  favoritesError: unknown;
  setFavorite: (productId: number, favorite: boolean) => Promise<void>;
};

const ShopContext = createContext<ShopState | null>(null);

export function ShopProvider({ children }: { children: ReactNode }) {
  const { user, api } = useAuth();
  const [bagOpen, setBagOpen] = useState(false);
  const [revision, setRevision] = useState(0);
  const load = useCallback(() => user ? api<Product[]>("/wishlist/") : Promise.resolve([]), [api, user]);
  const favorites = useResource(load, revision);
  async function setFavorite(productId: number, favorite: boolean) {
    await api<void>(`/wishlist/${productId}/`, json(favorite ? "PUT" : "DELETE"));
    setRevision((value) => value + 1);
  }
  return (
    <ShopContext.Provider value={{
      bagOpen: !!user && bagOpen, setBagOpen, favorites: favorites.data,
      favoritesLoading: favorites.loading, favoritesError: favorites.error, setFavorite,
    }}>
      {children}
    </ShopContext.Provider>
  );
}

export function useShop() {
  const shop = useContext(ShopContext);
  if (!shop) throw new Error("ShopProvider is required.");
  return shop;
}
