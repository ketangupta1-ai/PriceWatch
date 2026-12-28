import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { useNavigate } from "react-router-dom";
import { api } from "../api";
import { Notice } from "./ui";

export function AddProduct({ onClose }: { onClose: () => void }) {
  const [form, setForm] = useState({ url: "", name: "", target: "" });
  const client = useQueryClient();
  const navigate = useNavigate();
  const add = useMutation({
    mutationFn: () => api<{ id: number }>("/products", "POST", form),
    onSuccess: ({ id }) => { client.invalidateQueries(); onClose(); navigate(`/products/${id}`); },
  });
  const field = (key: keyof typeof form, label: string, props: Record<string, unknown> = {}) => (
    <label className="block">
      <span className="label">{label}</span>
      <input className="input" value={form[key]} onChange={(e) => setForm({ ...form, [key]: e.target.value })} {...props} />
    </label>
  );
  const submit = (event: FormEvent) => { event.preventDefault(); add.mutate(); };

  return (
    <div className="fixed inset-0 z-20 flex items-center justify-center bg-slate-900/50 p-4"
      onKeyDown={(e) => e.key === "Escape" && onClose()}>
      <form onSubmit={submit} role="dialog" aria-modal="true" aria-labelledby="add-title" className="card w-full max-w-lg space-y-4 p-6">
        <h2 id="add-title" className="text-lg font-bold">Track a product</h2>
        {field("url", "Product page URL", { type: "url", required: true, autoFocus: true, placeholder: "https://…" })}
        <div className="grid gap-4 sm:grid-cols-2">
          {field("name", "Name (optional)")}
          {field("target", "Target price (optional)", { inputMode: "decimal" })}
        </div>
        {add.error && <Notice tone="error">{add.error.message}</Notice>}
        <div className="flex justify-end gap-2">
          <button type="button" className="btn btn-secondary" onClick={onClose}>Cancel</button>
          <button className="btn btn-primary" disabled={add.isPending}>{add.isPending ? "Reading the page…" : "Start tracking"}</button>
        </div>
      </form>
    </div>
  );
}
