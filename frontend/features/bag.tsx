"use client";

import Image from "next/image";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { type FormEvent, useCallback, useRef, useState } from "react";

import { Empty, ErrorNotice } from "@/components/shop";
import { ApiError, json, money, request, type Cart, type Order, type Payment, type Recipient } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { useResource } from "@/lib/use-resource";

export function Bag({ compact = false, onNavigate }: { compact?: boolean; onNavigate?: () => void }) {
  const { api } = useAuth();
  const [revision, setRevision] = useState(0);
  const [pending, setPending] = useState<number | null>(null);
  const [error, setError] = useState<unknown>(null);
  const load = useCallback(() => api<Cart>("/cart/"), [api]);
  const result = useResource(load, revision);
  const cart = result.data;

  async function update(variantId: number, quantity?: number) {
    if (pending !== null) return;
    setPending(variantId);
    setError(null);
    try {
      const path = `/cart/items/${variantId}/`;
      if (quantity === undefined) await api<void>(path, json("DELETE"));
      else await api<Cart>(path, json("PUT", { quantity }));
      setRevision((value) => value + 1);
    } catch (failure) {
      setError(failure);
    } finally {
      setPending(null);
    }
  }

  return (
    <>
      {!compact && <h1>Your bag</h1>}
      {result.loading && <p role="status">Loading your bag…</p>}
      <ErrorNotice error={result.error} />
      <ErrorNotice error={error} />
      {cart?.items.length === 0 && <Empty onNavigate={onNavigate}>Your bag is empty.</Empty>}
      {cart && cart.items.length > 0 && (
        <div className={compact ? "compact-bag" : "two-columns"}>
          <ul className="line-list" aria-label="Bag items">
            {cart.items.map((item) => (
              <li className="bag-line" key={`${item.variant_id}-${item.quantity}`}>
                <div className="bag-item">
                  {item.image_url && <div className="bag-thumb"><Image fill unoptimized src={item.image_url} sizes="64px" alt="" /></div>}
                  <div>
                  <h2>{item.product_name}</h2>
                  <p className="muted variant-label">{item.color} · {item.size} · {money(item.unit_price)} each</p>
                  {!item.available && <p className="stock-notice">Requested quantity unavailable</p>}
                  </div>
                </div>
                <p className="line-total">{money(item.line_total)}</p>
                <form className="quantity-form" onSubmit={(event) => {
                  event.preventDefault();
                  const quantity = Number(new FormData(event.currentTarget).get("quantity"));
                  void update(item.variant_id, quantity);
                }}>
                  <label>Qty<input type="number" name="quantity" min={1} max={99} required defaultValue={item.quantity}
                    aria-label={`Quantity for ${item.product_name}, ${item.color}, ${item.size}`} disabled={pending !== null} /></label>
                  <button className="chip" disabled={pending !== null}>Update</button>
                  <button type="button" className="text-link" disabled={pending !== null} onClick={() => void update(item.variant_id)}>Remove</button>
                </form>
              </li>
            ))}
          </ul>
          <aside className="summary">
            <h2>Bag summary</h2>
            <div className="summary-total"><span>Estimated total</span><strong>{money(cart.total)}</strong></div>
            {compact && <Link className="text-link" href="/cart" onClick={onNavigate}>View full bag</Link>}
            <p className="muted">Prices and availability are checked when you place your order.</p>
            {cart.items.every((item) => item.available) && pending === null
              ? <Link className="button" href="/checkout" onClick={onNavigate}>Checkout</Link>
              : <button className="button" disabled>Checkout</button>}
          </aside>
        </div>
      )}
    </>
  );
}

const loadPaymentOptions = () => request<{ united_payment_enabled: boolean }>("/payments/options/");

