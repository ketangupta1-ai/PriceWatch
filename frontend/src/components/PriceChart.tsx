import { useState } from "react";
import {
  Area,
  AreaChart,
  CartesianGrid,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type { ProductDetail } from "../api";
import { dateTime, money } from "../format";

const RANGES = [
  ["7D", 7],
  ["30D", 30],
  ["90D", 90],
  ["All", 0],
] as const;

export default function PriceChart({ product }: { product: ProductDetail }) {
  const [days, setDays] = useState<number>(0);
  const since = days ? Date.now() - days * 86400000 : 0;
  const points = product.history.map((h) => ({ at: new Date(h.at).getTime(), price: h.price }));
  // Unchanged prices are saved once a day, so carry the line on to the latest check.
  const checked = new Date(product.last_checked_at).getTime();
  if (points.length && checked > points[points.length - 1].at)
    points.push({ at: checked, price: product.price });
  const data = points.filter((h) => h.at >= since);
  const values = [...data.map((d) => d.price), ...(product.target === null ? [] : [product.target])];
  const low = Math.min(...values);
  const high = Math.max(...values);
  const pad = (high - low) * 0.1 || high * 0.05;
  const day = (at: number) => new Date(at).toLocaleDateString(undefined, { day: "numeric", month: "short" });
  const span = data.length ? data[data.length - 1].at - data[0].at : 0;
  const tick = (at: number) =>
    span < 86400000 * 2
      ? new Date(at).toLocaleTimeString(undefined, { hour: "2-digit", minute: "2-digit" })
      : day(at);

  return (
    <section className="card p-5">
      <div className="mb-4 flex items-center justify-between">
        <h2 className="font-bold">Price history</h2>
        <div className="flex gap-1 rounded-lg bg-slate-100 p-1">
          {RANGES.map(([label, value]) => (
            <button
              type="button"
              key={label}
              onClick={() => setDays(value)}
              aria-pressed={days === value}
              className={`cursor-pointer rounded-md px-3 py-1 text-xs font-semibold ${days === value ? "bg-white text-indigo-700 shadow-sm" : "text-slate-500"}`}
            >
              {label}
            </button>
          ))}
        </div>
      </div>
      {data.length === 0 ? (
        <p className="py-20 text-center text-sm text-slate-500">No checks in this period.</p>
      ) : (
        <div className="h-72">
          <ResponsiveContainer width="100%" height="100%">
            <AreaChart data={data} margin={{ top: 8, right: 8, bottom: 0, left: 8 }}>
              <defs>
                <linearGradient id="fill" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="0%" stopColor="#4f46e5" stopOpacity={0.25} />
                  <stop offset="100%" stopColor="#4f46e5" stopOpacity={0} />
                </linearGradient>
              </defs>
              <CartesianGrid stroke="#e2e8f0" vertical={false} />
              <XAxis
                dataKey="at"
                type="number"
                scale="time"
                domain={["dataMin", "dataMax"]}
                tickFormatter={tick}
                tick={{ fontSize: 12, fill: "#64748b" }}
                minTickGap={40}
              />
              <YAxis
                width={80}
                domain={[Math.max(0, low - pad), high + pad]}
                tickFormatter={(v) => money(Math.round(v), product.currency)}
                tick={{ fontSize: 12, fill: "#64748b" }}
                axisLine={false}
                tickLine={false}
              />
              <Tooltip
                labelFormatter={(at) => dateTime(new Date(Number(at)).toISOString())}
                formatter={(v) => [money(Number(v), product.currency), "Price"]}
              />
              {product.target !== null && (
                <ReferenceLine
                  y={product.target}
                  stroke="#059669"
                  strokeDasharray="6 4"
                  label={{
                    value: `Your price ${money(product.target, product.currency)}`,
                    position: "insideTopRight",
                    fill: "#059669",
                    fontSize: 12,
                  }}
                />
              )}
              <Area
                type="stepAfter"
                dataKey="price"
                stroke="#4f46e5"
                strokeWidth={2}
                fill="url(#fill)"
                dot={data.length < 3}
                isAnimationActive={false}
              />
            </AreaChart>
          </ResponsiveContainer>
        </div>
      )}
    </section>
  );
}
