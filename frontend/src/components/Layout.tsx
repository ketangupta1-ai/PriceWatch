import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Link, NavLink, Outlet } from "react-router-dom";
import { api, type User } from "../api";
import { AddProduct } from "./AddProduct";
import { Notice } from "./ui";

export function Logo() {
  return (
    <Link to="/" className="flex items-center gap-2 text-lg font-bold">
      <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-indigo-600">
        <svg
          viewBox="0 0 24 24"
          className="h-5 w-5"
          fill="none"
          stroke="white"
          strokeWidth="2.5"
          aria-hidden="true"
        >
          <path d="M4 7l6 6 3-3 7 7M20 11v6h-6" />
        </svg>
      </span>
      PriceWatch
    </Link>
  );
}

export function Layout({ user }: { user: User }) {
  const [adding, setAdding] = useState(false);
  const client = useQueryClient();
  const logout = useMutation({
    mutationFn: () => api("/auth/logout", "POST"),
    onSuccess: () => client.resetQueries(),
  });
  const resend = useMutation({ mutationFn: () => api("/auth/resend", "POST") });
  const tab = ({ isActive }: { isActive: boolean }) =>
    `rounded-lg px-3 py-1.5 text-sm font-medium ${isActive ? "bg-indigo-50 text-indigo-700" : "text-slate-600 hover:bg-slate-100"}`;

  return (
    <div className="min-h-screen">
      <header className="sticky top-0 z-10 border-b border-slate-200 bg-white/90 backdrop-blur">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center gap-x-4 gap-y-2 px-4 py-3">
          <Logo />
          <nav className="flex gap-1">
            <NavLink to="/" end className={tab}>
              Overview
            </NavLink>
            <NavLink to="/products" className={tab}>
              Products
            </NavLink>
            <NavLink to="/help" className={tab}>
              Help
            </NavLink>
          </nav>
          <div className="ml-auto flex items-center gap-3">
            <button type="button" className="btn btn-primary" onClick={() => setAdding(true)}>
              + Add product
            </button>
            <span className="hidden text-sm text-slate-500 md:inline">{user.email}</span>
            <button type="button" className="btn btn-secondary" onClick={() => logout.mutate()}>
              Sign out
            </button>
          </div>
        </div>
      </header>
      <main className="mx-auto max-w-6xl space-y-6 px-4 py-6">
        {!user.verified && (
          <Notice tone="warn">
            Confirm your email to receive alerts. We sent a link to {user.email}.{" "}
            {resend.isSuccess ? (
              <strong>Sent again.</strong>
            ) : (
              <button
                type="button"
                className="cursor-pointer font-semibold underline"
                onClick={() => resend.mutate()}
              >
                Send again
              </button>
            )}
            {resend.error && ` ${resend.error.message}`}
          </Notice>
        )}
        {!user.email_configured && (
          <Notice tone="warn">
            Email is not set up on the server, so links and alerts appear only in the server log.
          </Notice>
        )}
        <Outlet context={{ openAdd: () => setAdding(true) }} />
      </main>
      {adding && <AddProduct onClose={() => setAdding(false)} />}
    </div>
  );
}
