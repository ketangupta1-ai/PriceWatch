import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render } from "@testing-library/react";
import type { ReactElement } from "react";
import { MemoryRouter, Outlet, Route, Routes } from "react-router-dom";
import { vi } from "vitest";
import type { Product } from "../api";

export const product = (extra: Partial<Product> = {}): Product => ({
  id: 1,
  name: "Widget",
  url: "https://www.shop.example/item",
  image_url: "",
  currency: "INR",
  price: 90000,
  first_price: 100000,
  lowest: 90000,
  highest: 100000,
  target: null,
  trend: [100000, 90000],
  last_checked_at: new Date().toISOString(),
  last_error: "",
  selector: "",
  out_of_stock: false,
  confirming: null,
  is_sample: false,
  ...extra,
});

/** Answer each "METHOD /api/path" with the given body; anything else is a 404. */
export function fakeApi(routes: Record<string, unknown>) {
  const calls: { key: string; body: unknown }[] = [];
  vi.stubGlobal("fetch", async (url: string, init: RequestInit = {}) => {
    const key = `${init.method ?? "GET"} ${url}`;
    calls.push({ key, body: init.body ? JSON.parse(init.body as string) : undefined });
    const found = key in routes;
    return new Response(JSON.stringify(found ? routes[key] : { detail: "Not found." }), {
      status: found ? 200 : 404,
    });
  });
  return calls;
}

export function show(element: ReactElement, { path = "/", route = "/", openAdd = () => {} } = {}) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={[path]}>
        <Routes>
          <Route element={<Outlet context={{ openAdd }} />}>
            <Route path={route} element={element} />
          </Route>
          <Route path="*" element={<p>elsewhere</p>} />
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>,
  );
}
