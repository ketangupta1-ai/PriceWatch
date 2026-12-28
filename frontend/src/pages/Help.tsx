import { useOutletContext } from "react-router-dom";
import { HowItWorks, SelectorHelp, StoreList } from "../components/HowItWorks";

const QUESTIONS = [
  [
    "Why did I not get an email?",
    "Confirm your email address first. Then we write only when the price falls, or reaches your price.",
  ],
  [
    "What does “Confirming a big drop” mean?",
    "The price fell by more than 40%. We read it once more, about five minutes later, so a page mistake does not send you a false alert.",
  ],
  [
    "What does “Out of stock” mean?",
    "The store says it cannot be bought right now. We keep checking and alert you only when it is available.",
  ],
  [
    "How often are prices checked?",
    "About once an hour. If a page keeps failing we try less often and email you once.",
  ],
];

export function HelpPage() {
  const { openAdd } = useOutletContext<{ openAdd: () => void }>();
  return (
    <>
      <h1 className="text-2xl font-bold">How it works</h1>
      <HowItWorks />
      <StoreList />
      <button type="button" className="btn btn-primary" onClick={openAdd}>
        + Add a product
      </button>
      <section className="card divide-y divide-slate-100 px-5">
        {QUESTIONS.map(([question, answer]) => (
          <details key={question} className="py-4">
            <summary className="cursor-pointer font-semibold">{question}</summary>
            <p className="mt-2 text-sm text-slate-600">{answer}</p>
          </details>
        ))}
        <details className="py-4">
          <summary className="cursor-pointer font-semibold">The price was not found. What now?</summary>
          <div className="mt-2">
            <SelectorHelp />
          </div>
        </details>
      </section>
    </>
  );
}
