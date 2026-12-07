const baseUrl = (process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000/api/v1").replace(/\/$/, "");

export type User = { id: number; username: string; email: string };
export type Tokens = { access: string; refresh: string };
export type Page<T> = { count: number; next: string | null; previous: string | null; results: T[] };
export type Category = { id: number; name: string; slug: string; is_featured: boolean; collection_message: string };
export type Variant = { id: number; size: string; color: string; unit_price: string; available: boolean };
export type Product = {
  id: number;
  name: string;
  slug: string;
  description: string;
  image_url: string | null;
  currency: "AZN";
  category: Category;
  variants: Variant[];
  images: { id: number; url: string; alt_text: string }[];
  is_featured: boolean;
};
export type Line = {
  variant_id: number;
  product_name: string;
  size: string;
  color: string;
  quantity: number;
  unit_price: string;
  line_total: string;
};
export type Cart = { items: (Line & { available: boolean; image_url: string | null })[]; total: string; currency: "AZN" };
export type Recipient = { recipient_name: string; phone: string; address: string };
export type OrderStatus = "PENDING" | "CONFIRMED" | "SHIPPED" | "DELIVERED" | "CANCELLED";
export type Order = Recipient & {
  id: number;
  status: OrderStatus;
  payment_method: "offline" | "united_payment";
  payment_status: PaymentStatus | null;
  total: string;
  currency: "AZN";
  created_at: string;
  items: Line[];
};
export type PaymentStatus = "NEW" | "STARTING" | "PENDING" | "UNKNOWN" | "APPROVED" | "DECLINED" | "CANCELLED" | "FAILED";
export type Payment = {
  order_id: number;
  order_status: OrderStatus;
  status: PaymentStatus;
  transaction_reference: string | null;
  checkout_url: string | null;
  amount: string;
  currency: "AZN";
};
export type Credentials = { username: string; password: string; email?: string };

export class ApiError extends Error {
  constructor(
    readonly status: number,
    readonly code: string,
    message: string,
    readonly fields?: Record<string, string[]>,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

export async function request<T>(path: string, options: RequestInit = {}, access?: string): Promise<T> {
  const headers = new Headers(options.headers);
  if (options.body) headers.set("Content-Type", "application/json");
  if (access) headers.set("Authorization", `Bearer ${access}`);
  const response = await fetch(`${baseUrl}${path}`, {
    ...options,
    headers,
    cache: "no-store",
    signal: options.signal ?? AbortSignal.timeout(15000),
  }).catch(() => {
    throw new ApiError(0, "network_error", "Could not connect to the shop. Check your connection and try again.");
  });
  if (!response.ok) {
    const error = await response.json().catch(() => null);
    throw new ApiError(
      response.status, error?.code ?? "request_error",
      error?.detail ?? "The shop could not complete the request.", error?.fields,
    );
  }
  if (response.status === 204) return undefined as T;
  return response.json().catch(() => {
    throw new ApiError(0, "invalid_response", "The shop returned an unreadable response.");
  });
}

export const json = (method: string, body?: object): RequestInit => ({
  method, body: body === undefined ? undefined : JSON.stringify(body),
});

export function money(value: string) {
  const [whole, fractional = ""] = value.split(".");
  return `${whole.replace(/\B(?=(\d{3})+(?!\d))/g, ",")}.${fractional.padEnd(2, "0")} AZN`;
}

export function errorMessage(error: unknown): string {
  if (!(error instanceof ApiError)) return "Something went wrong. Please try again.";
  if (error.fields) {
    const messages = Object.entries(error.fields).flatMap(([field, details]) =>
      (Array.isArray(details) ? details : [details]).map((detail) => `${field.replaceAll("_", " ")} · ${detail}`),
    );
    if (messages.length) return messages.join(" ");
  }
  return error.message;
}
