import { describe, expect, it } from "vitest";
import { ago, money, percent, storeName } from "./format";
import { explain } from "./help";

describe("format", () => {
  it("formats rupees with Indian grouping", () => {
    expect(money(12345600, "INR")).toBe("₹1,23,456.00");
    expect(money(null, "INR")).toBe("–");
  });

  it("works out the change and the store name", () => {
    expect(percent(200, 150)).toBe(-25);
    expect(percent(0, 150)).toBe(0);
    expect(storeName("https://www.evelta.com/a")).toBe("evelta.com");
    expect(storeName("not a url")).toBe("");
  });

  it("describes how long ago", () => {
    expect(ago(new Date().toISOString())).toBe("just now");
    expect(ago(new Date(Date.now() - 3 * 3600_000).toISOString())).toBe("3 h ago");
  });

  it("turns server messages into advice", () => {
    expect(explain("could not find a price on this page")).toContain("More options");
    expect(explain("robots.txt does not allow scraping x")).toContain("does not allow");
    expect(explain("something odd")).toBe("Something odd");
  });
});
