"use client";
import { usePathname, useRouter } from "next/navigation";
import { useEffect } from "react";
import { consumeSignOut, isCustomerPath, isPublicPath, useAuth } from "@/lib/auth";

/** Client-side route guard. Every route except /login and /track/* needs a session. */
export default function AuthGate({ children }: { children: React.ReactNode }) {
  const pathname = usePathname() || "/";
  const router = useRouter();
  const { ready, user } = useAuth();
  const isPublic = isPublicPath(pathname);
  const customerBlocked = !!user && user.role === "customer" && !isCustomerPath(pathname) && pathname !== "/login";
  const needsLogin = ready && !user && !isPublic;

  useEffect(() => {
    if (needsLogin) {
      const next = window.location.pathname + window.location.search;
      router.replace(consumeSignOut() ? "/login" : `/login?next=${encodeURIComponent(next)}`);
    } else if (customerBlocked) {
      router.replace("/my-returns");
    }
  }, [needsLogin, customerBlocked, router]);

  if (isPublic) return <>{children}</>;
  if (!ready || !user || customerBlocked) {
    return (
      <div className="flex min-h-[50vh] items-center justify-center" role="status" aria-live="polite">
        <span className="cap">{ready && !user ? "Redirecting to sign in…" : "Checking your session…"}</span>
      </div>
    );
  }
  return <>{children}</>;
}
