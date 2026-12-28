export interface User {
  email: string;
  verified: boolean;
  email_configured: boolean;
}

export interface Product {
  id: number;
  name: string;
  url: string;
  image_url: string;
  currency: string;
  price: number;
  first_price: number;
  lowest: number;
  highest: number;
  target: number | null;
  trend: number[];
  last_checked_at: string;
  last_error: string;
  is_sample: boolean;
  selector: string;
  out_of_stock: boolean;
  confirming: number | null;
}

export interface AlertItem {
  id: number;
  product_id: number;
  name: string;
  currency: string;
  old: number | null;
  new: number;
  status: "sent" | "logged" | "failed";
  created_at: string;
}

export interface ProductDetail extends Product {
  // Absent until the server has been restarted on the version that sends them.
  description?: string;
  history: { at: string; price: number }[];
  alerts: AlertItem[];
}

export interface Overview {
  tracked: number;
  at_target: number;
  alerts_this_week: number;
  failing: number;
  savings: { currency: string; amount: number }[];
  recent_alerts: AlertItem[];
}

export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
  ) {
    super(message);
  }
}

export async function api<T = unknown>(path: string, method = "GET", body?: unknown): Promise<T> {
  const response = await fetch(`/api${path}`, {
    method,
    headers: {
      "X-Requested-With": "price-tracker",
      ...(body === undefined ? {} : { "Content-Type": "application/json" }),
    },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  if (response.status === 204) return undefined as T;
  const data = await response.json().catch(() => null);
  if (!response.ok) {
    const detail = data?.detail;
    const message = Array.isArray(detail)
      ? detail.map((d) => `${d.loc?.at(-1)}: ${d.msg}`).join(". ")
      : (detail ?? "Something went wrong.");
    throw new ApiError(message, response.status);
  }
  return data as T;
}
