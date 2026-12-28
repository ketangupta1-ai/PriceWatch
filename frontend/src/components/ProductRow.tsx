import { Link } from "react-router-dom";
import type { Product } from "../api";
import { money } from "../format";
import { ChangeBadge, ProductImage, Sparkline } from "./ui";

export function ProductRow({ product: p }: { product: Product }) {
  return (
    <li>
      <Link to={`/products/${p.id}`} className="group flex items-center gap-3 py-3">
        <ProductImage
          src={p.image_url}
          name={p.name}
          className="h-20 w-20 shrink-0 rounded-xl sm:h-28 sm:w-28"
        />
        <div className="min-w-0 flex-1">
          <div className="line-clamp-2 font-medium group-hover:text-indigo-700 sm:line-clamp-1">{p.name}</div>
          <div className="mt-1 flex flex-wrap items-center gap-2 text-xs text-slate-500">
            <ChangeBadge from={p.first_price} to={p.price} />
            {p.out_of_stock && (
              <span className="rounded-full bg-slate-200 px-2 py-0.5 font-semibold text-slate-700">
                Out of stock
              </span>
            )}
          </div>
        </div>
        <div className="hidden w-28 shrink-0 sm:block">
          <Sparkline values={p.trend} />
        </div>
        <div className="w-28 shrink-0 text-right">
          <div className="font-bold">{money(p.price, p.currency)}</div>
          {p.price < p.first_price && (
            <div className="text-xs text-slate-400 line-through">{money(p.first_price, p.currency)}</div>
          )}
        </div>
      </Link>
    </li>
  );
}
