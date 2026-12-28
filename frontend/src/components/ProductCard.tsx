import { Link } from "react-router-dom";
import type { Product } from "../api";
import { ago, money, storeName } from "../format";
import { explain } from "../help";
import { ChangeBadge, ProductImage, Sparkline, TargetBadge } from "./ui";

export function ProductCard({ product: p }: { product: Product }) {
  const facts = [
    ["Lowest", money(p.lowest, p.currency)],
    ["Highest", money(p.highest, p.currency)],
    ["Your price", p.target === null ? "Any drop" : money(p.target, p.currency)],
  ];
  return (
    <Link
      to={`/products/${p.id}`}
      className="card group flex flex-col overflow-hidden transition hover:-translate-y-0.5 hover:border-indigo-300 hover:shadow-lg"
    >
      <ProductImage src={p.image_url} name={p.name} className="h-56 sm:h-64" />
      <div className="flex flex-1 flex-col gap-3 p-5">
        <div className="text-xs font-semibold tracking-wide text-slate-400 uppercase">
          {p.is_sample ? "Sample data" : storeName(p.url)}
        </div>
        <h3 className="line-clamp-2 min-h-12 text-base font-semibold group-hover:text-indigo-700">
          {p.name}
        </h3>
        <div className="flex flex-wrap items-baseline gap-2">
          <span className="text-3xl font-bold">{money(p.price, p.currency)}</span>
          {p.price < p.first_price && (
            <span className="text-sm text-slate-400 line-through">{money(p.first_price, p.currency)}</span>
          )}
          <ChangeBadge from={p.first_price} to={p.price} />
          {p.out_of_stock ? (
            <span className="rounded-full bg-slate-200 px-2 py-0.5 text-xs font-semibold text-slate-700">
              Out of stock
            </span>
          ) : (
            p.target !== null &&
            p.price <= p.target && <TargetBadge price={p.price} target={p.target} currency={p.currency} />
          )}
        </div>
        <Sparkline values={p.trend} />
        <dl className="grid grid-cols-3 gap-2 rounded-xl bg-slate-50 p-3 text-center">
          {facts.map(([label, value]) => (
            <div key={label} className="min-w-0">
              <dt className="text-xs text-slate-500">{label}</dt>
              <dd className="text-sm font-semibold break-words">{value}</dd>
            </div>
          ))}
        </dl>
        {p.last_error && <p className="text-xs text-rose-600">{explain(p.last_error)}</p>}
        <div className="mt-auto flex items-center justify-between text-xs text-slate-500">
          <span>{p.is_sample ? "Not checked" : `Checked ${ago(p.last_checked_at)}`}</span>
          <span className="font-semibold text-indigo-600">View details →</span>
        </div>
      </div>
    </Link>
  );
}
