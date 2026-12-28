import { Link } from "react-router-dom";
import type { AlertItem } from "../api";
import { dateTime, money } from "../format";

const STATUS = { sent: "Email sent", logged: "Logged only", failed: "Email failed, retrying" };

export function AlertList({ alerts }: { alerts: AlertItem[] }) {
  if (!alerts.length) return <p className="py-6 text-center text-sm text-slate-500">No price drops yet.</p>;
  return (
    <ul className="divide-y divide-slate-100">
      {alerts.map((a) => (
        <li key={a.id} className="flex flex-wrap items-center justify-between gap-2 py-3">
          <div className="min-w-0">
            <Link to={`/products/${a.product_id}`} className="font-medium hover:text-indigo-700">
              {a.name}
            </Link>
            <div className="text-xs text-slate-500">
              {dateTime(a.created_at)} · {STATUS[a.status]}
            </div>
          </div>
          <div className="text-sm">
            {a.old !== null && a.old > a.new && (
              <span className="mr-2 text-slate-400 line-through">{money(a.old, a.currency)}</span>
            )}
            <span className="font-bold text-emerald-700">{money(a.new, a.currency)}</span>
          </div>
        </li>
      ))}
    </ul>
  );
}
