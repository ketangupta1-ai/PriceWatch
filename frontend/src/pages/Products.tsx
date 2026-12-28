import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { api, type Product } from "../api";
import { ProductCard } from "../components/ProductCard";
import { Notice } from "../components/ui";
import { percent } from "../format";

const SORTS: Record<string, [string, (a: Product, b: Product) => number]> = {
  newest: ["Newest first", (a, b) => b.id - a.id],
  drop: ["Biggest drop", (a, b) => percent(a.first_price, a.price) - percent(b.first_price, b.price)],
  price: ["Price: low to high", (a, b) => a.price - b.price],
  name: ["Name", (a, b) => a.name.localeCompare(b.name)],
};
const FILTERS: Record<string, [string, (p: Product) => boolean]> = {
  all: ["All products", () => true],
  target: ["At your price", (p) => !p.out_of_stock && p.target !== null && p.price <= p.target],
  dropped: ["Price dropped", (p) => p.price < p.first_price],
  stock: ["Out of stock", (p) => p.out_of_stock],
  failing: ["Needs attention", (p) => p.last_error !== ""],
};

export function ProductsPage() {
  const { data, error } = useQuery({ queryKey: ["products"], queryFn: () => api<Product[]>("/products") });
  const [search, setSearch] = useState("");
  const [sort, setSort] = useState("newest");
  const [filter, setFilter] = useState("all");
  if (error) return <Notice tone="error">{error.message}</Notice>;
  if (!data) return <p className="text-slate-500">Loading…</p>;
  const shown = data
    .filter((p) => p.name.toLowerCase().includes(search.toLowerCase()) && FILTERS[filter][1](p))
    .sort(SORTS[sort][1]);
  const select = (label: string, value: string, set: (v: string) => void, options: Record<string, [string, unknown]>) => (
    <select aria-label={label} className="input sm:w-48" value={value} onChange={(e) => set(e.target.value)}>
      {Object.entries(options).map(([key, [text]]) => <option key={key} value={key}>{text}</option>)}
    </select>
  );

  return (
    <>
      <h1 className="text-2xl font-bold">Products <span className="text-slate-400">({shown.length})</span></h1>
      <div className="flex flex-col gap-3 sm:flex-row">
        <input className="input flex-1" type="search" placeholder="Search by name" aria-label="Search by name" value={search} onChange={(e) => setSearch(e.target.value)} />
        {select("Filter", filter, setFilter, FILTERS)}
        {select("Sort", sort, setSort, SORTS)}
      </div>
      {shown.length === 0
        ? <p className="py-12 text-center text-slate-500">{data.length ? "Nothing matches. Clear the search or choose “All products”." : "No products yet. Use “+ Add product” above."}</p>
        : <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">{shown.map((p) => <ProductCard key={p.id} product={p} />)}</div>}
    </>
  );
}
