import { Link } from "react-router-dom";
import type { Product } from "../api";
import { ago, money } from "../format";
import { ChangeBadge, ProductImage, Sparkline, TargetBadge } from "./ui";

export function ProductCard({ product: p }: { product: Product }) {
  return (
    <Link to={`/products/${p.id}`} className="card group flex flex-col overflow-hidden transition hover:-translate-y-0.5 hover:shadow-lg">
      <ProductImage src={p.image_url} name={p.name} className="h-40" />
      <div className="flex flex-1 flex-col gap-3 p-4">
        <h3 className="line-clamp-2 min-h-12 font-semibold group-hover:text-indigo-700">{p.name}</h3>
        <div className="flex items-baseline justify-between">
          <span className="text-2xl font-bold">{money(p.price, p.currency)}</span>
          <ChangeBadge from={p.first_price} to={p.price} />
        </div>
        <Sparkline values={p.trend} />
        <div className="flex items-center justify-between text-xs text-slate-500">
          <TargetBadge price={p.price} target={p.target} currency={p.currency} />
          <span className="ml-auto">{p.is_sample ? "Sample data" : `Checked ${ago(p.last_checked_at)}`}</span>
        </div>
        {p.last_error && <p className="text-xs text-rose-600">Last check failed: {p.last_error}</p>}
      </div>
    </Link>
  );
}
