// Stores that allowed product pages when last checked (see README).
export const STORES = [
  "mdcomputers.in",
  "vedantcomputers.com",
  "theitdepot.com",
  "evelta.com",
  "electronicscomp.com",
];

/** Turn a technical message from the server into something a person can act on. */
export function explain(message: string): string {
  if (/robots\.txt|refuses access/i.test(message))
    return "This store does not allow automatic price checks, so we cannot track it.";
  if (/invalid CSS selector/i.test(message))
    return "That price selector is not written correctly. Copy it again, or leave it empty.";
  if (/matched nothing/i.test(message))
    return "The price selector did not match anything on the page. Copy it again, or leave it empty.";
  if (/could not find a price|no price found/i.test(message))
    return "We could not find the price on this page. Add a price selector under “More options”.";
  if (/could not connect/i.test(message))
    return "We could not reach the store. Check the link and try again.";
  if (/HTTP 404/.test(message)) return "That page does not exist any more. Check the link.";
  if (/HTTP (403|429)/.test(message)) return "The store turned our request away. Try again later.";
  return message.charAt(0).toUpperCase() + message.slice(1);
}
