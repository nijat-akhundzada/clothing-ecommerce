"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useCallback, useEffect, useRef, useState } from "react";

import { ErrorNotice } from "@/components/shop";
import { json, money, type Payment, type PaymentStatus } from "@/lib/api";
import { loginPath, useAuth } from "@/lib/auth";
import { useResource } from "@/lib/use-resource";

export const paymentLabels: Record<PaymentStatus, string> = {
  NEW: "Awaiting payment", STARTING: "Awaiting verification", PENDING: "Payment pending",
  UNKNOWN: "Awaiting verification", APPROVED: "Payment confirmed",
  DECLINED: "Payment declined", CANCELLED: "Payment cancelled", FAILED: "Payment failed",
};

const returnHeadings: Record<string, string> = {
  success: "Payment return", cancel: "Returned from cancelled checkout", failure: "Returned from unsuccessful checkout",
  pending: "Online payment",
};

// Keep the provider payload only in memory during the client-side sign-in round trip.
const MAX_UP_LENGTH = 10924;
let pendingReturn: { pathname: string; up: string; expires: number } | undefined;

function captureReturn(pathname: string) {
  if (window.location.pathname !== pathname || !window.location.search) return;
  const values = new URLSearchParams(window.location.search).getAll("up");
  if (!values.length) return;
  const up = values.length === 1 && values[0].length <= MAX_UP_LENGTH ? values[0] : "";
  const current = { pathname, up, expires: Date.now() + 10 * 60_000 };
  pendingReturn = current;
  window.setTimeout(() => { if (pendingReturn === current) pendingReturn = undefined; }, 10 * 60_000);
  window.history.replaceState(null, "", pathname);
}

export function PaymentReturn({ id, result }: { id: string; result: string }) {
  const { user } = useAuth();
  const pathname = usePathname();
  const router = useRouter();

  useEffect(() => {
    if (!user) {
      captureReturn(pathname);
      router.replace(loginPath(pathname));
    }
  }, [user, pathname, router]);

  return <div className="shell page-content">{user
    ? <PaymentPage key={user.id} id={id} result={result} />
    : <p role="status">Opening sign-in…</p>}
  </div>;
}

function PaymentPage({ id, result }: { id: string; result: string }) {
  const { api } = useAuth();
  const path = `/orders/${encodeURIComponent(id)}/payment/`;
  const pathname = usePathname();
  const [revision, setRevision] = useState(0);
  const automatic = useRef<Promise<Payment> | null>(null);
  const load = useCallback(() => {
    captureReturn(pathname);
    if (revision === 0 && result !== "pending") {
      if (automatic.current) return automatic.current;
      if (pendingReturn?.pathname === pathname && pendingReturn.expires > Date.now()) {
        const { up } = pendingReturn;
        pendingReturn = undefined;
        automatic.current = api<Payment>(`${path}return/`, json("POST", { up }));
        return automatic.current;
      }
    }
    return api<Payment>(path);
  }, [api, path, pathname, result, revision]);
  const { data, error, loading } = useResource(load, revision);
  const [updated, setUpdated] = useState<Payment | null>(null);
  const [failure, setFailure] = useState<unknown>(null);
  const [busy, setBusy] = useState(false);
  const payment = updated ?? data;

  async function act(verify: boolean) {
    if (busy) return;
    setBusy(true);
    setFailure(null);
    try {
      const next = await api<Payment>(verify ? `${path}verify/` : path, json("POST"));
      setUpdated(next);
      if (!verify && next.checkout_url) window.location.assign(next.checkout_url);
    } catch (requestError) {
      setFailure(requestError);
      setUpdated(null);
      setRevision((value) => value + 1);
    } finally {
      setBusy(false);
    }
  }

  return <section className="payment-panel">
    <Link className="back-link" href={`/orders/${id}`}>← View order</Link>
    <h1>{returnHeadings[result] ?? returnHeadings.pending}</h1>
    {loading && <p role="status">Loading your payment…</p>}
    <ErrorNotice error={error ?? failure} />
    {Boolean(error) && result !== "pending" && <button type="button" className="button secondary"
      onClick={() => setRevision((value) => value + 1)}>View saved payment status</button>}
    {result !== "pending" && <p className="muted">Your order reflects the payment status verified by United Payment.</p>}
    {payment && <>
      <p role="status" className="payment-state">{paymentLabels[payment.status]} · {money(payment.amount)}</p>
      {payment.status === "NEW" && <button type="button" className="button" disabled={busy} onClick={() => void act(false)}>Open secure checkout ↗</button>}
      {["STARTING", "PENDING", "UNKNOWN"].includes(payment.status) && <div className="payment-actions">
        <p>Check your payment with United Payment before taking any further action.</p>
        <button type="button" className="button" disabled={busy} onClick={() => void act(true)}>{busy ? "Checking…" : "Verify payment"}</button>
        {result === "pending" && payment.checkout_url && <a className="text-link" href={payment.checkout_url}>Resume secure checkout ↗</a>}
      </div>}
      {payment.status === "APPROVED" && <Link className="button" href={`/orders/${id}`}>View confirmed payment</Link>}
      {["CANCELLED", "DECLINED", "FAILED"].includes(payment.status) && <Link className="button secondary" href="/products">Continue shopping</Link>}
    </>}
  </section>;
}