export function Checkout() {
  const { api } = useAuth();
  const router = useRouter();
  const [revision, setRevision] = useState(0);
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<unknown>(null);
  const [uncertain, setUncertain] = useState(false);
  const [method, setMethod] = useState<"offline" | "united_payment">("offline");
  const options = useResource(loadPaymentOptions);
  const checkoutKey = useRef<string | null>(null);
  const [recipient, setRecipient] = useState<Recipient>({ recipient_name: "", phone: "", address: "" });
  const load = useCallback(() => api<Cart>("/cart/"), [api]);
  const { data: cart, error: cartError, loading } = useResource(load, revision);
  const eligible = !loading && !!cart?.items.length && cart.items.every((item) => item.available);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!eligible || pending || uncertain) return;
    setPending(true);
    setError(null);
    try {
      const order = await api<Order>("/orders/checkout/", json("POST", {
        ...recipient, payment_method: method,
        ...(method === "united_payment" ? { checkout_key: checkoutKey.current ??= crypto.randomUUID() } : {}),
      }));
      if (order.payment_method === "united_payment") {
        const payment = await api<Payment>(`/orders/${order.id}/payment/`, json("POST")).catch(() => null);
        if (payment?.checkout_url) {
          window.location.assign(payment.checkout_url);
          return;
        }
        router.replace(`/payments/${order.id}/pending`);
      } else {
        router.replace(`/orders/${order.id}`);
      }
    } catch (failure) {
      if (failure instanceof ApiError && (failure.status === 0 || failure.status >= 500)) {
        setUncertain(true);
      } else {
        setError(failure);
      }
      if (failure instanceof ApiError && failure.status === 409) setRevision((value) => value + 1);
      if (failure instanceof ApiError && failure.status > 0 && failure.status < 500) checkoutKey.current = null;
      setPending(false);
    }
  }

  return (
    <>
      <Link className="back-link" href="/cart">← Back to bag</Link>
      <h1>Checkout</h1>
      <ErrorNotice error={cartError} />
      {uncertain && (
        <p className="notice" role="alert">
          We couldn’t confirm whether your order was placed. Check <Link className="text-link" href="/orders">your orders</Link> and <Link className="text-link" href="/cart">your bag</Link> before trying again.
        </p>
      )}
      <ErrorNotice error={error} />
      {loading && <p role="status">Checking your bag…</p>}
      {cart?.items.length === 0 && <p>Your bag is empty. <Link className="text-link" href="/">Continue shopping</Link></p>}
      {cart?.items.some((item) => !item.available) && <p className="notice" role="alert">Some quantities are unavailable. <Link className="text-link" href="/cart">Update your bag</Link>.</p>}
      <div className="two-columns">
        <form className="form-stack checkout-form" onSubmit={submit}>
          <h2>Delivery details</h2>
          <label>Recipient name
            <input required maxLength={120} autoComplete="shipping name" value={recipient.recipient_name}
              onChange={(event) => setRecipient({ ...recipient, recipient_name: event.target.value })} />
          </label>
          <label>Phone
            <input required maxLength={32} type="tel" autoComplete="shipping tel" value={recipient.phone}
              onChange={(event) => setRecipient({ ...recipient, phone: event.target.value })} />
          </label>
          <label>Delivery address
            <textarea required maxLength={500} rows={4} autoComplete="shipping street-address" value={recipient.address}
              onChange={(event) => setRecipient({ ...recipient, address: event.target.value })} />
          </label>
          <fieldset className="payment-options" disabled={pending || uncertain}>
            <legend>Payment method</legend>
            <label><input type="radio" name="payment" checked={method === "offline"} onChange={() => setMethod("offline")} /> Pay offline</label>
            {options.data?.united_payment_enabled && <label><input type="radio" name="payment" checked={method === "united_payment"} onChange={() => setMethod("united_payment")} /> Pay online with United Payment</label>}
          </fieldset>
          <button className="button" disabled={!eligible || pending || uncertain}>{pending ? "Placing order…" : method === "united_payment" ? "Continue to payment" : "Place order"}</button>
        </form>
        <aside className="summary">
          <h2>Order summary</h2>
          {cart?.items.map((item) => (
            <p className="summary-line" key={item.variant_id}><span>{item.product_name} × {item.quantity}</span><span>{money(item.line_total)}</span></p>
          ))}
          {cart && <div className="summary-total"><span>Estimated total</span><strong>{money(cart.total)}</strong></div>}
          <p className="muted">{method === "offline" ? "Payment is arranged offline." : "Pay securely on the United Payment checkout page."}</p>
        </aside>
      </div>
    </>
  );
}
