import { useMutation, useQueryClient } from "@tanstack/react-query";
import { type FormEvent, useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { api } from "../api";
import { explain } from "../help";
import { SelectorHelp, StoreList } from "./HowItWorks";
import { Notice } from "./ui";

export function AddProduct({ onClose }: { onClose: () => void }) {
  const [form, setForm] = useState({ url: "", name: "", target: "", selector: "" });
  const [more, setMore] = useState(false);
  const client = useQueryClient();
  const navigate = useNavigate();
  const add = useMutation({
    mutationFn: () => api<{ id: number }>("/products", "POST", form),
    onSuccess: ({ id }) => {
      client.invalidateQueries();
      onClose();
      navigate(`/products/${id}`);
    },
    onError: (error) => {
      if (/price|selector/i.test(error.message)) setMore(true);
    },
  });
  useEffect(() => {
    const close = (event: KeyboardEvent) => {
      if (event.key === "Escape") onClose();
    };
    window.addEventListener("keydown", close);
    return () => window.removeEventListener("keydown", close);
  }, [onClose]);
  const field = (
    key: keyof typeof form,
    label: string,
    hint: string,
    props: Record<string, unknown> = {},
  ) => (
    <label className="block">
      <span className="label">{label}</span>
      <input
        className="input"
        value={form[key]}
        onChange={(e) => setForm({ ...form, [key]: e.target.value })}
        {...props}
      />
      <span className="mt-1 block text-xs text-slate-500">{hint}</span>
    </label>
  );
  const submit = (event: FormEvent) => {
    event.preventDefault();
    add.mutate();
  };

  return (
    <div className="fixed inset-0 z-20 flex items-start justify-center overflow-y-auto bg-slate-900/50 p-4 sm:items-center">
      <form
        onSubmit={submit}
        role="dialog"
        aria-modal="true"
        aria-labelledby="add-title"
        className="card w-full max-w-lg space-y-4 p-6"
      >
        <h2 id="add-title" className="text-lg font-bold">
          Track a product
        </h2>
        {field("url", "1. Paste the product link", "The address of one product’s own page.", {
          type: "url",
          required: true,
          autoFocus: true,
          placeholder: "https://…",
        })}
        {field("target", "2. The price you want to pay (optional)", "Leave empty to hear about any drop.", {
          inputMode: "decimal",
          placeholder: "For example 2500",
        })}
        <button
          type="button"
          className="cursor-pointer text-sm font-semibold text-indigo-600"
          aria-expanded={more}
          onClick={() => setMore(!more)}
        >
          {more ? "− Fewer options" : "+ More options"}
        </button>
        {more && (
          <div className="space-y-3 rounded-xl bg-slate-50 p-4">
            {field("name", "Name", "Leave empty to use the store’s name for it.")}
            {field("selector", "Price selector", "Only needed if we cannot find the price ourselves.", {
              placeholder: ".price",
            })}
            <SelectorHelp />
          </div>
        )}
        {add.error && <Notice tone="error">{explain(add.error.message)}</Notice>}
        <StoreList />
        <div className="flex justify-end gap-2">
          <button type="button" className="btn btn-secondary" onClick={onClose}>
            Cancel
          </button>
          <button type="submit" className="btn btn-primary" disabled={add.isPending}>
            {add.isPending ? "Reading the page…" : "Start tracking"}
          </button>
        </div>
      </form>
    </div>
  );
}
