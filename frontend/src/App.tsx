import { useQuery } from "@tanstack/react-query";
import { Navigate, Route, Routes } from "react-router-dom";
import { ApiError, api, type User } from "./api";
import { Layout } from "./components/Layout";
import { Notice } from "./components/ui";
import { AuthPage, VerifyPage } from "./pages/Auth";
import { HelpPage } from "./pages/Help";
import { OverviewPage } from "./pages/Overview";
import { ProductPage } from "./pages/ProductPage";
import { ProductsPage } from "./pages/Products";

export function App() {
  const me = useQuery({ queryKey: ["me"], queryFn: () => api<User>("/auth/me"), retry: false });
  if (me.isPending) return <p className="p-8 text-slate-500">Loading…</p>;
  const signedOut = me.error instanceof ApiError && me.error.status === 401;
  if (me.error && !signedOut)
    return (
      <div className="p-8">
        <Notice tone="error">Cannot reach the server. {me.error.message}</Notice>
      </div>
    );
  const user = signedOut ? null : me.data;

  return (
    <Routes>
      <Route path="/verify" element={<VerifyPage />} />
      <Route path="/reset" element={<AuthPage mode="reset" />} />
      {user ? (
        <Route element={<Layout user={user} />}>
          <Route path="/" element={<OverviewPage />} />
          <Route path="/products" element={<ProductsPage />} />
          <Route path="/products/:id" element={<ProductPage />} />
          <Route path="/help" element={<HelpPage />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Route>
      ) : (
        <>
          <Route path="/login" element={<AuthPage key="login" mode="login" />} />
          <Route path="/register" element={<AuthPage key="register" mode="register" />} />
          <Route path="/forgot" element={<AuthPage key="forgot" mode="forgot" />} />
          <Route path="*" element={<Navigate to="/login" replace />} />
        </>
      )}
    </Routes>
  );
}
