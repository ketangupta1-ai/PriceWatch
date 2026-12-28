import { type FormEvent, useState } from "react";

interface Props {
  price: number;
  target: number | null;
  pending: boolean;
  onSave: (value: string) => void;
}

export function TargetForm({ price, target, pending, onSave }: Props) {
  const [value, setValue] = useState(target === null ? "" : (target / 100).toFixed(2));
  const submit = (event: FormEvent) => {
    event.preventDefault();
    onSave(value);
  };
  return (
    <form onSubmit={submit} className="card space-y-3 p-5">
      <h2 className="font-bold">Your price</h2>
      <p className="text-sm text-slate-500">
        We email you when the price reaches it. Leave empty to be told about any drop.
      </p>
      <div className="flex gap-2">
        {[5, 10, 20].map((off) => (
          <button
            key={off}
            type="button"
            className="btn btn-secondary flex-1 px-2"
            onClick={() => setValue(Math.floor((price * (1 - off / 100)) / 100).toString())}
          >
            {off}% less
          </button>
        ))}
      </div>
      <input
        className="input"
        inputMode="decimal"
        aria-label="Your price"
        value={value}
        onChange={(e) => setValue(e.target.value)}
      />
      <button type="submit" className="btn btn-primary w-full" disabled={pending}>
        Save
      </button>
    </form>
  );
}
