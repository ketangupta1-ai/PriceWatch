import { STORES } from "../help";

const STEPS = [
  ["Paste a link", "Open the product in your browser, copy the address and paste it here."],
  ["Set your price", "Choose the price you would be happy to pay, or leave it empty to hear about any drop."],
  ["Wait for the email", "We check the price for you and write when it falls."],
];

export function HowItWorks() {
  return (
    <ol className="grid gap-4 text-left sm:grid-cols-3">
      {STEPS.map(([title, text], index) => (
        <li key={title} className="card p-5">
          <span className="flex h-8 w-8 items-center justify-center rounded-full bg-indigo-600 text-sm font-bold text-white">
            {index + 1}
          </span>
          <h3 className="mt-3 font-bold">{title}</h3>
          <p className="mt-1 text-sm text-slate-600">{text}</p>
        </li>
      ))}
    </ol>
  );
}

export function SelectorHelp() {
  return (
    <ol className="list-decimal space-y-1 pl-5 text-xs text-slate-600">
      <li>
        Open the product page, right-click the price and choose <strong>Inspect</strong>.
      </li>
      <li>
        Right-click the highlighted line, then <strong>Copy → Copy selector</strong>.
      </li>
      <li>Paste it here.</li>
    </ol>
  );
}

export function StoreList() {
  return (
    <p className="text-sm text-slate-500">
      Stores that worked when last checked: {STORES.join(", ")}. Amazon and Flipkart do not allow price
      tracking.
    </p>
  );
}
