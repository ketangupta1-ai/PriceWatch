import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { AddProduct } from "../components/AddProduct";
import { TargetForm } from "../components/TargetForm";
import { fakeApi, product, show } from "../test/utils";
import { HelpPage } from "./Help";
import { OverviewPage } from "./Overview";
import { ProductPage } from "./ProductPage";
import { ProductsPage } from "./Products";

const overview = {
  tracked: 1,
  at_target: 1,
  alerts_this_week: 0,
  failing: 0,
  savings: [],
  recent_alerts: [],
};

describe("Products page", () => {
  it("shows cards and filters them", async () => {
    fakeApi({
      "GET /api/products": [product(), product({ id: 2, name: "Gadget", out_of_stock: true })],
    });
    show(<ProductsPage />);
    expect(await screen.findByText("You are tracking 2.")).toBeTruthy();
    await userEvent.click(screen.getByRole("button", { name: /Out of stock/ }));
    expect(screen.getByText("Showing 1 of 2.")).toBeTruthy();
    expect(screen.queryByText("Widget")).toBeNull();
  });
});

describe("Overview page", () => {
  it("lists what is ready to buy", async () => {
    fakeApi({ "GET /api/overview": overview, "GET /api/products": [product({ target: 90000 })] });
    show(<OverviewPage />);
    expect(await screen.findByText("Ready to buy")).toBeTruthy();
  });

  it("guides a new user", async () => {
    const openAdd = vi.fn();
    fakeApi({ "GET /api/overview": { ...overview, tracked: 0 }, "GET /api/products": [] });
    show(<OverviewPage />, { openAdd });
    await userEvent.click(await screen.findByRole("button", { name: "+ Add your first product" }));
    expect(openAdd).toHaveBeenCalled();
  });
});

describe("Product page", () => {
  it("shows the description and a verdict", async () => {
    const detail = { ...product(), description: "A fine widget.", history: [], alerts: [] };
    fakeApi({ "GET /api/products/1": detail });
    show(<ProductPage />, { path: "/products/1", route: "/products/:id" });
    expect(await screen.findByText("A fine widget.")).toBeTruthy();
    expect(screen.getByText("This is the lowest price we have seen.")).toBeTruthy();
  });
});

describe("Adding and editing", () => {
  it("opens more options when the price is not found", async () => {
    vi.stubGlobal(
      "fetch",
      async () =>
        new Response(JSON.stringify({ detail: "could not find a price on this page" }), { status: 422 }),
    );
    show(<AddProduct onClose={() => {}} />);
    await userEvent.type(screen.getByLabelText(/Paste the product link/), "https://shop.example/x");
    await userEvent.click(screen.getByRole("button", { name: "Start tracking" }));
    expect(await screen.findByLabelText(/Price selector/)).toBeTruthy();
  });

  it("fills the price from a shortcut", async () => {
    const onSave = vi.fn();
    show(<TargetForm price={100000} target={null} pending={false} onSave={onSave} />);
    await userEvent.click(screen.getByRole("button", { name: "10% less" }));
    await userEvent.click(screen.getByRole("button", { name: "Save" }));
    expect(onSave).toHaveBeenCalledWith("900");
  });

  it("explains how the app works", () => {
    show(<HelpPage />);
    expect(screen.getByText("How it works")).toBeTruthy();
  });
});
