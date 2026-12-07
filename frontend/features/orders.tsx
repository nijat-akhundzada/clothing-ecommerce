"use client";

import Link from "next/link";
import { useCallback, useState } from "react";

import { Empty, ErrorNotice, Pagination } from "@/components/shop";
import { json, money, type Order, type OrderStatus, type Page } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { useResource } from "@/lib/use-resource";

const dateFormat = new Intl.DateTimeFormat("en-GB", { dateStyle: "medium", timeZone: "Asia/Baku" });
const statusLabels: Record<OrderStatus, string> = {
  PENDING: "Pending", CONFIRMED: "Confirmed", SHIPPED: "Shipped", DELIVERED: "Delivered", CANCELLED: "Cancelled",
};

function Status({ status }: { status: OrderStatus }) {
  return <span className="order-status" data-status={status}>{statusLabels[status]}</span>;
}

export function Orders() {
  const { api } = useAuth();
  const [page, setPage] = useState(1);
  const load = useCallback(() => api<Page<Order>>(`/orders/?page=${page}`), [api, page]);
  const { data, error, loading } = useResource(load);

  return (
    <>
      <h1>Your orders</h1>
      {loading && <p role="status">Loading orders…</p>}
      <ErrorNotice error={error} />
      {data?.results.length === 0 && <Empty>You haven’t placed an order yet.</Empty>}
      {data && (
        <>
          <ul className="line-list">
            {data.results.map((order) => (
              <li key={order.id}>
                <Link className="order-row" href={`/orders/${order.id}`}>
                  <div><h2>Order #{order.id}</h2><p className="muted">{dateFormat.format(new Date(order.created_at))}</p></div>
                  <Status status={order.status} />
                  <strong>{money(order.total)}</strong>
                  <span aria-hidden="true">→</span>
                </Link>
              </li>
            ))}
          </ul>
          <Pagination page={page} previous={data.previous} next={data.next} onChange={setPage} />
        </>
      )}
    </>
  );
}

export function OrderDetail({ id }: { id: string }) {
  const { api } = useAuth();
  const load = useCallback(() => api<Order>(`/orders/${encodeURIComponent(id)}/`), [api, id]);
  const { data, error, loading } = useResource(load);
  return (
    <>
      <Link className="back-link" href="/orders">← Your orders</Link>
      {loading && <p role="status">Loading order…</p>}
      <ErrorNotice error={error} />
      {data && <OrderInfo key={data.id} initial={data} />}
    </>
  );
}

function OrderInfo({ initial }: { initial: Order }) {
  const { api } = useAuth();
  const [order, setOrder] = useState(initial);
  const [error, setError] = useState<unknown>(null);
  const [pending, setPending] = useState(false);

  async function cancel() {
    if (pending) return;
    setError(null);
    setPending(true);
    try {
      setOrder(await api<Order>(`/orders/${order.id}/cancel/`, json("POST", {})));
    } catch (failure) {
      setError(failure);
    } finally {
      setPending(false);
    }
  }

  return (
    <>
      <div className="title-row"><h1>Order #{order.id}</h1><Status status={order.status} /></div>
      <p className="muted order-date">Placed {dateFormat.format(new Date(order.created_at))}</p>
      <div className="two-columns">
        <div>
          <h2>Items</h2>
          <ul className="line-list">
            {order.items.map((item) => (
              <li key={item.variant_id} className="receipt-line">
                <div><h3>{item.product_name}</h3><p className="muted variant-label">{item.color} · {item.size} · Qty {item.quantity}</p></div>
                <strong>{money(item.line_total)}</strong>
              </li>
            ))}
          </ul>
          <div className="summary-total"><strong>Order total</strong><strong>{money(order.total)}</strong></div>
        </div>
        <aside className="summary">
          <h2>Delivery details</h2>
          <p>{order.recipient_name}<br />{order.phone}</p>
          <p className="delivery-address">{order.address}</p>
          {order.payment_method === "united_payment" && (
            <p className="muted">
              Historical online payment · {order.payment_status === "APPROVED" ? "Paid" :
                order.payment_status === "CANCELLED" ? "Cancelled" :
                order.payment_status === "DECLINED" ? "Declined" :
                order.payment_status === "FAILED" ? "Failed" : "Unverified"}
            </p>
          )}
          {order.status === "PENDING" && order.payment_method === "offline" && (
            <button className="button secondary" disabled={pending} onClick={() => void cancel()}>
              {pending ? "Cancelling…" : "Cancel order"}
            </button>
          )}
          <ErrorNotice error={error} />
        </aside>
      </div>
    </>
  );
}
