import { describe, expect, it, vi } from "vitest";
import { api } from "./api";

describe("api", () => {
  it("sends the anti-forgery header", async () => {
    const fetch = vi.fn(async (_url: string, _init: RequestInit) => new Response("{}"));
    vi.stubGlobal("fetch", fetch);
    await api("/products", "POST", { url: "x" });
    expect(fetch.mock.calls[0][1].headers).toMatchObject({ "X-Requested-With": "price-tracker" });
  });

  it("turns validation errors into one message", async () => {
    const body = { detail: [{ loc: ["body", "email"], msg: "invalid" }] };
    vi.stubGlobal("fetch", async () => new Response(JSON.stringify(body), { status: 422 }));
    await expect(api("/auth/register", "POST", {})).rejects.toMatchObject({
      message: "email: invalid",
      status: 422,
    });
  });
});
