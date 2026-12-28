import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import { App } from "../App";
import { fakeApi, show } from "../test/utils";
import { AuthPage, VerifyPage } from "./Auth";

describe("signing in", () => {
  it("sends the email and password", async () => {
    const calls = fakeApi({ "POST /api/auth/login": { ok: true } });
    show(<AuthPage mode="login" />);
    await userEvent.type(screen.getByLabelText("Email"), "me@example.com");
    await userEvent.type(screen.getByLabelText(/Password/), "correct-horse");
    await userEvent.click(screen.getByRole("button", { name: "Sign in" }));
    expect(calls[0].body).toEqual({ email: "me@example.com", password: "correct-horse" });
  });

  it("confirms an email only on a click", async () => {
    const calls = fakeApi({ "POST /api/auth/verify": { ok: true } });
    show(<VerifyPage />, { path: "/?token=abc" });
    expect(calls).toHaveLength(0);
    await userEvent.click(screen.getByRole("button", { name: "Confirm my email" }));
    expect(await screen.findByText(/Email confirmed/)).toBeTruthy();
  });
});

describe("the whole app", () => {
  it("shows the header and unverified notice to a signed-in user", async () => {
    fakeApi({
      "GET /api/auth/me": { email: "me@example.com", verified: false, email_configured: false },
      "GET /api/products": [],
      "GET /api/overview": { tracked: 0, savings: [], recent_alerts: [] },
    });
    show(<App />, { route: "*" });
    expect(await screen.findByText(/Confirm your email to receive alerts/)).toBeTruthy();
    await userEvent.click(screen.getByRole("button", { name: "+ Add product" }));
    expect(screen.getByRole("dialog")).toBeTruthy();
  });
});
