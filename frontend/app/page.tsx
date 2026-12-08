import Image from "next/image";
import Link from "next/link";

import { HomeMerchandising } from "@/features/catalog";

export default function Home() {
  return (
    <>
      <section className="retail-banner shell" aria-labelledby="hero-title">
        <div className="retail-banner-copy">
          <h1 id="hero-title">The everyday collection</h1>
          <Link className="button" href="/products">Shop all clothing <span aria-hidden="true">→</span></Link>
        </div>
        <div className="retail-banner-image">
          <Image fill preload src="/images/forma-hero.webp" alt="Olive overshirt and stone trousers" sizes="(min-width: 760px) 56vw, 100vw" />
        </div>
      </section>
      <HomeMerchandising />
    </>
  );
}
