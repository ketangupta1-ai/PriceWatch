import type { ReactNode } from "react";
import { money, percent } from "../format";

export function Notice({
  tone = "info",
  children,
}: {
  tone?: "info" | "error" | "success" | "warn";
  children: ReactNode;
}) {
  const tones = {
    info: "border-indigo-200 bg-indigo-50 text-indigo-800",
    error: "border-rose-200 bg-rose-50 text-rose-700",
    success: "border-emerald-200 bg-emerald-50 text-emerald-800",
    warn: "border-amber-200 bg-amber-50 text-amber-800",
  };
  return (
    <div role="status" className={`rounded-xl border px-4 py-3 text-sm ${tones[tone]}`}>
      {children}
    </div>
  );
}

export function ChangeBadge({ from, to }: { from: number; to: number }) {
  const change = percent(from, to);
  const tone =
    change < 0
      ? "bg-emerald-100 text-emerald-700"
      : change > 0
        ? "bg-rose-100 text-rose-700"
        : "bg-slate-100 text-slate-600";
  return (
    <span className={`rounded-full px-2 py-0.5 text-xs font-semibold ${tone}`}>
      {change < 0 ? "▼" : change > 0 ? "▲" : "•"} {Math.abs(change).toFixed(1)}%
    </span>
  );
}

export function Sparkline({ values }: { values: number[] }) {
  if (values.length < 2)
    return <div className="h-10 text-xs text-slate-400">Trend appears after the next check</div>;
  const low = Math.min(...values);
  const range = Math.max(...values) - low;
  const points = values
    .map((v, i) => `${(i / (values.length - 1)) * 100},${range ? 36 - ((v - low) / range) * 32 : 20}`)
    .join(" ");
  const falling = values[values.length - 1] <= values[0];
  return (
    <svg viewBox="0 0 100 40" preserveAspectRatio="none" className="h-10 w-full" aria-hidden="true">
      <polyline
        points={points}
        fill="none"
        stroke={falling ? "#059669" : "#e11d48"}
        strokeWidth="2"
        vectorEffect="non-scaling-stroke"
      />
    </svg>
  );
}

export function ProductImage({ src, name, className }: { src: string; name: string; className: string }) {
  return (
    <div className={`relative flex items-center justify-center overflow-hidden bg-slate-100 ${className}`}>
      <span className="text-3xl font-bold text-slate-300">{name.slice(0, 1).toUpperCase()}</span>
      {src && (
        <img
          src={src}
          alt=""
          referrerPolicy="no-referrer"
          loading="lazy"
          className="absolute inset-0 h-full w-full bg-white object-contain p-2"
          onError={(e) => (e.currentTarget.style.display = "none")}
        />
      )}
    </div>
  );
}

export function TargetBadge({
  price,
  target,
  currency,
}: {
  price: number;
  target: number | null;
  currency: string;
}) {
  if (target === null) return null;
  return price <= target ? (
    <span className="rounded-full bg-emerald-600 px-2 py-0.5 text-xs font-semibold text-white">
      At your price
    </span>
  ) : (
    <span className="rounded-full border border-slate-200 px-2 py-0.5 text-xs text-slate-500">
      Your price {money(target, currency)}
    </span>
  );
}
