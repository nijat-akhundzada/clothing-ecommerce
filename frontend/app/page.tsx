import Image from "next/image";
import Link from "next/link";

import { HomeMerchandising } from "@/features/catalog";

export default function Home() {
  return (
    <>
      <section className="hero shell" aria-labelledby="hero-title">
        <div className="hero-copy">
          <span className="eyebrow">The essentials collection</span>
          <h1 id="hero-title">Everyday<br /><em>essentials.</em></h1>
          <p>Relaxed silhouettes and easy layers, made to wear on repeat.</p>
          <Link className="button" href="/products">Shop the collection <span aria-hidden="true">↗</span></Link>
        </div>
        <div className="hero-image">
          <Image fill preload src="/images/forma-hero.webp" alt="Olive overshirt, white tee and stone trousers worn in Baku"
            sizes="(min-width: 760px) 65vw, 100vw" />
        </div>
      </section>
      <HomeMerchandising />
    </>
  );
}
