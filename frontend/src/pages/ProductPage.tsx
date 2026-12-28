import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { lazy, Suspense, useState, type FormEvent } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { api, type ProductDetail } from "../api";
import { AlertList } from "../components/AlertList";
import { SelectorHelp } from "../components/HowItWorks";
import { ChangeBadge, Notice, ProductImage, TargetBadge } from "../components/ui";
import { ago, money, percent, storeName } from "../format";
import { explain } from "../help";

const PriceChart = lazy(() => import("../components/PriceChart"));

export function ProductPage() {
  const { id } = useParams();
  const { data, error } = useQuery({ queryKey: ["product", id], queryFn: () => api<ProductDetail>(`/products/${id}`) });
  if (error) return <Notice tone="error">{error.message}</Notice>;
  if (!data) return <p className="text-slate-500">Loading…</p>;
  return <Detail key={data.id} product={data} />;
}

/** One sentence on whether this is a good moment to buy. */
function verdict(p: ProductDetail): string {
  if (p.out_of_stock) return "Out of stock right now. We will keep watching.";
  if (p.target !== null && p.price <= p.target) return "It has reached your price. A good time to buy.";
  if (p.lowest === p.highest) return "The price has not changed since you started tracking it.";
  if (p.price <= p.lowest) return "This is the lowest price we have seen.";
  return `${percent(p.lowest, p.price).toFixed(1)}% above the lowest price we have seen (${money(p.lowest, p.currency)}).`;
}

