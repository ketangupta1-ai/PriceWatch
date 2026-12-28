import { useMutation, useQueryClient } from "@tanstack/react-query";
import { type FormEvent, useState } from "react";
import { api, type ProductDetail } from "../api";
import { explain } from "../help";
import { SelectorHelp } from "./HowItWorks";
import { Notice } from "./ui";

export function EditDetails({ product: p }: { product: ProductDetail }) {
  const client = useQueryClient();
  const [name, setName] = useState(p.name);
  const [selector, setSelector] = useState(p.selector);
  const save = useMutation({
    mutationFn: () => api(`/products/${p.id}`, "PATCH", p.is_sample ? { name } : { name, selector }),
    onSuccess: () => client.invalidateQueries(),
  });
  const submit = (event: FormEvent) => {
    event.preventDefault();
    save.mutate();
  };
  return (
    <details className="card p-5">
      <summary className="cursor-pointer font-bold">Edit name or fix the price reading</summary>
      <form onSubmit={submit} className="mt-4 max-w-lg space-y-3">
        <label className="block">
          <span className="label">Name</span>
          <input
            className="input"
            required
            maxLength={200}
            value={name}
            onChange={(e) => setName(e.target.value)}
          />
        </label>
        {!p.is_sample && (
          <>
            <label className="block">
              <span className="label">Price selector (leave empty to detect it)</span>
              <input
                className="input"
                maxLength={300}
                value={selector}
                onChange={(e) => setSelector(e.target.value)}
              />
            </label>
            <SelectorHelp />
          </>
        )}
        {save.error && <Notice tone="error">{explain(save.error.message)}</Notice>}
        {save.isSuccess && <Notice tone="success">Saved.</Notice>}
        <button type="submit" className="btn btn-secondary" disabled={save.isPending}>
          {save.isPending ? "Saving…" : "Save changes"}
        </button>
      </form>
    </details>
  );
}
