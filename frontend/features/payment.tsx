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
const POLL_INTERVAL = 5_000;
const POLL_DURATION = 3 * 60_000;
const unresolved: PaymentStatus[] = ["STARTING", "PENDING", "UNKNOWN"];
const unsuccessful: PaymentStatus[] = ["CANCELLED", "DECLINED", "FAILED"];
type Outcome = "success" | "failure" | "cancel";

function verifiedOutcome(payment: Payment | null): Outcome | undefined {
  if (!payment) return;
  if (payment.status === "APPROVED" && ["CONFIRMED", "SHIPPED", "DELIVERED"].includes(payment.order_status)) return "success";
  if (payment.status === "CANCELLED") return "cancel";
  if (unsuccessful.includes(payment.status)) return "failure";
}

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
  const router = useRouter();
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
  const [gatewayOpened, setGatewayOpened] = useState(false);
  const [pollExpired, setPollExpired] = useState(false);
  const inFlight = useRef(false);
  const payment = updated ?? data;
  const status = payment?.status;
  const outcome = verifiedOutcome(payment);
  const needsConfirmation = status === "APPROVED" && payment?.order_status === "PENDING";
  const waitingForResult = status !== undefined && (unresolved.includes(status) || needsConfirmation);
  const shouldPoll = result === "pending" && waitingForResult;

  const verify = useCallback(async (signal?: AbortSignal) => {
    if (inFlight.current) return;
    inFlight.current = true;
    setBusy(true);
    setFailure(null);
    try {
      const next = await api<Payment>(`${path}poll/`, { ...json("POST"), signal });
      if (!signal?.aborted) setUpdated(next);
    } catch (requestError) {
      if (!signal?.aborted) setFailure(requestError);
    } finally {
      inFlight.current = false;
      setBusy(false);
    }
  }, [api, path]);

  useEffect(() => {
    if (!shouldPoll) return;
    const controller = new AbortController();
    const deadline = performance.now() + POLL_DURATION;
    const nextCheck = window.setInterval(() => {
      if (!controller.signal.aborted && performance.now() < deadline) {
        void verify(AbortSignal.any([controller.signal, AbortSignal.timeout(15_000)]));
      }
    }, POLL_INTERVAL);
    const expiry = window.setTimeout(() => {
      setPollExpired(true);
      window.clearInterval(nextCheck);
      controller.abort();
    }, POLL_DURATION);

    return () => {
      controller.abort();
      window.clearInterval(nextCheck);
      window.clearTimeout(expiry);
    };
  }, [shouldPoll, verify]);

  useEffect(() => {
    if (outcome && result !== outcome) router.replace(`/payments/${id}/${outcome}`);
  }, [id, outcome, result, router]);

  async function prepare() {
    if (inFlight.current) return;
    inFlight.current = true;
    setBusy(true);
    setFailure(null);
    try {
      setUpdated(await api<Payment>(path, json("POST")));
      setPollExpired(false);
    } catch (requestError) {
      setFailure(requestError);
      setUpdated(null);
      setRevision((value) => value + 1);
    } finally {
      inFlight.current = false;
      setBusy(false);
    }
  }

  if (payment && outcome) return <PaymentOutcome payment={payment} outcome={outcome} />;

  const heading = shouldPoll ? "Checking your payment" : returnHeadings[result] ?? returnHeadings.pending;
  return <section className="payment-panel">
    <Link className="back-link" href={`/orders/${id}`}>← View order</Link>
    <h1>{heading}</h1>
    {loading && <p role="status">Loading your payment…</p>}
    <ErrorNotice error={error ?? failure} />
    {Boolean(error) && <button type="button" className="button secondary"
      onClick={() => setRevision((value) => value + 1)}>View saved payment status</button>}
    {payment && <>
      <p role="status" className="payment-state">{needsConfirmation ? "Confirming your order" : paymentLabels[payment.status]} · {money(payment.amount)}</p>
      {status === "NEW" && <div className="payment-actions">
        <p>Prepare a secure checkout link for this order.</p>
        <button type="button" className="button" disabled={busy} onClick={() => void prepare()}>{busy ? "Preparing…" : "Prepare secure checkout"}</button>
      </div>}
      {waitingForResult && <div className="payment-actions">
        {payment.checkout_url && <>
          <p>United Payment opens in a new tab. After completing payment, return to this FORMA tab for confirmation.</p>
          <a className="button" href={payment.checkout_url} target="_blank" rel="noopener noreferrer"
            onClick={() => setGatewayOpened(true)}>{gatewayOpened ? "Reopen secure checkout" : "Open secure checkout"} ↗</a>
        </>}
        {shouldPoll && !pollExpired && <p role="status">Keep this tab open. We’ll check your payment every few seconds.</p>}
        {shouldPoll && pollExpired && <p role="status">Automatic checks have paused. You can check again or return to your order later.</p>}
        {!shouldPoll && !payment.checkout_url && <p>Check with United Payment to recover the current status of your order.</p>}
        <button type="button" className="button secondary" disabled={busy} onClick={() => void verify()}>{busy ? "Checking…" : "Verify payment"}</button>
      </div>}
    </>}
  </section>;
}

const resultCopy: Record<Outcome, { title: string; message: string }> = {
  success: {
    title: "Payment successful",
    message: "United Payment verified your payment. Your order is confirmed.",
  },
  failure: {
    title: "Payment unsuccessful",
    message: "United Payment reported an unsuccessful payment. Your order was cancelled.",
  },
  cancel: {
    title: "Payment cancelled",
    message: "This payment was cancelled and your order will not be fulfilled.",
  },
};

function PaymentOutcome({ payment, outcome }: { payment: Payment; outcome: Outcome }) {
  const { title, message } = resultCopy[outcome];
  return <section className="payment-receipt" data-outcome={outcome} aria-labelledby="payment-result-heading">
    <span className="payment-result-icon" aria-hidden="true">{outcome === "success" ? "" : outcome === "cancel" ? "−" : "!"}</span>
    <h1 id="payment-result-heading">{title}</h1>
    <p className="payment-result-message">{message}</p>
    <dl className="payment-result-details">
      <div><dt>Order number</dt><dd>#{payment.order_id}</dd></div>
      <div><dt>{outcome === "success" ? "Paid amount" : "Order amount"}</dt><dd>{money(payment.amount)}</dd></div>
      {payment.transaction_reference && <div><dt>Transaction reference</dt><dd>{payment.transaction_reference}</dd></div>}
    </dl>
    <div className="payment-result-actions">
      <Link className="button" href={`/orders/${payment.order_id}`}>View order</Link>
      <Link className="button secondary" href="/products">Continue shopping</Link>
    </div>
  </section>;
}
