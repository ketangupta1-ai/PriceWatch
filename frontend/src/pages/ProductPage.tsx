import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { lazy, Suspense, useState, type FormEvent } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { api, type ProductDetail } from "../api";
import { AlertList } from "../components/AlertList";
import { ChangeBadge, Notice, ProductImage, TargetBadge } from "../components/ui";
import { ago, money } from "../format";

const PriceChart = lazy(() => import("../components/PriceChart"));

export function ProductPage() {
  const { id } = useParams();
  const { data, error } = useQuery({ queryKey: ["product", id], queryFn: () => api<ProductDetail>(`/products/${id}`) });
  if (error) return <Notice tone="error">{error.message}</Notice>;
  if (!data) return <p className="text-slate-500">Loading…</p>;
  return <Detail key={data.id} product={data} />;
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
  const note = { sent: " Alert email sent.", logged: " Alert logged.", failed: " The alert email failed." }[check.data?.alert ?? ""] ?? "";

  return (
    <>
      <Link to="/products" className="text-sm text-slate-500 hover:text-indigo-700">← All products</Link>
      {failure && <Notice tone="error">{failure.message}</Notice>}
      {check.isSuccess && <Notice tone="success">Price checked.{note}</Notice>}
      {save.isSuccess && <Notice tone="success">Target saved.</Notice>}
      {p.last_error && <Notice tone="warn">Last check failed: {p.last_error}</Notice>}
      {p.is_sample && <Notice>This is made-up sample data for exploring the app.</Notice>}

      <section className="card flex flex-col gap-6 p-5 sm:flex-row">
        <ProductImage src={p.image_url} name={p.name} className="h-48 w-full shrink-0 rounded-xl sm:w-48" />
        <div className="min-w-0 flex-1 space-y-3">
          <h1 className="text-2xl font-bold">{p.name}</h1>
          <div className="flex flex-wrap items-center gap-3">
            <span className="text-4xl font-bold">{money(p.price, p.currency)}</span>
            <ChangeBadge from={p.first_price} to={p.price} />
            <TargetBadge price={p.price} target={p.target} currency={p.currency} />
          </div>
          <p className="text-sm text-slate-500">
            {p.is_sample ? "Sample data" : <>Checked {ago(p.last_checked_at)} · <a className="text-indigo-600 underline" href={p.url} target="_blank" rel="noopener noreferrer">Open product page</a></>}
          </p>
          <div className="flex flex-wrap gap-2">
            {!p.is_sample && <button className="btn btn-primary" disabled={check.isPending} onClick={() => check.mutate()}>{check.isPending ? "Checking…" : "Check now"}</button>}
            <button className="btn btn-danger" onClick={() => confirm("Remove this product and its history?") && remove.mutate()}>Remove</button>
          </div>
        </div>
      </section>

      <div className="grid grid-cols-3 gap-4">
        {([["Lowest", p.lowest], ["Highest", p.highest], ["First seen", p.first_price]] as const).map(([label, value]) => (
          <div key={label} className="card p-4">
            <div className="text-sm text-slate-500">{label}</div>
            <div className="text-lg font-bold sm:text-2xl">{money(value, p.currency)}</div>
          </div>
        ))}
      </div>

      <Suspense fallback={<div className="card h-80 animate-pulse" />}><PriceChart product={p} /></Suspense>

      <div className="grid gap-4 lg:grid-cols-3">
        <form onSubmit={submit} className="card space-y-3 p-5">
          <h2 className="font-bold">Target price</h2>
          <p className="text-sm text-slate-500">We email you when the price reaches it. Leave empty to be told about any drop.</p>
          <input className="input" inputMode="decimal" aria-label="Target price" value={target} onChange={(e) => setTarget(e.target.value)} />
          <button className="btn btn-secondary w-full" disabled={save.isPending}>Save</button>
        </form>
        <section className="card p-5 lg:col-span-2">
          <h2 className="font-bold">Alerts</h2>
          <AlertList alerts={p.alerts} />
        </section>
      </div>
    </>
  );
}