function Detail({ product: p }: { product: ProductDetail }) {
  const client = useQueryClient();
  const navigate = useNavigate();
  const [target, setTarget] = useState(p.target === null ? "" : (p.target / 100).toFixed(2));
  const refresh = () => client.invalidateQueries();
  const check = useMutation({ mutationFn: () => api<{ alert: string }>(`/products/${p.id}/check`, "POST"), onSettled: refresh });
  const save = useMutation({ mutationFn: () => api(`/products/${p.id}`, "PATCH", { target }), onSuccess: refresh });
  const remove = useMutation({
    mutationFn: () => api(`/products/${p.id}`, "DELETE"),
    onSuccess: () => { navigate("/products"); client.removeQueries({ queryKey: ["product", String(p.id)] }); refresh(); },
  });
  const failure = check.error ?? save.error ?? remove.error;
  const submit = (event: FormEvent) => { event.preventDefault(); save.mutate(); };
  const note = {
    sent: " Alert email sent.", logged: " Alert logged.", failed: " The alert email failed.",
    confirming: " That is a big drop, so we will read it once more before alerting you.",
    out_of_stock: " The store says it is out of stock.",
  }[check.data?.alert ?? ""] ?? "";

  return (
    <>
      <Link to="/products" className="text-sm text-slate-500 hover:text-indigo-700">← All products</Link>
      {failure && <Notice tone="error">{explain(failure.message)}</Notice>}
      {check.isSuccess && <Notice tone="success">Price checked.{note}</Notice>}
      {save.isSuccess && <Notice tone="success">Your price is saved.</Notice>}
      {p.last_error && <Notice tone="warn">{explain(p.last_error)}</Notice>}
      {p.out_of_stock && <Notice tone="warn">Out of stock at the store. The price shown is the last one you could buy it at.</Notice>}
      {p.confirming !== null && <Notice>Confirming a big drop to {money(p.confirming, p.currency)}. We will check again shortly.</Notice>}
      {p.is_sample && <Notice>This is made-up sample data for exploring the app.</Notice>}

      <section className="card grid grid-cols-1 overflow-hidden md:grid-cols-2">
        <ProductImage src={p.image_url} name={p.name} className="h-72 md:h-full md:min-h-96" />
        <div className="min-w-0 space-y-4 p-6">
          <div className="text-xs font-semibold tracking-wide text-slate-400 uppercase">{p.is_sample ? "Sample data" : storeName(p.url)}</div>
          <h1 className="text-2xl font-bold">{p.name}</h1>
          <div className="flex flex-wrap items-baseline gap-3">
            <span className="text-4xl font-bold">{money(p.price, p.currency)}</span>
            {p.price < p.first_price && <span className="text-lg text-slate-400 line-through">{money(p.first_price, p.currency)}</span>}
            <ChangeBadge from={p.first_price} to={p.price} />
            <TargetBadge price={p.price} target={p.target} currency={p.currency} />
          </div>
          <p className="rounded-xl bg-indigo-50 px-4 py-3 text-sm text-indigo-900">{verdict(p)}</p>
          {!p.is_sample && <p className="text-sm text-slate-500">Checked {ago(p.last_checked_at)}</p>}
          <div className="flex flex-wrap gap-2">
            {!p.is_sample && <a className="btn btn-primary" href={p.url} target="_blank" rel="noopener noreferrer">View at the store ↗</a>}
            {!p.is_sample && <button className="btn btn-secondary" disabled={check.isPending} onClick={() => check.mutate()}>{check.isPending ? "Checking…" : "Check now"}</button>}
            <button className="btn btn-danger" onClick={() => confirm("Remove this product and its history?") && remove.mutate()}>Remove</button>
          </div>
        </div>
      </section>

      <section className="card p-6">
        <h2 className="font-bold">About this product</h2>
        <p className="mt-2 max-w-3xl leading-relaxed whitespace-pre-line text-slate-700">
          {p.description || (p.is_sample ? "No description for this sample."
            : "No description yet. Press “Check now” to read it from the store. Some stores do not provide one.")}
        </p>
        {p.description && !p.is_sample && <p className="mt-2 text-xs text-slate-400">As written by {storeName(p.url)}.</p>}
      </section>

      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        {[["Lowest", money(p.lowest, p.currency)], ["Highest", money(p.highest, p.currency)],
          ["First seen", money(p.first_price, p.currency)],
          ["Tracking since", new Date(p.history[0]?.at ?? p.last_checked_at).toLocaleDateString(undefined, { day: "numeric", month: "short", year: "numeric" })],
        ].map(([label, value]) => (
          <div key={label} className="card p-4">
            <div className="text-sm text-slate-500">{label}</div>
            <div className="text-lg font-bold sm:text-2xl">{value}</div>
          </div>
        ))}
      </div>

      <Suspense fallback={<div className="card h-80 animate-pulse" />}><PriceChart product={p} /></Suspense>

      <div className="grid gap-4 lg:grid-cols-3">
        <form onSubmit={submit} className="card space-y-3 p-5">
          <h2 className="font-bold">Your price</h2>
          <p className="text-sm text-slate-500">We email you when the price reaches it. Leave empty to be told about any drop.</p>
          <div className="flex gap-2">
            {[5, 10, 20].map((off) => (
              <button key={off} type="button" className="btn btn-secondary flex-1 px-2" onClick={() => setTarget((Math.floor(p.price * (1 - off / 100) / 100)).toString())}>
                {off}% less
              </button>
            ))}
          </div>
          <input className="input" inputMode="decimal" aria-label="Your price" value={target} onChange={(e) => setTarget(e.target.value)} />
          <button className="btn btn-primary w-full" disabled={save.isPending}>Save</button>
        </form>
        <section className="card p-5 lg:col-span-2">
          <h2 className="font-bold">Alerts</h2>
          <AlertList alerts={p.alerts} />
        </section>
      </div>

      <EditDetails product={p} />
    </>
  );
}

function EditDetails({ product: p }: { product: ProductDetail }) {
  const client = useQueryClient();
  const [name, setName] = useState(p.name);
  const [selector, setSelector] = useState(p.selector);
  const save = useMutation({
    mutationFn: () => api(`/products/${p.id}`, "PATCH", p.is_sample ? { name } : { name, selector }),
    onSuccess: () => client.invalidateQueries(),
  });
  const submit = (event: FormEvent) => { event.preventDefault(); save.mutate(); };
  return (
    <details className="card p-5">
      <summary className="cursor-pointer font-bold">Edit name or fix the price reading</summary>
      <form onSubmit={submit} className="mt-4 max-w-lg space-y-3">
        <label className="block"><span className="label">Name</span>
          <input className="input" required maxLength={200} value={name} onChange={(e) => setName(e.target.value)} />
        </label>
        {!p.is_sample && (
          <>
            <label className="block"><span className="label">Price selector (leave empty to detect it)</span>
              <input className="input" maxLength={300} value={selector} onChange={(e) => setSelector(e.target.value)} />
            </label>
            <SelectorHelp />
          </>
        )}
        {save.error && <Notice tone="error">{explain(save.error.message)}</Notice>}
        {save.isSuccess && <Notice tone="success">Saved.</Notice>}
        <button className="btn btn-secondary" disabled={save.isPending}>{save.isPending ? "Saving…" : "Save changes"}</button>
      </form>
    </details>
  );
}
