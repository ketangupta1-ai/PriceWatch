import { useQuery } from "@tanstack/react-query";
import { Link, useOutletContext } from "react-router-dom";
import { api, type Overview, type Product } from "../api";
import { AlertList } from "../components/AlertList";
import { ProductCard } from "../components/ProductCard";
import { Notice } from "../components/ui";
import { money, percent } from "../format";

export function OverviewPage() {
  const { openAdd } = useOutletContext<{ openAdd: () => void }>();
  const overview = useQuery({ queryKey: ["overview"], queryFn: () => api<Overview>("/overview") });
  const products = useQuery({ queryKey: ["products"], queryFn: () => api<Product[]>("/products") });
  const error = overview.error ?? products.error;
  if (error) return <Notice tone="error">{error.message}</Notice>;
  if (!overview.data || !products.data) return <p className="text-slate-500">Loading…</p>;
  const o = overview.data;

  if (o.tracked === 0) {
    return (
      <div className="card mx-auto max-w-xl p-10 text-center">
        <h1 className="text-2xl font-bold">Track your first product</h1>
        <p className="mt-2 text-slate-600">Paste a product page link. We check the price for you and email you when it drops.</p>
        <button className="btn btn-primary mt-6" onClick={openAdd}>+ Add product</button>
        <p className="mt-4 text-xs text-slate-500">Want to try it safely? Use a book page from books.toscrape.com.</p>
      </div>
    );
  }
  const savings = o.savings.map((s) => money(s.amount, s.currency)).join(" + ") || "–";
  const stats = [
    ["Products tracked", o.tracked, o.failing ? `${o.failing} failing to update` : "All updating"],
    ["At target price", o.at_target, "Ready to buy"],
    ["Price drop alerts", o.alerts_this_week, "Last 7 days"],
    ["Cheaper than first seen", savings, "Total difference"],
  ];
  const drops = [...products.data].sort((a, b) => percent(a.first_price, a.price) - percent(b.first_price, b.price)).slice(0, 3);

  return (
    <>
      <h1 className="text-2xl font-bold">Overview</h1>
      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        {stats.map(([label, value, hint]) => (
          <div key={label} className="card p-5">
            <div className="text-sm text-slate-500">{label}</div>
            <div className="mt-1 text-2xl font-bold break-words">{value}</div>
            <div className="mt-1 text-xs text-slate-400">{hint}</div>
          </div>
        ))}
      </div>
      <section>
        <div className="mb-3 flex items-center justify-between">
          <h2 className="font-bold">Biggest drops</h2>
          <Link to="/products" className="text-sm font-semibold text-indigo-600">View all →</Link>
        </div>
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">{drops.map((p) => <ProductCard key={p.id} product={p} />)}</div>
      </section>
      <section className="card p-5">
        <h2 className="font-bold">Recent alerts</h2>
        <AlertList alerts={o.recent_alerts} />
      </section>
    </>
  );
}
