import { useQuery } from "@tanstack/react-query";
import { Link, useOutletContext } from "react-router-dom";
import { api, type Overview, type Product } from "../api";
import { AlertList } from "../components/AlertList";
import { HowItWorks, StoreList } from "../components/HowItWorks";
import { ProductRow } from "../components/ProductRow";
import { Notice, ProductImage } from "../components/ui";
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
      <div className="mx-auto max-w-3xl space-y-6 py-6 text-center">
        <h1 className="text-3xl font-bold">Track your first product</h1>
        <p className="text-slate-600">Three steps, and you can stop checking prices yourself.</p>
        <HowItWorks />
        <button type="button" className="btn btn-primary px-6 py-3 text-base" onClick={openAdd}>
          + Add your first product
        </button>
        <StoreList />
      </div>
    );
  }
  const savings = o.savings.map((s) => money(s.amount, s.currency)).join(" + ") || "–";
  const ready = products.data.filter((p) => !p.out_of_stock && p.target !== null && p.price <= p.target);
  const drops = products.data
    .filter((p) => p.price < p.first_price)
    .sort((a, b) => percent(a.first_price, a.price) - percent(b.first_price, b.price))
    .slice(0, 6);
  const stats = [
    {
      label: "Products tracked",
      value: o.tracked,
      hint: o.failing ? `${o.failing} need your attention` : "All up to date",
      to: o.failing ? "/products?show=failing" : "/products",
      tone: "bg-indigo-100 text-indigo-600",
      icon: "M4 7h16M4 12h16M4 17h10",
    },
    {
      label: "At your price",
      value: o.at_target,
      hint: o.at_target ? "Good time to buy" : "None yet",
      to: "/products?show=target",
      tone: "bg-emerald-100 text-emerald-600",
      icon: "M5 13l4 4L19 7",
    },
    {
      label: "Alerts this week",
      value: o.alerts_this_week,
      hint: "Last 7 days",
      to: null,
      tone: "bg-amber-100 text-amber-600",
      icon: "M6 16V11a6 6 0 1112 0v5l2 2H4l2-2zM10 21h4",
    },
    {
      label: "Price drops",
      value: savings,
      hint: "Below first seen price",
      to: "/products?show=dropped",
      tone: "bg-violet-100 text-violet-600",
      icon: "M4 7l6 6 3-3 7 7M20 11v6h-6",
    },
  ];
  const summary = ready.length
    ? `${ready.length} ${ready.length === 1 ? "product is" : "products are"} at your price.`
    : drops.length
      ? "Some prices have fallen since you started tracking them."
      : "No price has fallen yet. We will keep watching.";

  return (
    <>
      <div>
        <h1 className="text-2xl font-bold">Overview</h1>
        <p className="mt-1 text-slate-500">{summary}</p>
      </div>

      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        {stats.map(({ label, value, hint, to, tone, icon }) => {
          const body = (
            <>
              <span className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-xl ${tone}`}>
                <svg
                  viewBox="0 0 24 24"
                  className="h-5 w-5"
                  fill="none"
                  stroke="currentColor"
                  strokeWidth="2.2"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  aria-hidden="true"
                >
                  <path d={icon} />
                </svg>
              </span>
              <div className="min-w-0">
                <div className="text-sm text-slate-500">{label}</div>
                <div className="text-xl font-bold break-words">{value}</div>
                <div className="text-xs text-slate-400">{hint}</div>
              </div>
            </>
          );
          const style = "card flex flex-col items-start gap-3 p-4 sm:flex-row";
          return to ? (
            <Link
              key={label}
              to={to}
              className={`${style} transition hover:border-indigo-300 hover:shadow-md`}
            >
              {body}
            </Link>
          ) : (
            <div key={label} className={style}>
              {body}
            </div>
          );
        })}
      </div>

      {ready.length > 0 && (
        <section className="rounded-2xl border border-emerald-200 bg-emerald-50 p-4">
          <h2 className="font-bold text-emerald-900">Ready to buy</h2>
          <div className="mt-3 grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">
            {ready.slice(0, 6).map((p) => (
              <Link
                key={p.id}
                to={`/products/${p.id}`}
                className="flex items-center gap-3 rounded-xl bg-white p-3 shadow-sm transition hover:shadow-md"
              >
                <ProductImage src={p.image_url} name={p.name} className="h-24 w-24 shrink-0 rounded-lg" />
                <div className="min-w-0">
                  <div className="truncate text-sm font-medium">{p.name}</div>
                  <div className="font-bold text-emerald-700">{money(p.price, p.currency)}</div>
                </div>
              </Link>
            ))}
          </div>
        </section>
      )}

      <div className="grid grid-cols-1 items-start gap-4 lg:grid-cols-3">
        <section className="card p-5 lg:col-span-2">
          <div className="flex items-center justify-between">
            <h2 className="font-bold">Biggest drops</h2>
            <Link to="/products" className="text-sm font-semibold text-indigo-600">
              View all →
            </Link>
          </div>
          {drops.length === 0 ? (
            <p className="py-6 text-center text-sm text-slate-500">No price has fallen yet.</p>
          ) : (
            <ul className="mt-2 divide-y divide-slate-100">
              {drops.map((p) => (
                <ProductRow key={p.id} product={p} />
              ))}
            </ul>
          )}
        </section>
        <section className="card p-5">
          <h2 className="font-bold">Recent alerts</h2>
          <AlertList alerts={o.recent_alerts} />
        </section>
      </div>
    </>
  );
}
