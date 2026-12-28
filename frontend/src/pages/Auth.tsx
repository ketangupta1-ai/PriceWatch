import { useMutation, useQueryClient } from "@tanstack/react-query";
import { type FormEvent, type ReactNode, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { api } from "../api";
import { Logo } from "../components/Layout";
import { Notice } from "../components/ui";

function Shell({ title, children }: { title: string; children: ReactNode }) {
  return (
    <div className="grid min-h-screen lg:grid-cols-2">
      <aside className="hidden flex-col justify-center bg-gradient-to-br from-indigo-700 to-violet-600 p-16 text-white lg:flex">
        <h2 className="text-4xl leading-tight font-bold">
          Stop checking prices.
          <br />
          Let them come to you.
        </h2>
        <ul className="mt-8 space-y-3 text-indigo-100">
          <li>✓ Automatic price checks</li>
          <li>✓ History charts for every product</li>
          <li>✓ Email the moment your target is hit</li>
        </ul>
      </aside>
      <main className="flex items-center justify-center p-6">
        <div className="w-full max-w-sm space-y-5">
          <Logo />
          <h1 className="text-2xl font-bold">{title}</h1>
          {children}
        </div>
      </main>
    </div>
  );
}

type Mode = "login" | "register" | "forgot" | "reset";
const TITLES = {
  login: "Sign in",
  register: "Create your account",
  forgot: "Reset your password",
  reset: "Choose a new password",
};
const BUTTONS = {
  login: "Sign in",
  register: "Create account",
  forgot: "Email me a link",
  reset: "Save password",
};

export function AuthPage({ mode }: { mode: Mode }) {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [params] = useSearchParams();
  const client = useQueryClient();
  const submit = useMutation({
    mutationFn: () =>
      api(
        `/auth/${mode}`,
        "POST",
        mode === "forgot"
          ? { email }
          : mode === "reset"
            ? { token: params.get("token") ?? "", password }
            : { email, password },
      ),
    onSuccess: () => {
      if (mode === "login" || mode === "register") client.resetQueries();
    },
  });
  const onSubmit = (event: FormEvent) => {
    event.preventDefault();
    submit.mutate();
  };

  return (
    <Shell title={TITLES[mode]} key={mode}>
      {submit.isSuccess && mode === "forgot" && (
        <Notice tone="success">If that account exists, a reset link is on its way.</Notice>
      )}
      {submit.isSuccess && mode === "reset" && (
        <Notice tone="success">
          Password changed.{" "}
          <Link className="underline" to="/login">
            Sign in
          </Link>
        </Notice>
      )}
      {submit.error && <Notice tone="error">{submit.error.message}</Notice>}
      <form onSubmit={onSubmit} className="space-y-4">
        {mode !== "reset" && (
          <label className="block">
            <span className="label">Email</span>
            <input
              className="input"
              type="email"
              required
              autoComplete="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
            />
          </label>
        )}
        {mode !== "forgot" && (
          <label className="block">
            <span className="label">Password</span>
            <input
              className="input"
              type="password"
              required
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              minLength={mode === "login" ? 1 : 10}
              autoComplete={mode === "login" ? "current-password" : "new-password"}
            />
            {mode !== "login" && <span className="text-xs text-slate-500">At least 10 characters.</span>}
          </label>
        )}
        <button type="submit" className="btn btn-primary w-full" disabled={submit.isPending}>
          {submit.isPending ? "Please wait…" : BUTTONS[mode]}
        </button>
      </form>
      <div className="flex justify-between text-sm text-indigo-600">
        {mode === "login" ? (
          <>
            <Link to="/register">Create an account</Link>
            <Link to="/forgot">Forgot password?</Link>
          </>
        ) : (
          <Link to="/login">Back to sign in</Link>
        )}
      </div>
    </Shell>
  );
}

export function VerifyPage() {
  const [params] = useSearchParams();
  const client = useQueryClient();
  const verify = useMutation({
    mutationFn: () => api("/auth/verify", "POST", { token: params.get("token") ?? "" }),
    onSuccess: () => client.invalidateQueries({ queryKey: ["me"] }),
  });
  // A click, not an automatic call: mail scanners open links and would use up the token.
  return (
    <Shell title="Confirm your email">
      {verify.isSuccess ? (
        <Notice tone="success">Email confirmed. You will now receive alerts.</Notice>
      ) : (
        <button
          type="button"
          className="btn btn-primary w-full"
          disabled={verify.isPending}
          onClick={() => verify.mutate()}
        >
          Confirm my email
        </button>
      )}
      {verify.error && <Notice tone="error">{verify.error.message}</Notice>}
      <Link to="/" className="text-sm text-indigo-600">
        Go to the app →
      </Link>
    </Shell>
  );
}
