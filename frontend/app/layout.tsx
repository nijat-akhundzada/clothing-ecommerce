import type { Metadata } from "next";
import type { ReactNode } from "react";

import { Footer, Header } from "@/components/site";
import { ShopProvider } from "@/lib/shop-state";
import { AuthProvider } from "@/lib/auth";

import "./globals.css";

export const metadata: Metadata = {
  title: { default: "FORMA · Everyday clothing", template: "%s · FORMA" },
  description: "Shop wardrobe essentials from FORMA.",
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en">
      <body>
        <AuthProvider>
          <ShopProvider>
            <Header />
            <main>{children}</main>
            <Footer />
          </ShopProvider>
        </AuthProvider>
      </body>
    </html>
  );
}
