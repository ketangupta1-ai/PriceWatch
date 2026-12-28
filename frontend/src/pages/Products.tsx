import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { useOutletContext, useSearchParams } from "react-router-dom";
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
  const { openAdd } = useOutletContext<{ openAdd: () => void }>();
  const { data, error } = useQuery({ queryKey: ["products"], queryFn: () => api<Product[]>("/products") });
  const [search, setSearch] = useState("");
  const [sort, setSort] = useState("newest");
  const [params, setParams] = useSearchParams();
  const asked = params.get("show") ?? "";
  const filter = Object.hasOwn(FILTERS, asked) ? asked : "all";
  if (error) return <Notice tone="error">{error.message}</Notice>;
  if (!data) return <p className="text-slate-500">Loading…</p>;
  const shown = data
    .filter((p) => p.name.toLowerCase().includes(search.toLowerCase()) && FILTERS[filter][1](p))
    .sort(SORTS[sort][1]);

  return (
    <>
      <div>
        <h1 className="text-2xl font-bold">Products</h1>
        <p className="mt-1 text-slate-500">
          {shown.length === data.length
            ? `You are tracking ${data.length}.`
            : `Showing ${shown.length} of ${data.length}.`}
        </p>
      </div>

      <fieldset className="flex flex-wrap gap-2">
        <legend className="sr-only">Filter</legend>
        {Object.entries(FILTERS).map(([key, [text, matches]]) => (
          <button
            key={key}
            type="button"
            aria-pressed={filter === key}
            onClick={() => setParams(key === "all" ? {} : { show: key }, { replace: true })}
            className={`cursor-pointer rounded-full border px-4 py-1.5 text-sm font-medium transition ${filter === key ? "border-indigo-600 bg-indigo-600 text-white" : "border-slate-200 bg-white text-slate-600 hover:border-indigo-300"}`}
          >
            {text}{" "}
            <span className={filter === key ? "text-indigo-200" : "text-slate-400"}>
              {data.filter(matches).length}
            </span>
          </button>
        ))}
      </fieldset>

      <div className="flex flex-col gap-3 sm:flex-row">
        <input
          className="input flex-1"
          type="search"
          placeholder="Search by name"
          aria-label="Search by name"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
        />
        <select
          aria-label="Sort"
          className="input sm:w-48"
          value={sort}
          onChange={(e) => setSort(e.target.value)}
        >
          {Object.entries(SORTS).map(([key, [text]]) => (
            <option key={key} value={key}>
              {text}
            </option>
          ))}
        </select>
      </div>
      {shown.length === 0 ? (
        <div className="card py-12 text-center text-slate-500">
          <p>
            {data.length ? "Nothing matches. Clear the search or choose “All products”." : "No products yet."}
          </p>
          {!data.length && (
            <button type="button" className="btn btn-primary mt-4" onClick={openAdd}>
              + Add product
            </button>
          )}
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-5 md:grid-cols-2">
          {shown.map((p) => (
            <ProductCard key={p.id} product={p} />
          ))}
        </div>
      )}
    </>
  );
}
